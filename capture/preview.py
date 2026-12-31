""" Pictures of the imaging camera's view for the device's screen: brightened live view and stacking """
from collections import deque
from dataclasses import dataclass
from typing import Optional, Tuple

import cv2
import numpy as np

from capture.detect import BIN, Detection, Reduced, find_object
from capture.pointing import SENSOR_HEIGHT_PX, SENSOR_WIDTH_PX

MIN_RANGE = 12.0          # brightness range shown for a single frame: an empty frame stays dark
NOISE_RANGE = 10.0        # ... and at least this many times the noise
SOFTENING = 0.15          # asinh curve: smaller lifts faint detail more

MAX_STACK_SPEED = 60 / 3600     # deg/s: frames taken while moving faster are not used
MIN_OVERLAP = 0.5
MAX_WAITING = 40                # frames waiting for a solve that confirms where they pointed


@dataclass(frozen=True)
class Preview:
    image: np.ndarray          # uint8 grayscale, 1/8 size, sensor orientation
    time: float                # middle of the (last) exposure
    exposure_us: float
    gain: float
    stacked: int = 0           # frames in the stack, 0 for a single frame
    total_exposure_us: float = 0.0


def brighten(flat: np.ndarray, noise: float, faint: bool = False, valid: Optional[np.ndarray] = None,
             min_range: float = MIN_RANGE) -> np.ndarray:
    """ Background to black, asinh curve. faint: let bright stars clip to show more of the rest. """
    values = flat if valid is None else flat[valid]
    if values.size == 0:
        return np.zeros(flat.shape, np.uint8)
    lo = float(np.median(values))
    top = float(np.percentile(values, 99.7) if faint else values.max())
    span = max(top - lo, min_range, NOISE_RANGE * noise)
    x = np.clip((flat - lo) / span, 0, 1)
    return (np.arcsinh(x / SOFTENING) / np.arcsinh(1 / SOFTENING) * 255).astype(np.uint8)


def show_bright(image: np.ndarray) -> np.ndarray:
    """ Large bright objects (Moon): plain contrast, no lifting of faint parts """
    lo, hi = np.percentile(image, (1, 99.9))
    return (np.clip((image - lo) / max(hi - lo, 30.0), 0, 1) * 255).astype(np.uint8)


def single_frame(reduced: Reduced, time: float, exposure_us: float, gain: float, faint: bool = False) -> Preview:
    image = show_bright(reduced.image) if reduced.bright else brighten(reduced.flat, reduced.noise, faint)
    return Preview(image, time, exposure_us, gain)


class Stack:
    """
    Average of frames aligned to the sky. Frames wait until a solve shows that the telescope was still when
    they were taken; `locate(t)` then gives the sensor pixel where a fixed point of the sky was at time t.
    """

    def __init__(self):
        self.waiting = deque(maxlen=MAX_WAITING)
        self.key = None
        self.clear()

    def clear(self):
        self.sum = self.weight = None
        self.count = 0
        self.total_exposure_us = 0.0
        self.anchor: Optional[Tuple[float, float]] = None        # where the fixed point was in the first frame
        self.anchor_object: Optional[Detection] = None
        self.step = 0.0

    def restart(self, key):
        """ Forget everything if the target or settings changed """
        if key != self.key:
            self.key = key
            self.waiting.clear()
            self.clear()

    def add(self, reduced: Reduced, detection: Optional[Detection], time: float, exposure_us: float):
        self.waiting.append((reduced.flat, reduced.step, detection, time, exposure_us))

    def process(self, still_since: float, confirmed_until: float, speed: float, locate):
        """ Use waiting frames exposed between the two times; drop the ones from before the telescope was still """
        while self.waiting and self.waiting[0][3] <= confirmed_until:
            flat, step, detection, t, exposure_us = self.waiting.popleft()
            position = locate(t)
            if t >= still_since and speed <= MAX_STACK_SPEED and position is not None:
                self._accumulate(flat, step, detection, position, exposure_us)

    def _shift(self, position, detection) -> Tuple[float, float]:
        """ Movement of the sky on the sensor since the first frame, in binned pixels """
        dx, dy = (position[0] - self.anchor[0]) / BIN, (position[1] - self.anchor[1]) / BIN
        first = self.anchor_object
        if first is not None and detection is not None and not detection.large:
            mx, my = (detection.x - first.x) / BIN, (detection.y - first.y) / BIN
            if np.hypot(mx - dx, my - dy) < 5:   # the same object: its measured movement is more exact
                return mx, my
        return dx, dy

    def _accumulate(self, flat, step, detection, position, exposure_us):
        h, w = flat.shape
        if self.count:
            dx, dy = self._shift(position, detection)
            if max(0.0, 1 - abs(dx) / w) * max(0.0, 1 - abs(dy) / h) < MIN_OVERLAP:
                self.clear()
        if not self.count:
            self.anchor, dx, dy = position, 0.0, 0.0
            self.anchor_object = None if detection is None or detection.large else detection
            self.margin = (w // 2 + 2, h // 2 + 2)
            shape = (h + 2 * self.margin[1], w + 2 * self.margin[0])
            self.sum, self.weight = np.zeros(shape, np.float32), np.zeros(shape, np.float32)
        move = np.float32([[1, 0, self.margin[0] - dx], [0, 1, self.margin[1] - dy]])
        size = (self.sum.shape[1], self.sum.shape[0])
        self.sum += cv2.warpAffine(flat, move, size)
        self.weight += cv2.warpAffine(np.ones_like(flat), move, size)
        self.count += 1
        self.total_exposure_us += exposure_us
        self.step = step

    def _view(self, position):
        """ (average, weight) as seen by the sensor when the fixed point is at `position` """
        dx, dy = (position[0] - self.anchor[0]) / BIN, (position[1] - self.anchor[1]) / BIN
        w, h = self.sum.shape[1] - 2 * self.margin[0], self.sum.shape[0] - 2 * self.margin[1]
        average = np.where(self.weight > 0.5, self.sum / np.maximum(self.weight, 0.5), 0)
        back = np.float32([[1, 0, dx - self.margin[0]], [0, 1, dy - self.margin[1]]])
        return cv2.warpAffine(average, back, (w, h)), cv2.warpAffine(self.weight, back, (w, h))

    def result(self, position, time: float, exposure_us: float, gain: float):
        """ (Preview, Detection or None) for the current pointing; None while the stack is empty """
        if not self.count or position is None:
            return None
        average, weight = self._view(position)
        valid = weight >= max(0.6, 0.5 * float(weight.max()))
        if valid.sum() < 100:
            return None
        lo, hi = np.percentile(average[valid], (2, 98))
        inner = average[valid & (average >= lo) & (average <= hi)]
        noise = float(inner.std()) * 1.15
        step = self.step / min(3.0, self.count ** 0.5)     # drift blurs the camera's brightness steps
        found = find_object(average - float(np.median(average[valid])), noise, step, valid)
        detection = None
        if found is not None:
            x, y, area, region = found
            detection = Detection((x + 0.5) * BIN, (y + 0.5) * BIN, float(average[region].max()), area,
                                  area > 0.05 * average.size, time)
        shown = np.where(valid, average, float(np.median(average[valid])))
        image = brighten(shown, noise, faint=True, valid=valid, min_range=max(2.0, step))
        return Preview(image, time, exposure_us, gain, self.count, self.total_exposure_us), detection


def enlarge(image: np.ndarray) -> np.ndarray:
    """ Stack view for saving: half the sensor's size """
    return cv2.resize(image, (SENSOR_WIDTH_PX // 2, SENSOR_HEIGHT_PX // 2), interpolation=cv2.INTER_CUBIC)
