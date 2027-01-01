""" Wi-Fi mode: shared state, simulated and nmcli backends, controller policy and the Settings screen """
import json
import subprocess
import threading
import time

import pytest

import platform_info
from config import SettingsStore
from hardware import renderer
from hardware.input import Input
from hardware.screens.settings import SettingsScreen
from hardware.state import ScreenState
from network import nmcli
from network.backend import NO_LOCAL_NETWORK, NetworkError
from network.controller import NetworkController
from network.fake import FakeNetwork
from network.nmcli import NmcliNetwork, split_terse
from observation_context import NetworkState, NetworkStatus, ObservationContext


# ---------- settings and state ----------
def test_old_settings_load_as_unmanaged(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"optics": {"aperture": 150}}))
    s = SettingsStore(str(path), legacy_path=None).settings
    assert s.network.mode == "unmanaged" and s.optics.aperture == 150


def test_request_marks_switching_and_latest_wins():
    state = NetworkState()
    assert state.request("local", if_idle=True) and state.switching and state.saved_mode == "local"
    assert not state.request("hotspot", if_idle=True)  # button press during a switch
    assert state.saved_mode == "local"
    state.request("hotspot")                           # web request during a switch
    assert state.wait_request(0) == "hotspot"
    assert state.wait_request(0) is None


def test_finish_switch_keeps_switching_when_another_request_waits():
    state = NetworkState()
    state.request("local")
    assert state.wait_request(0) == "local"
    state.request("hotspot")
    state.finish_switch()
    assert state.switching
    assert state.wait_request(0) == "hotspot"
    state.finish_switch()
    assert not state.switching


# ---------- simulated network ----------
def test_fake_network_modes():
    net = FakeNetwork()
    assert net.status().mode == "hotspot"
    net.join_local(0)
    assert net.status().mode == "local"
    net.start_hotspot()
    assert net.status().mode == "hotspot"
    net.local_available = False
    with pytest.raises(NetworkError, match=NO_LOCAL_NETWORK):
        net.join_local(0)
    assert net.status().mode == ""


# ---------- controller ----------
class RecordingNetwork(FakeNetwork):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.calls = []
        self.hotspot_error = None

    def start_hotspot(self):
        self.calls.append("hotspot")
        if self.hotspot_error:
            raise self.hotspot_error
        super().start_hotspot()

    def join_local(self, deadline):
        self.calls.append("local")
        assert 0 < deadline - time.monotonic() < 60.001     # rounding
        super().join_local(deadline)


def make_controller(tmp_path, mode=None, **kwargs):
    settings = SettingsStore(str(tmp_path / "net_settings.json"), legacy_path=None)
    if mode:
        settings.update({"network": {"mode": mode}})
    net = RecordingNetwork(**kwargs)
    return NetworkController(net, NetworkState(), settings, refresh_interval=0), net


def saved_mode(controller):
    return SettingsStore(controller.settings.path, legacy_path=None).settings.network.mode


def request(controller, mode):
    controller.state.request(mode)
    controller.step()


def test_switch_is_saved_and_published(tmp_path):
    c, net = make_controller(tmp_path)
    request(c, "local")
    assert c.state.actual.mode == "local" and not c.state.switching and not c.state.message
    assert saved_mode(c) == "local"
    request(c, "hotspot")
    assert c.state.actual.mode == "hotspot" and saved_mode(c) == "hotspot"


def test_mode_is_saved_before_switching(tmp_path):
    c, net = make_controller(tmp_path)
    seen = []
    net.join_local = lambda deadline: seen.append(saved_mode(c))
    request(c, "local")
    assert seen == ["local"]


def test_fallback_keeps_local_saved(tmp_path):
    c, net = make_controller(tmp_path, local_available=False)
    request(c, "local")
    assert net.calls == ["local", "hotspot"]
    assert c.state.actual.mode == "hotspot" and c.state.message == NO_LOCAL_NETWORK
    assert c.state.saved_mode == "local" and saved_mode(c) == "local"
    request(c, "hotspot")  # already there: nothing to do but clear the message
    assert net.calls == ["local", "hotspot"] and c.state.message == ""


def test_no_restart_of_a_hotspot_that_never_stopped(tmp_path):
    c, net = make_controller(tmp_path)

    def refuse(deadline):
        raise NetworkError("No permission")
    net.join_local = refuse
    request(c, "local")
    assert net.calls == [] and c.state.actual.mode == "hotspot" and c.state.message == "No permission"


def test_fallback_also_fails(tmp_path):
    c, net = make_controller(tmp_path, local_available=False)
    net.hotspot_error = NetworkError("Hotspot is not set up")
    request(c, "local")
    assert c.state.actual.mode == "" and not c.state.switching
    assert NO_LOCAL_NETWORK in c.state.message and "not set up" in c.state.message


def test_failed_hotspot_reports_and_does_not_retry(tmp_path):
    c, net = make_controller(tmp_path)
    request(c, "local")
    net.hotspot_error = NetworkError("Hotspot is not set up")
    request(c, "hotspot")
    assert c.state.actual.mode == "local" and c.state.message == "Hotspot is not set up"


def test_unavailable_network_is_not_changed(tmp_path):
    c, net = make_controller(tmp_path)
    net.unavailable_reason = lambda: "nmcli is not installed"
    request(c, "local")
    assert net.calls == [] and c.state.unavailable == "nmcli is not installed" and not c.state.switching


def test_unmanaged_request_is_saved_without_switching(tmp_path):
    c, net = make_controller(tmp_path, mode="hotspot")
    request(c, "unmanaged")
    assert net.calls == [] and saved_mode(c) == "unmanaged" and not c.state.switching


@pytest.mark.parametrize("mode,calls", [(None, []), ("hotspot", []), ("local", ["local"])])
def test_startup(tmp_path, mode, calls):
    c, net = make_controller(tmp_path, mode=mode)  # the simulated device starts on its hotspot
    c.start()
    assert net.calls == calls and not c.state.switching


def test_startup_leaves_joined_network_alone(tmp_path):
    c, net = make_controller(tmp_path, mode="local")
    net.current = NetworkStatus("local", "Home", "192.168.1.2")
    c.start()
    assert net.calls == []


def test_thread_survives_unexpected_error_and_stops(tmp_path):
    c, net = make_controller(tmp_path)
    c.refresh_interval = 5
    net.hotspot_error = ValueError("boom")
    thread = threading.Thread(target=c.run, daemon=True)
    thread.start()

    def wait_idle():
        end = time.monotonic() + 5
        while c.state.switching and time.monotonic() < end:
            time.sleep(0.01)
        assert not c.state.switching
    c.state.request("local")
    wait_idle()
    c.state.request("hotspot")
    wait_idle()
    assert "boom" in c.state.message
    c.state.request("local")
    wait_idle()
    assert c.state.actual.mode == "local"
    c.stop()
    thread.join(timeout=2)
    assert not thread.is_alive()


# ---------- nmcli ----------
class FakeNmcli:
    """ Stands in for subprocess.run + time: a small NetworkManager with a virtual clock """

    def __init__(self, active=None, visible=(), bad=(), scans_until_visible=0):
        self.now = 1000.0
        self.profiles = {  # uuid: (name, type, priority, timestamp, ssid, mode)
            "u-eth": ("Wired", "802-3-ethernet", 0, 0, "", ""),
            "u-hot": ("Hotspot", "802-11-wireless", 0, 900, "Astroflo", "ap"),
            "u-old": ("old", "802-11-wireless", 0, 100, "Old", "infrastructure"),
            "u-home": ("home", "802-11-wireless", 0, 500, "Home: 2.4", "infrastructure"),
            "u-obs": ("obs", "802-11-wireless", 5, 50, "Observatory", "infrastructure"),
        }
        self.active, self.visible, self.bad = active, set(visible), set(bad)
        self.scans_left = scans_until_visible
        self.join_time = 5.0
        self.sudo_ok = True
        self.changes = []

    def run(self, cmd, timeout=None, **_):
        sudo = cmd[:2] == ["sudo", "-n"]
        args = cmd[3:] if sudo else cmd[1:]
        assert cmd[2 if sudo else 0] == "nmcli" and timeout and timeout > 0
        if sudo and not self.sudo_ok:
            return subprocess.CompletedProcess(cmd, 1, "", "sudo: a password is required\n")
        try:
            return subprocess.CompletedProcess(cmd, 0, self.answer(args, sudo, timeout), "")
        except NetworkError as e:
            return subprocess.CompletedProcess(cmd, 10, "", f"Error: {e}\n")

    def answer(self, args, sudo, timeout):
        a = " ".join(args)
        p = self.profiles
        if a == "-t -f UUID,DEVICE,STATE connection show --active":
            wifi = f"{self.active}:wlan0:activated\n" if self.active else ""
            return "u-eth:eth0:activated\n" + wifi
        if a.startswith("-t -f 802-11-wireless.ssid,802-11-wireless.mode connection show uuid "):
            _, _, _, _, ssid, mode = p[args[-1]]
            return f"802-11-wireless.ssid:{ssid}\n802-11-wireless.mode:{mode}\n"
        if a == "-t -f IP4.ADDRESS device show wlan0":
            return "IP4.ADDRESS[1]:10.42.0.1/24\n"
        if a == "-t -f NAME connection show":
            return "".join(v[0] + "\n" for v in p.values())
        if a == "-t -f UUID,TYPE,AUTOCONNECT-PRIORITY,TIMESTAMP connection show":
            return "".join(f"{u}:{v[1]}:{v[2]}:{v[3]}\n" for u, v in p.items())
        assert sudo, f"unexpected or unprivileged command: {a}"
        if "wifi list" in a:
            assert self.active != "u-hot", "cannot scan while hosting"
            self.scans_left -= 1
            return "".join(s.replace(":", "\\:") + "\n" for s in self.visible) if self.scans_left < 0 else ""
        self.changes.append(args[args.index("connection") + 1:][:3])
        if "down" in args:
            self.active = None
            return ""
        uuid = "u-hot" if args[-2:] == ["id", "Hotspot"] else args[args.index("uuid") + 1]
        self.active = None
        if uuid in self.bad:
            self.now += min(self.join_time, timeout)
            raise NetworkError("Secrets were required")
        self.active = uuid
        return ""


@pytest.fixture
def nm(monkeypatch):
    def make(**kwargs):
        fake = FakeNmcli(**kwargs)

        class Clock:
            monotonic = staticmethod(lambda: fake.now)

            @staticmethod
            def sleep(s):
                fake.now += s
        monkeypatch.setattr(nmcli.subprocess, "run", fake.run)
        monkeypatch.setattr(nmcli, "time", Clock)
        return fake, NmcliNetwork()
    return make


def test_split_terse():
    assert split_terse(r"a:b\:c:d\\e:") == ["a", "b:c", "d\\e", ""]
    assert split_terse("one") == ["one"]
    assert split_terse(":x") == ["", "x"]


def test_nmcli_status(nm):
    fake, net = nm()
    assert net.status() == NetworkStatus()
    fake.active = "u-hot"
    assert net.status() == NetworkStatus("hotspot", "Astroflo", "10.42.0.1")
    fake.active = "u-home"
    assert net.status() == NetworkStatus("local", "Home: 2.4", "10.42.0.1")


def test_nmcli_hotspot(nm):
    fake, net = nm(active="u-home")
    net.start_hotspot()
    assert fake.active == "u-hot"


def test_nmcli_hotspot_missing_changes_nothing(nm):
    fake, net = nm(active="u-home")
    del fake.profiles["u-hot"]
    with pytest.raises(NetworkError, match="not set up"):
        net.start_hotspot()
    assert fake.changes == [] and fake.active == "u-home"


def test_nmcli_joins_by_priority_then_last_used(nm):
    fake, net = nm(active="u-hot", visible=["Home: 2.4", "Old", "Observatory", "Neighbour"], bad=["u-obs", "u-home"])
    net.join_local(fake.now + 60)
    assert fake.changes == [["down", "uuid", "u-hot"], ["up", "uuid", "u-obs"], ["up", "uuid", "u-home"],
                            ["up", "uuid", "u-old"]]
    assert fake.active == "u-old"


def test_nmcli_rescans_after_hotspot_stops(nm):
    fake, net = nm(active="u-hot", visible=["Home: 2.4"], scans_until_visible=2)
    net.join_local(fake.now + 60)
    assert fake.active == "u-home"


def test_nmcli_none_in_range(nm):
    fake, net = nm(active="u-hot", visible=["Neighbour"])
    start = fake.now
    with pytest.raises(NetworkError, match=NO_LOCAL_NETWORK):
        net.join_local(start + 60)
    assert fake.changes == [["down", "uuid", "u-hot"]] and fake.now - start <= 60


def test_nmcli_no_saved_network_keeps_hotspot(nm):
    fake, net = nm(active="u-hot")
    for u in ("u-old", "u-home", "u-obs"):
        del fake.profiles[u]
    with pytest.raises(NetworkError, match=NO_LOCAL_NETWORK):
        net.join_local(fake.now + 60)
    assert fake.active == "u-hot"


def test_nmcli_time_limit(nm):
    fake, net = nm(visible=["Home: 2.4", "Old", "Observatory"], bad=["u-obs", "u-home", "u-old"])
    fake.join_time = 1000
    start = fake.now
    with pytest.raises(NetworkError, match=NO_LOCAL_NETWORK):
        net.join_local(start + 60)
    assert len(fake.changes) == 3 and fake.now - start <= 60


def test_nmcli_sudo_refused(nm):
    fake, net = nm(active="u-hot", visible=["Home: 2.4"])
    fake.sudo_ok = False
    with pytest.raises(NetworkError, match="No permission"):
        net.join_local(fake.now + 60)
    assert fake.active == "u-hot"


def test_nmcli_missing_or_stuck(monkeypatch):
    monkeypatch.setattr(platform_info, "has_executable", lambda name: False)
    assert "not installed" in NmcliNetwork().unavailable_reason()

    def missing(*a, **k):
        raise FileNotFoundError(2, "No such file or directory")
    monkeypatch.setattr(nmcli.subprocess, "run", missing)
    with pytest.raises(NetworkError, match="Cannot run nmcli"):
        NmcliNetwork().status()

    def stuck(cmd, timeout, **k):
        raise subprocess.TimeoutExpired(cmd, timeout)
    monkeypatch.setattr(nmcli.subprocess, "run", stuck)
    with pytest.raises(NetworkError, match="timed out"):
        NmcliNetwork().status()


# ---------- Settings screen ----------
class FakeUIState:
    state = ScreenState.SETTINGS

    def change_screen(self, screen):
        self.state = screen


@pytest.fixture
def screen():
    return SettingsScreen(FakeUIState(), Input(), ObservationContext())


def test_screen_toggles_both_ways(screen):
    net = screen.network_state
    net.saved_mode = "hotspot"
    screen.select()
    assert net.wait_request(0) == "local" and screen.shown_mode() == "local"
    assert screen.status_lines() == ["Switching..."]
    screen.select()  # ignored while switching
    assert net.wait_request(0) is None and screen.shown_mode() == "local"
    net.finish_switch()
    screen.select()
    assert net.wait_request(0) == "hotspot"


@pytest.mark.parametrize("actual,requested", [("", "hotspot"), ("hotspot", "local"), ("local", "hotspot")])
def test_screen_before_a_mode_is_chosen(screen, actual, requested):
    screen.network_state.actual = NetworkStatus(actual, "x", "1.2.3.4")
    assert screen.shown_mode() == actual
    screen.select()
    assert screen.network_state.wait_request(0) == requested


def test_screen_unavailable(screen):
    screen.network_state.unavailable = "nmcli (NetworkManager) is not installed"
    screen.select()
    assert not screen.network_state.switching
    text = " ".join(screen.status_lines())
    assert "unavailable" in text and "not installed" in text


def test_screen_status(screen):
    net = screen.network_state
    assert screen.status_lines() == ["No Wi-Fi connection"]
    net.actual = NetworkStatus("local", "HomeNet", "192.168.1.50")
    assert screen.status_lines() == ["Network: HomeNet", "192.168.1.50"]
    net.web_port = 8080
    assert screen.status_lines() == ["Network: HomeNet", "http://192.168.1.50:8080"]
    net.actual, net.message = NetworkStatus("hotspot", "Astroflo", "10.42.0.1"), NO_LOCAL_NETWORK
    assert screen.status_lines() == ["Hotspot: Astroflo", "http://10.42.0.1:8080", NO_LOCAL_NETWORK]


def test_screen_back_and_navigation(screen):
    screen.up()
    assert screen.selected == screen.BACK
    screen.select()
    assert screen.ui_state.state == ScreenState.MAIN_MENU


def test_long_text_fits(screen):
    screen.network_state.actual = NetworkStatus("local", "W" * 32, "192.168.100.200")
    screen.network_state.web_port = 65535
    screen.network_state.message = f"{NO_LOCAL_NETWORK}. Hotspot failed: No permission to change Wi-Fi (sudo)"
    lines = screen.status_lines()
    assert all(renderer.small_font.getlength(line) <= renderer.WIDTH - 12 for line in lines) and len(lines) <= 8
    assert screen.render().size == (renderer.WIDTH, renderer.HEIGHT)
