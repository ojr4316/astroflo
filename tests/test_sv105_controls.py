""" Image controls that keep faint signal: probe scoring and the driver applying the result (no camera needed) """
import json

import numpy as np
import pytest

from capture import sv105_camera, v4l2_util
from capture.sv105_camera import SV105Camera
from tools import sv105_probe as probe
from tests.test_imaging_cameras import CTRLS, FORMATS


def dark_frame(pedestal, noise, step=1, shape=(270, 480), seed=1):
    level = np.random.default_rng(seed).normal(pedestal, noise, shape)
    gray = np.clip(np.round(level / step) * step, 0, 255).astype(np.uint8)
    return np.stack([gray] * 3, axis=-1)


def test_scoring_prefers_unclipped_noise():
    clipped, kept = probe.score_dark(dark_frame(-6, 4)), probe.score_dark(dark_frame(16, 4))
    assert clipped["floor"] > 0.9 and not probe.faint_signal_recoverable(clipped)
    assert kept["floor"] < 0.05 and probe.faint_signal_recoverable(kept)
    assert kept["score"] > clipped["score"]


def test_lifted_but_noise_free_is_not_recoverable():
    """ Like the trial images: raised off zero, but nearly every pixel on the same level """
    score = probe.score_dark(dark_frame(17, 0.8, step=6))
    assert score["flat"] > 0.9 and not probe.faint_signal_recoverable(score)


def test_scoring_ignores_the_corner_glow():
    frame = dark_frame(16, 0)
    frame[:40, :40] = np.arange(40)[None, :, None] * 3
    assert probe.score_dark(frame)["levels"] == 1


def test_bright_scene_scores_nothing():
    assert probe.score_dark(dark_frame(120, 5))["score"] == 0


def test_sweep_finds_the_brightness_that_keeps_noise():
    ctrls = {"brightness": {"min": -64, "max": 64, "step": 1, "default": 0}, "gamma": {"min": 100, "max": 300, "default": 100},
             "gain": {"min": 0, "max": 100, "default": 0}}
    current = {}
    chosen, best = probe.sweep_image_controls(
        ctrls, current.__setitem__, lambda: probe.score_dark(dark_frame(-10 + current["brightness"], 4 * current["gamma"] / 100)))
    assert chosen["brightness"] == 32 and set(chosen) == {"brightness", "gamma"}
    assert current == chosen and probe.faint_signal_recoverable(best)


def test_results_are_merged(tmp_path):
    path = tmp_path / "limits.json"
    probe.write_results(str(path), {"max_gain": 80}, dry_run=False)
    probe.write_results(str(path), {"image_controls": {"brightness": 32}}, dry_run=False)
    probe.write_results(str(path), {"max_gain": 1}, dry_run=True)
    assert json.loads(path.read_text()) == {"max_gain": 80, "image_controls": {"brightness": 32}}


def test_probe_reports_a_clipping_camera(capsys):
    class Cam:
        ctrls = {}
        device = "/dev/null"
        limits = sv105_camera.ImagingLimits()

        def configure(self, *_): pass
        def _flush(self): pass
        def capture(self): return dark_frame(-20, 3)

    result = probe.probe_dark(Cam(), 2)
    assert not result["stacking_useful"] and "limited use" in capsys.readouterr().out


# ---------- driver ----------
class FakeCapture:
    def __init__(self, *_): pass
    def isOpened(self): return True
    def set(self, *_): return True
    def grab(self): return True
    def read(self): return True, np.zeros((4, 4, 3), np.uint8)
    def release(self): pass


@pytest.fixture
def connect(monkeypatch, tmp_path):
    """ connect(image_controls, fail) -> (connected, {control: value} set through v4l2-ctl) """
    applied = {}

    def run(image_controls, v4l2=True, fail=()):
        def run_v4l2_ctl(device, *args, timeout=5.0):
            if args[0] == "--list-ctrls":
                return CTRLS
            if args[0] == "--list-formats-ext":
                return FORMATS
            for pair in args[0].removeprefix("--set-ctrl=").split(","):
                name, value = pair.split("=")
                if name in fail:
                    raise RuntimeError("VIDIOC_S_EXT_CTRLS: failed")
                applied[name] = int(value)
            return ""
        device = tmp_path / "video0"
        device.touch()
        limits = tmp_path / "limits.json"
        limits.write_text(json.dumps({"image_controls": image_controls} if image_controls is not None else {}))
        monkeypatch.setattr(v4l2_util, "find_device", lambda: str(device))
        monkeypatch.setattr(v4l2_util, "has_v4l2_ctl", lambda: v4l2)
        monkeypatch.setattr(v4l2_util, "run_v4l2_ctl", run_v4l2_ctl)
        monkeypatch.setattr(sv105_camera.cv2, "VideoCapture", FakeCapture)
        return SV105Camera(limits_file=str(limits)).connect(), applied
    return run


def test_supported_controls_are_applied(connect):
    ok, applied = connect({"brightness": 32})
    assert ok and applied["brightness"] == 32 and applied["auto_exposure"] == 1


def test_unsupported_controls_are_skipped(connect):
    ok, applied = connect({"gamma": 200, "brightness": 999})
    assert ok and "gamma" not in applied and applied["brightness"] == 64  # clamped to the camera's range


@pytest.mark.parametrize("kw", [{"fail": ("brightness",)}, {"v4l2": False}])
def test_camera_connects_without_image_controls(connect, kw):
    ok, applied = connect({"brightness": 32}, **kw)
    assert ok and "brightness" not in applied


def test_no_measurement_keeps_defaults(connect):
    ok, applied = connect(None)
    assert ok and "brightness" not in applied
