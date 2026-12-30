""" Network controller: applies the saved/requested Wi-Fi mode on its own thread, with fallback to the hotspot. """
import time

from config import SettingsStore
from network.backend import NetworkBackend, NetworkError
from observation_context import NetworkState, NetworkStatus

LOCAL_TIMEOUT_S = 60.0
REFRESH_INTERVAL_S = 5.0


class NetworkController:

    def __init__(self, backend: NetworkBackend, state: NetworkState, settings: SettingsStore,
                 refresh_interval: float = REFRESH_INTERVAL_S):
        self.backend = backend
        self.state = state
        self.settings = settings
        self.refresh_interval = refresh_interval
        self.running = True
        self.state.saved_mode = settings.settings.network.mode

    def refresh(self):
        """ Publish the actual connection """
        reason = self.backend.unavailable_reason()
        status = NetworkStatus()
        if reason is None:
            try:
                status = self.backend.status()
            except NetworkError as e:
                reason = str(e)
        self.state.actual = status
        self.state.unavailable = reason

    def _save(self, mode: str):
        """ Saved before switching, so the choice survives a crash or power loss """
        if self.settings.settings.network.mode != mode:
            try:
                self.settings.update({"network": {"mode": mode}})
            except OSError as e:
                print(f"Could not save the network mode: {e}")

    def _switch(self, mode: str):
        self.state.message = ""
        self.refresh()
        if mode == "unmanaged" or self.state.unavailable or self.state.actual.mode == mode:
            return
        print(f"Switching Wi-Fi to {mode}")
        try:
            if mode == "hotspot":
                self.backend.start_hotspot()
            else:
                self.backend.join_local(time.monotonic() + LOCAL_TIMEOUT_S)
        except NetworkError as e:
            self.state.message = str(e)
            if mode == "local":
                self._fall_back(str(e))
        self.refresh()
        print(f"Wi-Fi: {self.state.actual.mode or 'not connected'} {self.state.message}".rstrip())

    def _fall_back(self, reason: str):
        self.refresh()
        if self.state.actual.mode == "hotspot":  # it was never stopped
            return
        try:
            self.backend.start_hotspot()
        except NetworkError as e:
            print(f"Fallback to hotspot failed: {e}")
            self.state.message = f"{reason}. Hotspot failed: {e}"

    def _guarded(self, mode: str):
        try:
            self._switch(mode)
        except Exception as e:  # keep the thread alive
            print(f"Network error: {e}")
            self.state.message = f"Network error: {e}"
        finally:
            self.state.finish_switch()

    def start(self):
        """ Apply the saved mode, unless the device is already in it """
        if self.state.saved_mode != "unmanaged":
            self.state.switching = True
            self._guarded(self.settings.settings.network.mode)

    def step(self):
        mode = self.state.wait_request(self.refresh_interval)
        if mode is not None:
            self._save(mode)
            self._guarded(mode)
        elif self.running:
            self.refresh()

    def run(self):
        try:
            self.refresh()
        except Exception as e:
            print(f"Network error: {e}")
        self.start()
        while self.running:
            try:
                self.step()
            except Exception as e:
                print(f"Network error: {e}")
                time.sleep(1.0)

    def stop(self):
        self.running = False
        self.state.wake()
