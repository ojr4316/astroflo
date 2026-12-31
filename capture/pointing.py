"""
Where the telescope and the imaging camera point.

Frames used here (all offsets in degrees):
- finder frame: x right, y up in the solved finder image. This is also "push right / push up",
  and the orientation of the Navigation screen.
- sensor frame: x right, y up in the imaging camera's picture, from its centre.
Calibration is the rotation from sensor to finder frame plus the offset of the sensor's centre
from the solved position.
"""
import math
import threading
import time
from dataclasses import dataclass
from typing import NamedTuple, Optional, Tuple

from utils import haversine_dist, sky_offset

# SV105 (Sony IMX307): 1920x1080 at 2.9 um
SENSOR_WIDTH_PX = 1920
SENSOR_HEIGHT_PX = 1080
PIXEL_MM = 0.0029

SIDEREAL_DEG_PER_S = 15.041068 / 3600   # how fast an unmoved telescope sweeps through right ascension
SAME_POSITION_DEG = 1.0 / 60            # solves closer than this belong to an unmoved telescope
MAX_AVERAGED = 5
MAX_GAP_S = 10.0


class Fix(NamedTuple):
    """ Solved position at time t. ra/dec average the solves since `still_since`. """
    ra: float
    dec: float
    roll: float
    t: float
    still_since: float
    count: int = 1
    speed: float = 0.0   # deg/s between the last two solves, 0 while unmoved


def separation(a, b) -> float:
    return math.degrees(haversine_dist(a[0], a[1], b[0], b[1]))


def _wrap(deg: float) -> float:
    return (deg + 180.0) % 360.0 - 180.0


class SkyPointing:
    """ Telescope pointing at any time, from the finder's solves. Written by the solver thread, read by all. """

    def __init__(self):
        self.drift = False    # follow the sky's rotation between solves (off: tracking mount)
        self.fix: Optional[Fix] = None   # replaced as a whole, so readers need no lock
        self._lock = threading.Lock()

    def _rate(self) -> float:
        return SIDEREAL_DEG_PER_S if self.drift else 0.0

    def set(self, ra: float, dec: float, roll: float = 0.0, t: Optional[float] = None):
        """ Known position without history """
        t = time.time() if t is None else t
        self.fix = Fix(float(ra), float(dec), float(roll), t, t)

    def add_solve(self, ra: float, dec: float, roll: float, t: float):
        with self._lock:
            last = self.fix
            if last is None or not 0 <= t - last.t <= MAX_GAP_S:
                self.set(ra, dec, roll, t)
                return
            expected_ra = last.ra + self._rate() * (t - last.t)
            moved = separation((expected_ra, last.dec), (ra, dec))
            if moved > SAME_POSITION_DEG:
                speed = moved / max(t - last.t, 1e-3)
                self.fix = Fix(float(ra), float(dec), float(roll), t, t, 1, speed)
                return
            n = min(last.count + 1, MAX_AVERAGED)
            self.fix = Fix((expected_ra + _wrap(ra - expected_ra) / n) % 360, last.dec + (dec - last.dec) / n,
                           (last.roll + _wrap(roll - last.roll) / n) % 360, t, last.still_since, last.count + 1, 0.0)

    def at(self, t: float) -> Optional[Tuple[float, float]]:
        """ (ra, dec) at time t, or None before the first solve """
        fix = self.fix
        if fix is None:
            return None
        if not self.drift:
            return fix.ra, fix.dec
        return (fix.ra + SIDEREAL_DEG_PER_S * (t - fix.t)) % 360, fix.dec

    def offset_to(self, ra: float, dec: float, t: float) -> Optional[Tuple[float, float]]:
        """ Finder-frame offset (x right, y up) of a sky position at time t """
        fix = self.fix
        if fix is None:
            return None
        p = self.at(t)
        return sky_offset(p[0], p[1], ra, dec, fix.roll)


# ---------- imaging camera ----------
def pixel_scale(focal_length_mm: float) -> float:
    """ Degrees per sensor pixel """
    return math.degrees(math.atan(PIXEL_MM / focal_length_mm))


@dataclass(frozen=True)
class Calibration:
    offset_x: float = 0.0    # sensor centre relative to the solved position, finder frame, degrees
    offset_y: float = 0.0
    rotation: float = 0.0    # degrees, sensor -> finder frame, counter-clockwise
    mirrored: bool = False
    finder_pixel: Optional[Tuple[int, int]] = None   # finder alignment it was made with

    def sensor_to_finder(self, x: float, y: float) -> Tuple[float, float]:
        """ Direction/offset from the sensor's centre, in the finder frame """
        if self.mirrored:
            x = -x
        a = math.radians(self.rotation)
        return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)

    def finder_to_sensor(self, x: float, y: float) -> Tuple[float, float]:
        a = math.radians(self.rotation)
        sx, sy = x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)
        return (-sx if self.mirrored else sx), sy


def pixel_to_sensor(col: float, row: float, focal_length_mm: float) -> Tuple[float, float]:
    k = pixel_scale(focal_length_mm)
    return (col - SENSOR_WIDTH_PX / 2) * k, (SENSOR_HEIGHT_PX / 2 - row) * k


def sensor_to_pixel(x: float, y: float, focal_length_mm: float) -> Tuple[float, float]:
    k = pixel_scale(focal_length_mm)
    return SENSOR_WIDTH_PX / 2 + x / k, SENSOR_HEIGHT_PX / 2 - y / k


def finder_pixel(target_pixel) -> Optional[Tuple[int, int]]:
    return None if target_pixel is None else (int(round(float(target_pixel[0]))), int(round(float(target_pixel[1]))))
