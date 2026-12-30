""" Simulated Wi-Fi: never reads or changes the host's network. """
import time

from network.backend import NO_LOCAL_NETWORK, NetworkBackend, NetworkError
from observation_context import NetworkStatus

HOTSPOT = NetworkStatus("hotspot", "Astroflo (sim)", "10.42.0.1")
LOCAL = NetworkStatus("local", "HomeNet (sim)", "192.168.1.50")


class FakeNetwork(NetworkBackend):

    def __init__(self, local_available: bool = True, delay_s: float = 0.0):
        self.local_available = local_available
        self.delay_s = delay_s
        self.current = HOTSPOT

    def status(self) -> NetworkStatus:
        return self.current

    def start_hotspot(self):
        time.sleep(self.delay_s)
        self.current = HOTSPOT

    def join_local(self, deadline: float):
        self.current = NetworkStatus()
        time.sleep(self.delay_s)
        if not self.local_available:
            raise NetworkError(NO_LOCAL_NETWORK)
        self.current = LOCAL
