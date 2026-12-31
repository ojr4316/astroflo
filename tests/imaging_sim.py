""" Helpers: an imaging controller under a simulated sky, on a simulated clock """
import time

import numpy as np

from capture import image_store
from capture.fake_imaging_camera import FakeImagingCamera
from capture.imaging import ImagingController
from capture.pointing import Calibration, pixel_scale
from capture.sim_sky import SimulatedSky, SimulatedTelescope
from config import SettingsStore
from observation_context import ObservationContext

VEGA = (279.234, 38.784, "Vega", "star")
SATURN = (10.0, 5.0, "SATURN", "planet")
MAGNITUDES = {"Vega": 0.0, "SATURN": 0.5, "JUPITER": -2.5, "ALCYONE": 2.88}
M31 = (10.685, 41.269, "Andromeda Galaxy", "galaxy")
CAMERA = Calibration(8 / 60 * 0.8, -8 / 60 * 0.6, 30.0)     # 8' away, turned by 30 degrees


class Rig:
    """ Everything runs on `now`; `run()` alternates solves and camera frames like the real threads """

    def __init__(self, monkeypatch, tmp_path, target=VEGA, camera=CAMERA, solve_every=1.0, solve_noise=10 / 3600,
                 calibrated=False, focal_length=1200.0, live=True, **sky):
        self.now = 1_800_000_000.0
        monkeypatch.setattr(time, "time", lambda: self.now)
        monkeypatch.setattr(time, "monotonic", lambda: self.now)
        self.rng = np.random.default_rng(5)
        self.ctx = ctx = ObservationContext()
        self.state = ctx.imaging_state
        ctx.telescope_state.pointing.drift = True
        ctx.solver_state.target_pixel = (250, 260)
        self.select(target)
        self.solve_every, self.solve_noise = solve_every, solve_noise
        self.solving = True
        self.next_solve = self.now
        self.telescope = SimulatedTelescope(target[0], target[1], now=self.now)
        self.sky = SimulatedSky(self.telescope, ctx.target_state, focal_length, camera, **sky)
        self.camera = FakeImagingCamera(sky=self.sky, seed=2)
        self.settings = SettingsStore(str(tmp_path / "settings.json"), legacy_path=None)
        self.controller = ImagingController(self.camera, ctx, image_store.ImageStore(str(tmp_path / "saves")),
                                            reconnect_interval=0, idle_sleep=0, settings=self.settings)
        self.state.live_view = live
        if calibrated:
            self.state.calibration = Calibration(camera.offset_x, camera.offset_y, camera.rotation, False, (250, 260))

    def select(self, target):
        self.ctx.target_state.set_target(*target, mag=MAGNITUDES.get(target[2]))

    def place(self, column_offset=0.0, row_offset=0.0):
        """ Point the telescope so that the target is this many pixels from the sensor's center """
        target = self.ctx.target_state
        for _ in range(4):
            col, row = self.sky.target_pixel(self.now)
            k = pixel_scale(self.sky.focal_length)
            error = self.sky.camera.sensor_to_finder((col - 960 - column_offset) * k, (540 + row_offset - row) * k)
            a = np.radians(-self.telescope.roll)
            x, y = error[0] * np.cos(a) - error[1] * np.sin(a), error[0] * np.sin(a) + error[1] * np.cos(a)
            ra, dec = self.telescope.at(self.now)
            self.telescope.point_at(ra - x / np.cos(np.radians(target.dec)), dec + y, self.now)

    def nudge(self, ra_arcmin=0.0, dec_arcmin=0.0):
        ra, dec = self.telescope.at(self.now)
        self.telescope.point_at(ra + ra_arcmin / 60 / np.cos(np.radians(dec)), dec + dec_arcmin / 60, self.now)

    def solve(self):
        ra, dec = self.telescope.at(self.now)
        error = self.rng.normal(0, self.solve_noise, 2)
        self.ctx.telescope_state.solve_result((ra + error[0], dec + error[1]), self.telescope.roll, self.now)
        self.ctx.solver_state.last_solved = self.now

    def run(self, seconds=None, until=None, limit=60.0):
        """ Advance until the condition holds (returns True) or the time is over """
        end = self.now + (limit if seconds is None else seconds)
        while self.now < end:
            if self.solving and self.now >= self.next_solve:
                self.solve()
                self.next_solve = self.now + self.solve_every
            self.now += max(0.1, self.camera.exposure_us / 1e6)
            self.controller.step()
            if until is not None and until():
                return True
        return until is None
