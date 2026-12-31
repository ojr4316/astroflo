""" Imaging calibration under the simulated sky, and where the calibrated camera points """
import math
import time

import pytest

from capture.guidance import guidance, target_in_field, valid_calibration
from capture.pointing import Calibration
from config import SettingsStore
from observation_context import ObservationContext
from tests.imaging_sim import CAMERA, M31, SATURN, VEGA, Rig


def calibrate(r, during=None):
    r.run(4)  # find the star and settle the exposure
    r.state.calibration_requested.set()
    r.run(1)
    if during:
        during()
    r.run(until=lambda: not r.state.calibrating, limit=30)
    return r.state.calibration


@pytest.mark.parametrize("target", [VEGA, SATURN], ids=lambda t: t[2])
def test_calibration_measures_offset_and_rotation(monkeypatch, tmp_path, target):
    r = Rig(monkeypatch, tmp_path, target=target)
    r.place(-300, 100)
    c = calibrate(r)
    assert r.state.message == "Calibrated"
    assert math.hypot(c.offset_x - CAMERA.offset_x, c.offset_y - CAMERA.offset_y) * 60 < 0.5
    assert abs((c.rotation - CAMERA.rotation + 180) % 360 - 180) < 1
    assert c.finder_pixel == (250, 260)

    # kept across a restart
    ctx = ObservationContext()
    ctx.apply_settings(SettingsStore(r.settings.path, legacy_path=None).settings)
    assert ctx.imaging_state.calibration == c


def test_guidance_after_calibration_on_another_target(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path)
    r.place(-300, 100)
    calibrate(r)
    r.select((300.0, 25.0, "Elsewhere", "planet"))  # about 22 degrees away
    r.telescope.point_at(299.5, 25.3, r.now)
    r.run(3)
    r.place(0, 0)     # really at the center of the sensor ...
    r.run(5)
    r.state.detection = None
    assert guidance(r.ctx, r.now).distance * 60 < 2   # ... and predicted there


@pytest.mark.parametrize("name,setup,during,message", [
    ("moved", {}, lambda r: r.nudge(0, 3), "moved"),
    ("nothing there", {"place": (5000, 0)}, None, "Nothing visible"),
    ("pole", {"target": (40.0, 80.0, "Star", "star")}, None, "pole"),
    ("moon", {"target": (40.0, 20.0, "MOON", "moon", True)}, None, "Moon is too large"),
    ("galaxy", {"target": M31}, None, "bright star"),
    ("focal length", {"focal_length": 2400.0}, None, "240"),
    ("no solves", {"solving": False}, None, "No recent finder position"),
])
def test_refused_calibration_keeps_the_old_one(monkeypatch, tmp_path, name, setup, during, message):
    place, solving = setup.pop("place", (-300, 100)), setup.pop("solving", True)
    r = Rig(monkeypatch, tmp_path, **setup)
    r.place(*place)
    old = r.state.calibration = Calibration(0.01, 0.02, 3.0, False, (250, 260))
    if not solving:
        r.run(4)
        r.solving = False
        r.run(11)
        r.place(-300, 100)
        r.run(4)
    calibrate(r, (lambda: during(r)) if during else None)
    assert message.lower() in r.state.message.lower(), r.state.message
    assert r.state.calibration is old and not r.state.calibrating
    assert r.settings.settings.imaging_guide.calibrated_at == ""


def test_small_unnoticed_push_is_refused(monkeypatch, tmp_path):
    """ Too small for the finder to call it movement, but the star's path has a kink """
    r = Rig(monkeypatch, tmp_path, solve_noise=0)
    r.place(-300, 100)
    assert calibrate(r, lambda: (r.run(3), r.nudge(0, 0.7))) is None
    assert "moved" in r.state.message.lower()


def test_leaving_the_screen_stops_calibration(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path)
    r.place(-300, 100)
    r.run(4)
    r.state.calibration_requested.set()
    r.run(1)
    assert r.state.calibrating
    r.state.live_view = False
    r.run(1)
    assert not r.state.calibrating and r.state.calibration is None


# ---------- in-field test ----------
@pytest.fixture
def ctx():
    c = ObservationContext()
    c.solver_state.target_pixel = (250, 260)
    c.target_state.set_target(100.0, 0.0, "Star")
    c.solver_state.last_solved = time.time()
    c.imaging_state.calibration = Calibration(0, 0, 0, False, (250, 260))
    return c


def at(ctx, right_arcmin, up_arcmin):
    """ In field with the target this far from the solved position? """
    ctx.telescope_state.position = (100.0 + right_arcmin / 60, -up_arcmin / 60)
    return target_in_field(ctx)


def test_in_field_follows_the_sensor_outline(ctx):
    assert at(ctx, 0, 0) and at(ctx, 7, 0) and at(ctx, 0, -4)
    assert not at(ctx, 9, 0) and not at(ctx, 0, 7)


def test_in_field_with_rotation_and_offset(ctx):
    ctx.imaging_state.calibration = Calibration(0, 0, 90, False, (250, 260))
    assert at(ctx, 0, 7) and not at(ctx, 7, 0)
    ctx.imaging_state.calibration = Calibration(20 / 60, 0, 0, False, (250, 260))
    assert at(ctx, 20, 0) and not at(ctx, 0, 0)


def test_uncalibrated_uses_the_enclosing_circle(ctx):
    ctx.imaging_state.calibration = None
    assert at(ctx, 0, 7) and at(ctx, 9, 0) and not at(ctx, 0, 9.5)


def test_realigned_finder_needs_a_new_calibration(ctx):
    assert valid_calibration(ctx) is not None
    ctx.solver_state.target_pixel = (251, 260)
    assert valid_calibration(ctx) is None and at(ctx, 0, 7)  # back to the circle


def test_stale_solve_is_never_in_field(ctx):
    ctx.telescope_state.position = (100.0, 0.0)
    ctx.solver_state.last_solved = time.time() - 11
    assert not target_in_field(ctx) and not target_in_field(ctx, detection=object())


def test_detection_counts_as_in_field(ctx):
    assert not at(ctx, 0, 5)
    assert target_in_field(ctx, detection=object())
