""" Capture profiles, exposure control per profile, and choices made on the device """
import pytest

from capture.auto_exposure import OBJECT_HIGH, OBJECT_LOW
from capture.imaging_camera import ImagingLimits
from capture.profiles import (PROFILES, exposure_steps, gain_steps, next_step, profile_for, search_settings,
                              start_settings)
from tests.imaging_sim import M31, SATURN, VEGA, Rig

MOON = (50.0, 20.0, "MOON", "moon", True)


@pytest.mark.parametrize("kind,name", [("moon", "moon"), ("planet", "planet"), ("star", "star"), ("cluster", "cluster"),
                                       ("galaxy", "galaxy"), ("nebula", "galaxy"), (None, "star"), ("?", "star")])
def test_profile_for_kind(kind, name):
    assert profile_for(kind).name == name


def test_start_settings():
    limits = ImagingLimits(100, 500_000, 0, 200)
    assert start_settings(PROFILES["moon"], limits) == (2_000, 0)
    assert start_settings(PROFILES["galaxy"], limits) == (500_000, 200)
    assert [p.name for p in PROFILES.values() if p.stack] == ["cluster", "galaxy"]


def test_steps_and_automatic():
    steps = exposure_steps(ImagingLimits(100, 500_000, 0, 100))
    assert steps[0] == 100 and steps[-1] == 500_000 and 20_000 in steps and steps == sorted(set(steps))
    assert next_step(steps, None, 42_000, 1) == 50_000       # from automatic: next to the current value
    assert next_step(steps, None, 42_000, -1) == 20_000
    assert next_step(steps, 50_000, 0, 1) == 100_000
    assert next_step(steps, 500_000, 0, 1) is None           # past the end: automatic
    assert next_step(steps, 100, 0, -1) is None
    assert next_step(steps, None, 500_000, 1) == 500_000
    assert gain_steps(ImagingLimits(0, 1, 0, 50)) == [0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50]


def test_small_planet_is_found_and_not_saturated(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, target=SATURN, calibrated=True, brightness=20_000.0)
    r.place(5000, 0)
    r.run(3)
    assert (r.camera.exposure_us, r.camera.gain) == search_settings(r.camera.limits)
    r.place(-200, 0)
    r.run(5)
    d = r.state.detection
    assert OBJECT_LOW <= d.peak <= OBJECT_HIGH and r.camera.exposure_us <= 30_000
    assert float(r.controller.camera.capture()[..., 0].mean()) < 40  # although the frame is black


def test_dim_planet_stays_at_the_search_exposure(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, target=SATURN, calibrated=True, brightness=20.0)
    r.place(-200, 0)
    seen = 0
    for _ in range(20):
        r.run(0.5)
        seen += r.state.detection is not None
    assert seen >= 16  # doesn't alternate between finding and losing it


def test_moon_profile(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, target=MOON, calibrated=True)
    r.place(0, 0)
    r.run(3)
    assert r.state.profile == "moon" and r.state.detection.large and r.state.preview.stacked == 0
    assert r.camera.exposure_us <= 50_000
    assert r.state.preview.image.std() > 20  # surface detail


def test_fixed_values_leave_the_other_automatic(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, target=SATURN, calibrated=True)
    r.place(-200, 0)
    r.state.exposure_override = 2_000.0
    for _ in range(20):
        r.run(0.2)
        assert r.camera.exposure_us == 2_000
    assert r.camera.gain > 50 and OBJECT_LOW <= r.state.detection.peak <= OBJECT_HIGH
    r.state.exposure_override, r.state.gain_override = None, 0.0
    r.run(4)
    assert r.camera.gain == 0 and r.camera.exposure_us > 2_000
    r.state.gain_override = None
    r.run(2)
    assert OBJECT_LOW <= r.state.detection.peak <= OBJECT_HIGH


def test_choices_end_with_the_target(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, target=VEGA)
    r.run(1)
    assert r.state.profile == "star"
    r.state.profile_override, r.state.exposure_override = "planet", 2_000.0
    r.state.gain_override, r.state.stack_override = 10.0, True
    r.run(1)
    assert r.state.profile == "planet" and r.camera.exposure_us == 2_000
    r.select(M31)
    r.run(1)
    s = r.state
    assert s.profile == "galaxy" and r.camera.exposure_us == r.camera.limits.max_exposure_us
    assert (s.profile_override, s.exposure_override, s.gain_override, s.stack_override) == (None,) * 4
