""" Live view, stacking, saving and guidance of the imaging controller under the simulated sky """
import json
import threading
import time

import numpy as np
import pytest
from PIL import Image

from capture.detect import detect, reduce_frame
from capture.guidance import advice, guidance
from capture.pointing import Calibration
from capture.preview import brighten
from feedback.image_feedback import OK, FeedbackResult
from tests.imaging_sim import CAMERA, M31, SATURN, VEGA, Rig


def saved(tmp_path, pattern="**/*"):
    return sorted(p for p in (tmp_path / "saves").glob(pattern) if p.is_file())


# ---------- simulated sky ----------
@pytest.mark.parametrize("target", [VEGA, SATURN], ids=lambda t: t[2])
def test_sky_shows_the_target_where_the_telescope_points(monkeypatch, tmp_path, target):
    r = Rig(monkeypatch, tmp_path, target=target)
    r.place(-361, 0)  # 3 arcminutes
    r.camera.connect()
    r.camera.configure(20_000, 50)
    d = detect(reduce_frame(r.camera.capture()))
    assert np.hypot(d.x - (960 - 361), d.y - 540) < 5
    first = r.sky.target_pixel(r.now)
    r.now += 10
    assert np.hypot(*np.subtract(r.sky.target_pixel(r.now), first)) == pytest.approx(
        150.41 * np.cos(np.radians(target[1])) / 0.49847, rel=0.01)


def test_sky_is_empty_when_the_target_is_elsewhere(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path)
    r.nudge(0, 60)
    r.camera.connect()
    frame = r.camera.capture()
    assert detect(reduce_frame(frame)) is None


def test_black_level_can_clip(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, black=-30.0)
    r.place(4000, 0)
    r.camera.connect()
    r.camera.configure(500_000, 100)
    assert (r.camera.capture() == 0).mean() > 0.95


# ---------- live view ----------
def test_live_view_writes_nothing(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path)
    r.place(0, 0)
    r.run(3)
    assert r.state.preview.image.shape == (135, 240) and saved(tmp_path) == []
    taken = r.camera.frames_captured
    r.state.live_view = False
    r.run(3)
    assert r.camera.frames_captured == taken


def test_fine_guidance_from_the_image(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, target=SATURN, calibrated=True)
    r.state.calibration = Calibration(CAMERA.offset_x + 0.03, CAMERA.offset_y, CAMERA.rotation, False, (250, 260))
    r.place(500, -200)
    r.run(3)
    g = guidance(r.ctx, r.now)
    dx, dy = np.subtract(r.sky.target_pixel(r.now), (960, 540)) * 0.49847 / 3600
    assert g.measured and (g.right, g.up) == pytest.approx(CAMERA.sensor_to_finder(dx, -dy), abs=0.0015)
    assert not g.centred
    r.place(0, 0)
    r.run(0.5)
    assert guidance(r.ctx, r.now).centred


def test_star_in_a_galaxy_field_is_not_the_target(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, target=(*M31[:3], "star"), calibrated=True)
    r.place(200, 0)
    r.state.profile_override = "galaxy"
    r.run(3)
    assert r.state.last_seen > 0 and not guidance(r.ctx, r.now).measured


def test_advice(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, target=SATURN, calibrated=True, brightness=1e-9)

    def tell():
        return advice(r.ctx, guidance(r.ctx, r.now), r.now)
    assert "not connected" in tell()
    r.place(0, 12 * 60 / 0.49847)
    r.run(3)
    assert "outside" in tell()
    r.place(0, 0)
    r.run(1.5)
    r.state.live_since = r.now
    assert tell() == ""
    r.place(-100, 0)
    r.run(6)
    assert r.state.get_feedback().id == "blocked" and tell() == ""      # the strip says it
    r.state.black = False
    assert "Not seen" in tell()
    r.solving = False
    r.run(11)
    assert "out of date" in tell()
    trouble = FeedbackResult("over_exposed", "Over-exposed - lower exposure or gain", "warning")
    assert advice(r.ctx, guidance(r.ctx, r.now), r.now, trouble) == "Finder: over-exposed"
    assert advice(r.ctx, None, r.now, trouble) == "Finder: over-exposed"
    assert "out of date" in advice(r.ctx, guidance(r.ctx, r.now), r.now, OK)
    r.ctx.target_state.set_target(None, None, "")
    assert "No target" in tell()


# ---------- stacking ----------
def test_faint_galaxy_appears_in_the_stack(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, target=M31, calibrated=True, brightness=0.016)  # 0.8 levels, noise 8
    r.place(-500, 100)
    r.camera.connect()
    r.camera.configure(500_000, 100)
    assert detect(reduce_frame(r.camera.capture())) is None
    assert r.run(until=lambda: r.state.preview is not None and r.state.preview.stacked >= 30, limit=25)
    d, true = r.state.detection, r.sky.target_pixel(r.now - 0.25)
    assert d is not None and np.hypot(d.x - true[0], d.y - true[1]) < 60
    assert r.state.preview.total_exposure_us == r.state.preview.stacked * 500_000

    stack = r.controller.stack                 # drifted by hundreds of pixels, but fixed in the stack
    image = stack.sum / np.maximum(stack.weight, 1)
    col, row = stack.anchor[0] / 8 + stack.margin[0], stack.anchor[1] / 8 + stack.margin[1]
    y, x = np.mgrid[:image.shape[0], :image.shape[1]]
    near = np.hypot(x - col, y - row) < 6
    around = (np.hypot(x - col, y - row) > 25) & (stack.weight > stack.weight.max() * 0.8)
    assert image[near].mean() - image[around].mean() > 0.4


def stacking_rig(monkeypatch, tmp_path, **kw):
    r = Rig(monkeypatch, tmp_path, target=M31, calibrated=True, **kw)
    r.place(-300, 0)
    r.run(8)
    assert r.state.preview.stacked >= 10
    return r


def test_small_nudge_keeps_the_stack(monkeypatch, tmp_path):
    r = stacking_rig(monkeypatch, tmp_path)
    before = r.state.preview.stacked
    r.nudge(1.5, -1.0)
    r.run(4)
    assert r.state.preview.stacked > before
    d, true = r.state.detection, r.sky.target_pixel(r.now - 0.25)
    assert np.hypot(d.x - true[0], d.y - true[1]) < 40


@pytest.mark.parametrize("change", ["target", "gain", "exposure", "profile", "far"])
def test_stack_restarts(monkeypatch, tmp_path, change):
    r = stacking_rig(monkeypatch, tmp_path)
    before = r.state.preview.stacked
    if change == "target":
        r.select((10.9, 41.4, "M32", "galaxy"))
    elif change == "gain":
        r.state.gain_override = 50.0
    elif change == "exposure":
        r.state.exposure_override = 200_000.0
    elif change == "profile":
        r.state.profile_override = "cluster"
    else:
        r.nudge(17, 0)
    r.run(1.6)
    assert r.state.preview.stacked < before / 2


def test_fast_movement_is_not_stacked(monkeypatch, tmp_path):
    r = stacking_rig(monkeypatch, tmp_path)
    before = r.controller.stack.count
    for _ in range(10):  # moving all the time, two arcminutes per second
        r.nudge(1.0, 0)
        r.run(0.5)
    assert r.controller.stack.count <= before + 2


def test_uncalibrated_shows_single_frames(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, target=M31)
    r.place(0, 0)
    r.run(4)
    assert r.state.preview.stacked == 0
    assert advice(r.ctx, guidance(r.ctx, r.now), r.now) == "Stacking needs calibration"


def test_empty_frame_stays_dark():
    flat = np.random.default_rng(1).normal(0, 0.5, (135, 240)).astype(np.float32)
    assert brighten(flat, 0.5).mean() < 60
    flat[60:70, 100:110] += 4  # barely brighter than the surroundings
    shown = brighten(flat, 0.5)
    assert shown[60:70, 100:110].mean() > shown.mean() + 80


# ---------- saving ----------
def test_capture_while_stacking_saves_everything(monkeypatch, tmp_path):
    r = stacking_rig(monkeypatch, tmp_path)
    r.state.manual_requested.set()
    r.run(0.4)
    names = [p.name for p in saved(tmp_path, "manual/*")]
    stem = names[0].removesuffix(".json")
    assert names == [stem + ".json", stem + ".png", stem + "_stack.png"]
    details = json.loads((tmp_path / "saves" / "manual" / (stem + ".json")).read_text())
    assert details["profile"] == "galaxy" and details["stacked_frames"] >= 10 and details["calibrated"]
    assert details["target"]["name"] == "Andromeda Galaxy" and details["pointing_age_s"] < 2
    assert details["exposure_us"] == 500_000 and details["target_distance_deg"] < 0.2 and details["object_detected"]
    assert r.state.captured.stacked == details["stacked_frames"] and r.state.last_result == "Saved"
    frame = np.array(Image.open(tmp_path / "saves" / "manual" / (stem + ".png")))
    assert frame.shape == (1080, 1920, 3) and 25 < frame.mean() < 35  # not brightened


def test_capture_without_target_or_stack(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path)
    r.ctx.target_state.set_target(None, None, "")
    r.ctx.telescope_state.position = None
    r.solving = False
    r.run(1)
    r.state.manual_requested.set()
    r.run(0.4)
    files = saved(tmp_path, "manual/*")
    assert [p.suffix for p in files] == [".json", ".png"]
    details = json.loads(files[0].read_text())
    assert [k for k, v in details.items() if v is None] == [
        "target", "pointing", "pointing_age_s", "target_distance_deg", "stacked_frames", "stacked_exposure_us"]


def test_saving_does_not_hold_up_live_view_and_nothing_is_lost(monkeypatch, tmp_path):
    from capture import image_store
    from capture.fake_imaging_camera import FakeImagingCamera
    from capture.imaging import ImagingController
    from observation_context import ObservationContext

    written, slow = [], threading.Event()

    class SlowStore(image_store.ImageStore):
        def save(self, frame, target, now=None, **kw):
            slow.wait(1.0)
            written.append(target)

    ctx = ObservationContext()
    camera = FakeImagingCamera()
    controller = ImagingController(camera, ctx, SlowStore(str(tmp_path)), idle_sleep=0.01)
    ctx.imaging_state.live_view = True
    thread = threading.Thread(target=controller.run, daemon=True)
    thread.start()
    for _ in range(3):
        ctx.imaging_state.manual_requested.set()
        deadline = time.monotonic() + 2
        while ctx.imaging_state.manual_requested.is_set() and time.monotonic() < deadline:
            time.sleep(0.005)
    frames = camera.frames_captured
    time.sleep(0.2)
    assert written == [] and camera.frames_captured > frames + 3
    controller.stop()
    slow.set()
    thread.join(timeout=5)
    assert written == [None] * 3
