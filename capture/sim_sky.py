""" Simulated telescope and sky: the fake solver reports where it points, the fake imaging camera shows what is there """
import math
import threading
import time
from typing import Optional

import numpy as np

from capture.pointing import Calibration, SIDEREAL_DEG_PER_S, sensor_to_pixel, separation
from utils import radec_to_vector, sky_offset

WIDTH, HEIGHT = 1920, 1080
PUSH_WHEN_OFF_DEG = 0.1    # the simulated user recenters a target that drifted this far
PUSH_FRACTION = 0.4        # of the remaining distance, per solve


class SimulatedTelescope:
    """ An unmoved telescope under the rotating sky, until it is pointed elsewhere """

    def __init__(self, ra: float, dec: float, roll: float = 20.0, now: Optional[float] = None):
        self.roll = roll
        self._lock = threading.Lock()
        self.point_at(ra, dec, now)

    def point_at(self, ra: float, dec: float, t: Optional[float] = None):
        with self._lock:
            self._where = (float(ra) % 360, float(dec), time.time() if t is None else t)

    def at(self, t: float):
        ra, dec, since = self._where
        return (ra + SIDEREAL_DEG_PER_S * (t - since)) % 360, dec

    def aim_for(self, target, camera: Calibration):
        """ Position that puts the target in the center of the imaging camera """
        a = math.radians(-self.roll)
        x = camera.offset_x * math.cos(a) - camera.offset_y * math.sin(a)
        y = camera.offset_x * math.sin(a) + camera.offset_y * math.cos(a)
        return target.ra + x / math.cos(math.radians(target.dec)), target.dec - y

    def push_towards(self, ra: float, dec: float, t: float):
        """ Like a user following the directions: part of the way each time """
        here = self.at(t)
        off = separation(here, (ra, dec))
        if off < PUSH_WHEN_OFF_DEG:
            return
        if off < 2 * PUSH_WHEN_OFF_DEG:
            self.point_at(ra, dec, t)
            return
        a, b = radec_to_vector(*here), radec_to_vector(ra, dec)
        angle, f = math.radians(off), PUSH_FRACTION
        v = (math.sin((1 - f) * angle) * a + math.sin(f * angle) * b) / max(math.sin(angle), 1e-9)
        self.point_at(math.degrees(math.atan2(v[1], v[0])), math.degrees(math.asin(np.clip(v[2], -1, 1))), t)


class SimulatedSky:
    """ What the imaging camera sees: only the selected target, drawn where the telescope's pointing puts it """

    # Brightness at gain 0 in levels per second (planet/moon: surface, others: peak)
    BRIGHTNESS = {"star": 3_000.0, "planet": 1_000.0, "moon": 30_000.0, "cluster": 0.6, "galaxy": 0.07, "nebula": 0.1}

    def __init__(self, telescope: SimulatedTelescope, target_state, focal_length: float = 1200.0,
                 camera: Calibration = Calibration(), noise: float = 8.0, black: float = 30.0, step: int = 1,
                 brightness: Optional[float] = None):
        """ noise and black level at maximum gain; step: distance between the camera's brightness levels """
        self.telescope = telescope
        self.target = target_state
        self.focal_length = focal_length
        self.camera = camera
        self.noise, self.black, self.step = noise, black, step
        self.brightness = brightness
        self._noise = None

    def target_pixel(self, t: float):
        """ (column, row) of the target on the sensor, or None without a target """
        if not self.target.has_target():
            return None
        ra, dec = self.telescope.at(t)
        x, y = sky_offset(ra, dec, self.target.ra, self.target.dec, self.telescope.roll)
        sensor = self.camera.finder_to_sensor(x - self.camera.offset_x, y - self.camera.offset_y)
        return sensor_to_pixel(*sensor, self.focal_length)

    def _draw(self, image, col, row, radius, shape):
        """ Add shape(distance in pixels) around a position, only where it is on the sensor """
        x0, x1 = max(0, int(col - radius)), min(WIDTH, int(col + radius) + 1)
        y0, y1 = max(0, int(row - radius)), min(HEIGHT, int(row + radius) + 1)
        if x0 < x1 and y0 < y1:
            y, x = np.ogrid[y0:y1, x0:x1]
            image[y0:y1, x0:x1] += shape(np.hypot(x - col, y - row)).astype(np.float32)

    def scene(self, t: float) -> np.ndarray:
        image = np.zeros((HEIGHT, WIDTH), np.float32)
        pixel = self.target_pixel(t)
        if pixel is None or max(abs(pixel[0] - WIDTH / 2), abs(pixel[1] - HEIGHT / 2)) > 6000:
            return image
        kind, (col, row) = self.target.kind, pixel
        level = self.brightness or self.BRIGHTNESS.get(kind, self.BRIGHTNESS["star"])
        if kind == "moon":
            self._draw(image, col, row, 1880, lambda d: level * (d < 1870) * (0.8 + 0.2 * np.cos(d / 60)))
        elif kind == "planet":
            self._draw(image, col, row, 40, lambda d: level * np.clip(21 - d, 0, 1))
        elif kind in ("galaxy", "nebula"):
            self._draw(image, col, row, 900, lambda d: level * np.exp(-(d / 90) ** 1.2))
        elif kind == "cluster":
            rng = np.random.default_rng(3)
            for dx, dy, size in zip(rng.normal(0, 60, 80), rng.normal(0, 60, 80), rng.uniform(0.3, 1, 80)):
                self._draw(image, col + dx, row + dy, 16, lambda d: level * size * np.exp(-(d / 4.5) ** 2))
        else:
            self._draw(image, col, row, 24, lambda d: level * np.exp(-(d / 4.5) ** 2))
        return image

    def frame(self, t: float, exposure_us: float, gain_factor: float, gain_fraction: float, rng) -> np.ndarray:
        """ Grayscale uint8 frame; t: middle of the exposure """
        level = self.scene(t)
        level *= exposure_us / 1e6 * gain_factor
        noise = self.noise * gain_fraction
        if noise > 0:    # one noise pattern, shifted differently for each frame: much faster than new noise
            if self._noise is None:
                self._noise = rng.standard_normal((HEIGHT + 499, WIDTH + 499), np.float32)
            y, x = rng.integers(0, 500, 2)
            level += self._noise[y: y + HEIGHT, x: x + WIDTH] * noise
        level += self.black * gain_fraction + self.step / 2
        if self.step != 1:
            level = np.floor(level / self.step) * self.step
        return np.clip(level, 0, 255, out=level).astype(np.uint8)
