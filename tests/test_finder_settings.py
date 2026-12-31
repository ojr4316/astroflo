""" Finder camera exposure and gain: applied between frames, changed on the Settings screen or in the web UI """
import sys
import threading
import time
import types

import numpy as np
import pytest

from capture.fake_camera import FakeCamera
from config import SettingsStore
from hardware import renderer
from hardware.input import Input
from hardware.screens.settings import EXPOSURES_US, GAINS, SettingsScreen
from hardware.state import ScreenState
from observation_context import CameraState, ObservationContext

FRAME = np.zeros((4, 4, 3), np.uint8)


def wait(condition, limit=3.0):
    end = time.monotonic() + limit
    while not condition() and time.monotonic() < end:
        time.sleep(0.005)
    assert condition()


class SteppedCamera(FakeCamera):
    """ Frames finish when the test says so """
    def __init__(self, state):
        super().__init__(state, [FRAME])
        self.simulate_exposure = False
        self.started, self.finish = threading.Semaphore(0), threading.Semaphore(0)
        self.configured, self.exposures = [], []

    def configure(self, exposure, gain):
        assert exposure != 666_000, "unsupported"
        super().configure(exposure, gain)
        self.configured.append((exposure, gain))

    def capture(self):
        self.exposures.append(self.camera_state.exposure)
        self.started.release()
        self.finish.acquire(timeout=3)
        return self.next_frame()


@pytest.fixture
def camera():
    state = CameraState()
    state.request(1_000_000, 8.0)
    cam = SteppedCamera(state)
    thread = threading.Thread(target=cam.capturer, daemon=True)
    thread.start()
    assert cam.started.acquire(timeout=3)
    yield cam
    cam.running = False
    cam.finish.release(5)
    thread.join(3)
    assert not thread.is_alive()


def test_start_uses_the_saved_values(camera):
    assert camera.configured == [(1_000_000, 8.0)] and not camera.camera_state.applying


def test_quick_changes_configure_once_between_frames(camera):
    state = camera.camera_state
    for ms in (500, 400, 300, 200, 100):
        state.request(ms * 1000, 4.0)
    assert state.applying and state.requested == (100_000, 4.0)
    assert state.exposure == 1_000_000 and len(camera.configured) == 1  # the frame in progress is not touched
    before = time.time()
    camera.finish.release()
    assert camera.started.acquire(timeout=3)
    assert camera.queue.get(timeout=1).time == pytest.approx(before - 0.5, abs=0.2)  # middle of the old exposure
    assert camera.configured[1:] == [(100_000, 4.0)] and camera.exposures == [1_000_000, 100_000]
    assert not state.applying


def test_failed_change_does_not_stop_capturing(camera, capsys):
    camera.camera_state.request(666_000, 4.0)
    camera.finish.release()
    assert camera.started.acquire(timeout=3)
    assert "failed" in capsys.readouterr().out and not camera.camera_state.applying
    assert camera.camera_state.exposure == 1_000_000


def test_same_values_are_not_applied_again(camera):
    camera.camera_state.request(1_000_000, 8.0)
    assert not camera.camera_state.applying


@pytest.mark.parametrize("max_gain", [22.0, 10.0])
def test_pi_camera_reports_what_it_uses(monkeypatch, max_gain):
    class Picamera2:
        controls, captures = {"ExposureTime": 5, "AnalogueGain": 1.0}, 0
        def create_still_configuration(self, **kw): return kw
        def configure(self, config): pass
        def start(self): pass
        def stop(self): pass
        def set_controls(self, controls):
            self.controls = {"ExposureTime": controls["ExposureTime"] - 7, "AnalogueGain": min(max_gain, controls["AnalogueGain"])}
        def capture_array(self):
            self.captures += 1
            return FRAME
        def capture_metadata(self): return dict(self.controls)
    monkeypatch.setitem(sys.modules, "picamera2", types.SimpleNamespace(Picamera2=Picamera2))
    monkeypatch.delitem(sys.modules, "capture.rpi_camera", raising=False)
    from capture.rpi_camera import RPiCamera
    monkeypatch.setattr(time, "sleep", lambda s: None)
    state = CameraState()
    state.request(100_000, 16.0)
    cam = RPiCamera(state)
    cam.start()
    monkeypatch.delitem(sys.modules, "capture.rpi_camera")
    assert cam.running and (state.exposure, state.gain) == (99_993, min(max_gain, 16.0))
    assert state.requested == (100_000, 16.0) and not state.applying and cam.picam2.captures <= 11


# ---------- Settings screen ----------
class FakeUIState:
    state = None
    def change_screen(self, screen): self.state = screen


@pytest.fixture
def screen(tmp_path):
    ctx = ObservationContext()
    s = SettingsScreen(FakeUIState(), Input(), ctx, SettingsStore(str(tmp_path / "s.json"), legacy_path=None))
    s.setup_input()
    return s


def press(screen, keys):
    for k in keys:
        screen.screen_input.controls[k]["press"]()


def saved(screen):
    fc = SettingsStore(screen.settings.path, legacy_path=None).settings.finder_camera
    return fc.exposure_us, fc.gain


def test_step_exposure_and_gain(screen):
    press(screen, "LU")
    assert screen.camera_state.requested == (800_000, 16.0) and saved(screen) == (800_000, 16.0)
    assert screen.status_lines()[1] == "Applying..."
    press(screen, "LUDD")  # already at the highest gain
    assert screen.camera_state.requested == (800_000, 12) and saved(screen) == (800_000, 12.0)


def test_ends_of_the_range(screen):
    for row, steps, i in ((screen.EXPOSURE, EXPOSURES_US, 0), (screen.GAIN, GAINS, 1)):
        screen.selected = row
        press(screen, "U" * 20)
        assert screen.camera_state.requested[i] == steps[-1]
        press(screen, "D" * 20)
        assert screen.camera_state.requested[i] == steps[0]


@pytest.mark.parametrize("key,exposure", [("U", 800_000), ("D", 600_000)])
def test_value_between_steps(screen, key, exposure):
    screen.camera_state.request(750_000, 5.0)
    press(screen, "L" + key)
    assert screen.camera_state.requested == (exposure, 5.0)


def test_other_rows_and_buttons_change_nothing(screen):
    press(screen, "UDRUDLLALA")  # left/right on Wi-Fi and Back, A on Exposure and Gain
    assert not screen.network_state.switching and not screen.camera_state.applying and screen.ui_state.state is None
    press(screen, "B")
    assert screen.ui_state.state == ScreenState.MAIN_MENU


def test_not_saved(screen, monkeypatch):
    monkeypatch.setattr(screen.settings, "save", lambda: (_ for _ in ()).throw(OSError("read-only")))
    press(screen, "LU")
    assert screen.camera_state.requested[0] == 800_000 and "Not saved" in screen.status_lines()[-1]
    monkeypatch.undo()
    press(screen, "D")
    assert len(screen.status_lines()) == 2 and saved(screen)[0] == 600_000


def test_status(screen):
    press(screen, "L")
    assert screen.status_lines()[1] == "Not solved yet"
    screen.solver_state.last_solved = time.time() - 3
    assert screen.status_lines()[1] == "Last solve: 3s ago"
    screen.saved = False
    assert all(renderer.small_font.getlength(t) <= renderer.WIDTH - 12 for t in screen.status_lines())
    assert screen.render().size == (renderer.WIDTH, renderer.HEIGHT)
