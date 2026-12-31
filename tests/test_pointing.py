""" Telescope pointing between solves, sky offsets, solar-system targets """
import math
import time

import pytest

import observation_context
from astronomy.starfield import project_to_view
from capture.pointing import Calibration, SIDEREAL_DEG_PER_S, SkyPointing, pixel_scale, separation
from observation_context import Environment, ObservationContext, TargetState
from utils import haversine_dist, sky_offset

ARCSEC = 1 / 3600


def pointing(drift=True):
    p = SkyPointing()
    p.drift = drift
    return p


@pytest.mark.parametrize("dec", [0.0, 41.0, -30.0])
def test_unmoved_telescope_follows_the_sky(dec):
    p = pointing()
    p.add_solve(100.0, dec, 0.0, 1000.0)
    ra, dec_after = p.at(1010.0)
    assert (ra - 100.0) * 3600 == pytest.approx(150.4, rel=0.02)
    assert dec_after == dec


def test_solve_delay_is_accounted_for():
    p = pointing()
    p.add_solve(359.999, 10.0, 0.0, 1000.0)  # exposed at 1000, known 2 s later
    assert p.at(1002.0)[0] == pytest.approx((359.999 + 2 * SIDEREAL_DEG_PER_S) % 360)


def test_tracking_mount_does_not_drift():
    p = pointing(drift=False)
    p.add_solve(100.0, 41.0, 0.0, 1000.0)
    assert p.at(1010.0) == (100.0, 41.0)


def test_solves_of_an_unmoved_telescope_are_averaged():
    p = pointing()
    for i, error in enumerate([20, -20, 20, -20, 20, -20]):
        t = 1000.0 + i
        p.add_solve(100.0 + i * SIDEREAL_DEG_PER_S, 41.0 + error * ARCSEC, 359.9 if i % 2 else 0.1, t)
    ra, dec = p.at(1005.0)
    assert abs(dec - 41.0) < 8 * ARCSEC and p.fix.still_since == 1000.0 and p.fix.speed == 0
    assert abs((p.fix.roll + 180) % 360 - 180) < 0.1  # averaged across 0/360


def test_movement_starts_over():
    p = pointing()
    p.add_solve(100.0, 41.0, 0.0, 1000.0)
    p.add_solve(100.5, 41.5, 0.0, 1001.0)
    assert p.fix[:2] == (100.5, 41.5) and p.fix.still_since == 1001.0
    assert p.fix.speed == pytest.approx(separation((100.004, 41.0), (100.5, 41.5)), rel=0.01)


def test_telescope_state_uses_the_model():
    ctx = ObservationContext()
    ctx.telescope_state.pointing.drift = True
    ctx.telescope_state.solve_result((100.0, 41.0), 12.0, t=time.time() - 10)
    assert (ctx.telescope_state.position[0] - 100.0) * 3600 == pytest.approx(150.4, rel=0.02)
    assert ctx.telescope_state.roll == 12.0


@pytest.mark.parametrize("roll", [0, 64, 200])
def test_sky_offset_agrees_with_navigation(roll):
    center, target = (280.0, 41.0), (281.0, 41.6)
    x, y = sky_offset(*center, *target, roll)
    nav = project_to_view([{"RAdeg": target[0], "DEdeg": target[1]}], *center, 1, roll, False)[0]
    assert (x, y) == pytest.approx((nav["x"], nav["y"]), rel=1e-3)
    assert math.hypot(x, y) == pytest.approx(math.degrees(haversine_dist(*center, *target)))


def test_sky_offset_behind_and_same_position():
    assert math.hypot(*sky_offset(0, 0, 170, 0)) == pytest.approx(170)
    assert sky_offset(10, 41, 10, 41) == pytest.approx((0, 0))


@pytest.mark.parametrize("mirrored", [False, True])
def test_calibration_round_trip(mirrored):
    c = Calibration(rotation=200.0, mirrored=mirrored)
    assert c.finder_to_sensor(*c.sensor_to_finder(0.1, 0.03)) == pytest.approx((0.1, 0.03))
    assert Calibration(rotation=90).sensor_to_finder(1, 0) == pytest.approx((0, 1))


def test_field_size():
    assert 1920 * 60 * pixel_scale(1200) == pytest.approx(15.95, abs=0.01)


def test_environment_time_is_current(monkeypatch):
    env = Environment()
    now = time.time()
    monkeypatch.setattr(observation_context.time, "time", lambda: now)
    first = env.time
    assert abs(first.utc_datetime().timestamp() - now) < 2
    assert env.time is first
    now += 1.5
    assert env.time is not first


class MovingCatalog:
    """ The Moon, moving about half a degree per hour """
    hours = 0.0

    def current_solar_position(self, name):
        return {"RAdeg": 100.0 + 0.55 * self.hours, "DEdeg": 20.0} if name == "MOON" else None


def test_moving_target_is_refreshed():
    target, catalog = TargetState(), MovingCatalog()
    target.set_target(100.0, 20.0, "MOON", "moon", moving=True)
    revision = target.revision
    catalog.hours = 1.0
    target.refresh(catalog)
    assert target.ra == pytest.approx(100.55) and target.revision == revision

    target.set_target(10.0, 41.0, "M31", "galaxy")
    target.refresh(catalog)
    assert (target.ra, target.dec) == (10.0, 41.0) and target.revision == revision + 1


def test_refresh_thread_updates_target(monkeypatch):
    import threading
    import main
    monkeypatch.setattr(main, "TARGET_REFRESH_S", 0.01)
    target, catalog, stop = TargetState(), MovingCatalog(), threading.Event()
    target.set_target(100.0, 20.0, "MOON", "moon", moving=True)
    catalog.hours = 2.0
    thread = threading.Thread(target=main.refresh_targets, args=(target, catalog, stop), daemon=True)
    thread.start()
    stop.wait(0.2)
    stop.set()
    thread.join(timeout=2)
    assert target.ra == pytest.approx(101.1)
    monkeypatch.undo()
    assert main.TARGET_REFRESH_S <= 30


def test_reselecting_the_same_target_keeps_revision():
    target = TargetState()
    target.set_target(10.0, 41.0, "M31", "galaxy")
    revision = target.revision
    target.set_target(10.0, 41.0, "M31", "galaxy")
    assert target.revision == revision
