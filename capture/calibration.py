"""
Imaging camera calibration: follow a bright object drifting through the field of an unmoved telescope.

Its path gives the camera's rotation (the sky's direction of motion is known), its speed checks the focal
length and that the telescope was still, and its position gives the offset to the solved position.
"""
import math
from typing import Optional, Tuple

import numpy as np

from capture.detect import Detection
from capture.pointing import Calibration, SIDEREAL_DEG_PER_S, SkyPointing, pixel_to_sensor

MAX_DURATION_S = 15.0
MAX_PATH_PX = 200.0
MIN_PATH_PX = 60.0          # enough for the direction when the object leaves the field early
MIN_POINTS = 5
MAX_DECLINATION = 75.0      # drift is too slow closer to the pole
MAX_SPEED_ERROR = 0.10
MAX_OFFSET_DEG = 3.0
LOST_FRAMES = 5


class CalibrationError(Exception):
    """ The message is shown on the device: keep it short """


CALIBRATION_KINDS = ("star", "planet")  # small enough to measure exactly


def check_start(ctx, detection: Optional[Detection], solve_fresh: bool):
    target = ctx.target_state
    if not target.has_target():
        raise CalibrationError("Select a bright star first")
    if target.kind == "moon":
        raise CalibrationError("Moon is too large: use a star")
    if target.kind not in CALIBRATION_KINDS:
        raise CalibrationError("Select a bright star first")
    if detection is None or detection.large:
        raise CalibrationError("Nothing visible to calibrate on")
    if abs(target.dec) > MAX_DECLINATION:
        raise CalibrationError("Too close to the pole")
    if not ctx.telescope_state.pointing.drift:
        raise CalibrationError("Needs sky drift (see settings)")
    if not solve_fresh:
        raise CalibrationError("No recent finder position")


class CalibrationRun:

    def __init__(self, start: float):
        self.start = start
        self.points = []    # (time, column, row)
        self.lost = 0

    def path_px(self) -> float:
        a, b = self.points[0], self.points[-1]
        return math.hypot(b[1] - a[1], b[2] - a[2])

    def add(self, detection: Optional[Detection], now: float) -> bool:
        """ Returns True when enough was seen """
        if detection is None or detection.large:
            self.lost += 1
            if self.lost < LOST_FRAMES:
                return False
            if len(self.points) >= MIN_POINTS and self.path_px() >= MIN_PATH_PX:
                return True
            raise CalibrationError("Lost the object")
        self.lost = 0
        self.points.append((detection.time, detection.x, detection.y))
        if len(self.points) < MIN_POINTS:
            return False
        return self.path_px() >= MAX_PATH_PX or now - self.start >= MAX_DURATION_S

    def solve(self, pointing: SkyPointing, target: Tuple[float, float], focal_length: float,
              mirrored: bool = False, finder_pixel=None) -> Calibration:
        """ Raises CalibrationError when the path isn't the sky's drift """
        if pointing.fix is None or pointing.fix.still_since > self.points[0][0]:
            raise CalibrationError("Telescope moved")
        t = np.array([p[0] for p in self.points])
        sensor = np.array([pixel_to_sensor(col, row, focal_length) for _, col, row in self.points])
        if mirrored:
            sensor[:, 0] *= -1
        t0 = t - t.mean()
        velocity, center = np.polyfit(t0, sensor, 1)
        residual = np.sqrt(((sensor - (velocity * t0[:, None] + center)) ** 2).sum(axis=1).mean())
        speed = math.hypot(*velocity)
        expected = SIDEREAL_DEG_PER_S * math.cos(math.radians(target[1]))
        path = speed * (t[-1] - t[0])
        if path <= 0 or residual > 0.05 * path:
            raise CalibrationError("Path not straight: moved?")
        if abs(speed / expected - 1) > MAX_SPEED_ERROR:
            raise CalibrationError(f"Moved, or focal length {focal_length * speed / expected:.0f}mm?")

        sky = np.array([pointing.offset_to(*target, ti) for ti in t])
        drift = sky[-1] - sky[0]
        rotation = math.degrees(math.atan2(drift[1], drift[0]) - math.atan2(velocity[1], velocity[0])) % 360
        turn = Calibration(rotation=rotation)       # mirroring is already in `sensor`
        offset = (sky - np.array([turn.sensor_to_finder(*s) for s in sensor])).mean(axis=0)
        if math.hypot(*offset) > MAX_OFFSET_DEG:
            raise CalibrationError("Too far from target: wrong star?")
        return Calibration(float(offset[0]), float(offset[1]), rotation, mirrored, finder_pixel)
