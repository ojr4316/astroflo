""" Wi-Fi control through NetworkManager's nmcli (Raspberry Pi). See build/SETUP.md for the hotspot profile. """
import os
import re
import subprocess
import time
from typing import List, Optional

import platform_info
from network.backend import NO_LOCAL_NETWORK, NetworkBackend, NetworkError
from observation_context import NetworkStatus

HOTSPOT_PROFILE = "Hotspot"
INTERFACE = "wlan0"
WIFI_TYPE = "802-11-wireless"

QUERY_TIMEOUT_S = 10.0
CHANGE_TIMEOUT_S = 30.0
SCAN_LIMIT_S = 20.0      # keep rescanning this long for a saved network to show up
SCAN_RETRY_S = 2.0
JOIN_LIMIT_S = 25.0      # per network, so one bad network can't use up the whole attempt
MIN_ATTEMPT_S = 3.0


def split_terse(line: str) -> List[str]:
    """ Split one line of `nmcli -t` tabular output (`:` separated, `\\` escapes) """
    fields = re.findall(r"(?:^|:)((?:\\.|[^:\\])*)", line)
    return [re.sub(r"\\(.)", r"\1", f) for f in fields]


class NmcliNetwork(NetworkBackend):

    def unavailable_reason(self) -> Optional[str]:
        return None if platform_info.has_executable("nmcli") else "nmcli (NetworkManager) is not installed"

    # ---------- commands ----------
    def _run(self, *args: str, timeout: float = QUERY_TIMEOUT_S, change: bool = False) -> str:
        cmd = (["sudo", "-n"] if change else []) + ["nmcli", *args]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                    timeout=timeout, env=dict(os.environ, LC_ALL="C.UTF-8"))
        except subprocess.TimeoutExpired:
            raise NetworkError("Network command timed out")
        except OSError as e:
            raise NetworkError(f"Cannot run {cmd[0]}: {e.strerror}")
        if result.returncode != 0:
            error = (result.stderr or result.stdout).strip()
            print(f"nmcli {' '.join(args)} failed: {error}")
            if error.startswith("sudo:"):
                raise NetworkError("No permission to change Wi-Fi (sudo)")
            raise NetworkError(error.splitlines()[-1] if error else "Network command failed")
        return result.stdout

    def _properties(self, *args: str) -> dict:
        """ `key:value` lines (terse multiline output, values are not escaped) """
        return dict(line.split(":", 1) for line in self._run("-t", *args).splitlines() if ":" in line)

    def _wifi_profile(self, uuid: str) -> tuple:
        """ (ssid, mode) of a saved Wi-Fi profile """
        props = self._properties("-f", f"{WIFI_TYPE}.ssid,{WIFI_TYPE}.mode", "connection", "show", "uuid", uuid)
        return props.get(f"{WIFI_TYPE}.ssid", ""), props.get(f"{WIFI_TYPE}.mode", "")

    def _active(self) -> Optional[str]:
        """ UUID of the connection that is up on the Wi-Fi interface """
        out = self._run("-t", "-f", "UUID,DEVICE,STATE", "connection", "show", "--active")
        for uuid, device, state in map(split_terse, out.splitlines()):
            if device == INTERFACE and state == "activated":
                return uuid
        return None

    # ---------- interface ----------
    def status(self) -> NetworkStatus:
        uuid = self._active()
        if uuid is None:
            return NetworkStatus()
        ssid, mode = self._wifi_profile(uuid)
        addresses = self._properties("-f", "IP4.ADDRESS", "device", "show", INTERFACE)
        address = next(iter(addresses.values()), "").split("/")[0]
        return NetworkStatus("hotspot" if mode == "ap" else "local", ssid, address)

    def start_hotspot(self):
        names = [split_terse(line)[0] for line in self._run("-t", "-f", "NAME", "connection", "show").splitlines()]
        if HOTSPOT_PROFILE not in names:
            raise NetworkError("Hotspot is not set up")
        self._run("connection", "up", "id", HOTSPOT_PROFILE, timeout=CHANGE_TIMEOUT_S, change=True)

    def _saved_networks(self) -> List[tuple]:
        """ (uuid, ssid) of the saved client networks, preferred first """
        out = self._run("-t", "-f", "UUID,TYPE,AUTOCONNECT-PRIORITY,TIMESTAMP", "connection", "show")
        found = []
        for uuid, kind, priority, used in map(split_terse, out.splitlines()):
            if kind != WIFI_TYPE:
                continue
            ssid, mode = self._wifi_profile(uuid)
            if mode in ("", "infrastructure"):
                found.append((int(priority or 0), int(used or 0), uuid, ssid))
        found.sort(key=lambda n: (-n[0], -n[1]))
        return [(uuid, ssid) for _, _, uuid, ssid in found]

    def _visible_ssids(self, timeout: float) -> set:
        out = self._run("-t", "-f", "SSID", "device", "wifi", "list", "ifname", INTERFACE, "--rescan", "yes",
                        timeout=timeout, change=True)
        return {split_terse(line)[0] for line in out.splitlines() if line}

    def join_local(self, deadline: float):
        saved = self._saved_networks()
        if not saved:
            raise NetworkError(NO_LOCAL_NETWORK)
        # The Pi's radio generally can't scan while it hosts the hotspot
        uuid = self._active()
        if uuid is not None and self._wifi_profile(uuid)[1] == "ap":
            self._run("connection", "down", "uuid", uuid, timeout=CHANGE_TIMEOUT_S, change=True)

        for uuid, ssid in self._wait_for_networks(saved, deadline):
            remaining = min(deadline - time.monotonic(), JOIN_LIMIT_S)
            if remaining < MIN_ATTEMPT_S:
                break
            try:
                self._run("--wait", str(int(remaining - 1)), "connection", "up", "uuid", uuid, "ifname", INTERFACE,
                          timeout=remaining, change=True)
                return
            except NetworkError as e:
                print(f"Could not join {ssid}: {e}")
        raise NetworkError(NO_LOCAL_NETWORK)

    def _wait_for_networks(self, saved: List[tuple], deadline: float) -> List[tuple]:
        """ The saved networks in range; scans can come back empty right after the hotspot stops """
        scan_deadline = min(deadline, time.monotonic() + SCAN_LIMIT_S)
        while (remaining := scan_deadline - time.monotonic()) > 0:
            try:
                visible = self._visible_ssids(min(remaining, QUERY_TIMEOUT_S))
                in_range = [n for n in saved if n[1] in visible]
                if in_range:
                    return in_range
            except NetworkError as e:
                print(f"Wi-Fi scan failed: {e}")
            time.sleep(SCAN_RETRY_S)
        return []
