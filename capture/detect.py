"""
Finds the object in an imaging camera frame.

Works on a small version of the frame (1/8 size, about 4" per pixel at 1200 mm) with single hot pixels and
the camera's smooth corner glow removed. An object must stand out from both the noise and the camera's
brightness steps: this camera's dark areas often have no noise at all, only steps of several levels.
"""
from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np

BIN = 8
GLOW_ORDER = 4             # polynomial order of the background
NOISE_FACTOR = 5.0
WIDE_NOISE_FACTOR = 6.0    # for wide_star
STEP_FACTOR = 2.0
MAX_STEP = 12
MIN_LEVELS = 3.0           # least contrast in a frame without noise
SATURATED = 250
LARGE_FRACTION = 0.05      # bigger objects have no meaningful center (the Moon)
EXTENDED_AREA = 20         # binned pixels: larger than a star


@dataclass(frozen=True)
class Detection:
    x: float               # position in full-size pixels
    y: float
    peak: float            # brightness of the object in the original frame, 0-255
    area: int              # binned pixels
    large: bool = False    # fills much of the frame: visible, but no useful position
    time: float = 0.0      # middle of the exposure

    @property
    def extended(self) -> bool:
        return self.area >= EXTENDED_AREA


@dataclass
class Reduced:
    """ A frame prepared for detection and display """
    image: np.ndarray      # float32, binned, hot pixels removed
    flat: np.ndarray       # the same without background
    noise: float           # of `flat`
    step: float            # smallest change the camera's brightness steps let us trust
    median: float
    saturated: float       # fraction of the frame
    bright: bool           # a large bright object or scene: background was left in
    gray: np.ndarray       # full size, hot pixels removed


def brightness_step(gray: np.ndarray) -> float:
    """ Typical distance between the background's levels (more than 1 when the camera multiplies few levels) """
    counts = np.bincount(gray[::4, ::4].ravel(), minlength=256)
    used = np.nonzero(counts > counts.sum() * 1e-4)[0]
    gaps = np.diff(used[np.abs(used - int(counts.argmax())) <= 40])
    gaps = gaps[gaps <= MAX_STEP]      # wider gaps separate an object from the background
    return float(np.median(gaps)) if len(gaps) else 1.0


_design_cache = {}


def _design(shape):
    """ Polynomial terms for each pixel, and for a coarse grid used for fitting """
    if shape not in _design_cache:
        y, x = np.mgrid[-1:1:shape[0] * 1j, -1:1:shape[1] * 1j]
        terms = [x ** i * y ** j for i in range(GLOW_ORDER + 1) for j in range(GLOW_ORDER + 1 - i)]
        _design_cache[shape] = np.stack(terms, axis=-1).astype(np.float32)
    return _design_cache[shape]


def background(image: np.ndarray) -> np.ndarray:
    """ Smooth background; objects are left out of the fit """
    design = _design(image.shape)
    a, b = design[::5, ::5].reshape(-1, design.shape[-1]), image[::5, ::5].ravel()
    keep = np.ones(len(b), bool)
    for _ in range(4):
        coef, *_ = np.linalg.lstsq(a[keep], b[keep], rcond=None)
        residual = b - a @ coef
        sigma = max(1.4826 * float(np.median(np.abs(residual[keep]))), 1e-3)
        new = residual < 3 * sigma     # objects are brighter, never darker
        if new.sum() < len(b) // 2 or np.array_equal(new, keep):
            break
        keep = new
    return design @ coef


def _spread(values: np.ndarray) -> float:
    """ Standard deviation without outliers. Not the median deviation, which is 0 for coarse steps. """
    lo, hi = np.percentile(values, (2, 98))
    inner = values[(values >= lo) & (values <= hi)]
    return float(inner.std()) * 1.15


def frame_is_lit(frame: np.ndarray) -> bool:
    """ With the Moon as target: is a good part of the frame bright? (its edge may leave half of it black) """
    return float(np.percentile(frame[::16, ::16], 90)) > 50


def reduce_frame(frame: np.ndarray, large_object: bool = False) -> Reduced:
    gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY) if frame.ndim == 3 else frame
    if gray.dtype != np.uint8:
        gray = (gray.astype(np.float32) * (255.0 / np.iinfo(gray.dtype).max)).astype(np.uint8)
    step = brightness_step(gray)
    gray = cv2.medianBlur(gray, 3)
    size = (max(1, gray.shape[1] // BIN), max(1, gray.shape[0] // BIN))
    image = cv2.resize(gray, size, interpolation=cv2.INTER_AREA).astype(np.float32)
    median = float(np.median(image))
    saturated = float((image >= SATURATED).mean())
    bright = large_object or saturated > 0.2 or (median > 20 and float(image.std()) > 12)
    flat = image - (np.float32(np.percentile(image, 1)) if bright else background(image))

    # Noise larger than half a step makes the averages finer than the steps; without it, steps are the limit
    small = gray[: size[1] * BIN: 2, : size[0] * BIN: 2].astype(np.float32)
    pixel_noise = float(np.median(np.abs(small[:, 1:] - small[:, :-1]))) / 0.954
    trusted_step = max(STEP_FACTOR * step, MIN_LEVELS) * max(0.0, 1.0 - pixel_noise / (0.5 * step))
    return Reduced(image, flat, _spread(flat), trusted_step, median, saturated, bright, gray)


def find_object(flat: np.ndarray, noise: float, step: float, mask: Optional[np.ndarray] = None):
    """ Brightest connected area above the noise: (x, y, area, region) in binned pixels, or None """
    values = flat if mask is None else np.where(mask, flat, 0)
    level = max(NOISE_FACTOR * noise, step, 0.5)
    above = (values > level).astype(np.uint8)
    above[[0, -1]] = 0         # the background fit is least certain at the edges
    above[:, [0, -1]] = 0
    n, labels, stats, _ = cv2.connectedComponentsWithStats(above, connectivity=8)
    if n < 2:
        return None
    flux = np.bincount(labels.ravel(), weights=values.ravel(), minlength=n)
    flux[0] = 0
    flux[(stats[:, cv2.CC_STAT_AREA] < 2) & (flux < 2 * level)] = 0   # single weak spots are noise
    best = int(flux.argmax())
    if flux[best] <= 0:
        return None
    region = labels == best
    ys, xs = np.nonzero(region)
    w = values[ys, xs]
    return float((xs * w).sum() / w.sum()), float((ys * w).sum() / w.sum()), len(xs), region


def detect(reduced: Reduced, time: float = 0.0, ignore: Optional[np.ndarray] = None) -> Optional[Detection]:
    """ ignore: binned mask, True where detections are not allowed (fixed bright spots) """
    if reduced.bright:
        return Detection(reduced.gray.shape[1] / 2, reduced.gray.shape[0] / 2,
                         float(np.percentile(reduced.image, 99)), reduced.image.size, True, time)
    found = find_object(reduced.flat, reduced.noise, reduced.step, None if ignore is None else ~ignore)
    if found is None:
        return None
    x, y, area, region = found
    ys, xs = np.nonzero(region)
    part = reduced.gray[ys.min() * BIN: (ys.max() + 1) * BIN, xs.min() * BIN: (xs.max() + 1) * BIN]
    return Detection((x + 0.5) * BIN, (y + 0.5) * BIN, float(part.max()), area,
                     area > LARGE_FRACTION * reduced.flat.size, time)


def star_width(gray: np.ndarray, star: Detection) -> Optional[float]:
    """
    Width of a star in full-size pixels at half its height: the narrower way across, so a trail doesn't count.
    None if it can't be measured: too faint, or cut off by the frame's edge.
    """
    r = int(40 + 1.5 * BIN * np.sqrt(star.area))
    height, width = gray.shape
    x0, x1 = max(0, int(star.x) - r), min(width, int(star.x) + r)
    y0, y1 = max(0, int(star.y) - r), min(height, int(star.y) + r)
    part = cv2.GaussianBlur(gray[y0:y1, x0:x1].astype(np.float32), (0, 0), 1.5)
    border = np.concatenate([part[0], part[-1], part[:, 0], part[:, -1]])
    sky = float(np.median(border))
    noise = 1.4826 * float(np.median(np.abs(border - sky)))
    peak = float(part.max()) - sky
    if peak < max(8 * noise, 4.0):
        return None
    n, labels, stats, _ = cv2.connectedComponentsWithStats((part - sky > peak / 2).astype(np.uint8))
    best = 1 + int(stats[1:, cv2.CC_STAT_AREA].argmax())
    x, y, w, h = stats[best, :4]
    if x + x0 == 0 or y + y0 == 0 or x + w + x0 == width or y + h + y0 == height:
        return None
    outline, _ = cv2.findContours((labels == best).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    return float(min(cv2.minAreaRect(outline[0])[1])) + 1


def wide_star(reduced: Reduced, time: float = 0.0, ignore: Optional[np.ndarray] = None):
    """
    (Detection, width in full-size pixels) of a star so defocused that it is weaker than the noise, or None.
    Looks at a smoothed picture, where a sharp star is also about 40 pixels wide.
    """
    if reduced.bright:
        return None
    flat = reduced.flat if ignore is None else np.where(ignore, 0, reduced.flat).astype(np.float32)
    smooth = cv2.GaussianBlur(flat, (0, 0), 2.0)
    smooth = smooth - np.median(smooth)
    found = find_object(smooth, WIDE_NOISE_FACTOR / NOISE_FACTOR * _spread(smooth), reduced.step)
    if found is None:
        return None
    x, y, area, region = found
    peak_at = np.unravel_index(int(np.where(region, smooth, -np.inf).argmax()), smooth.shape)
    n, labels, stats, _ = cv2.connectedComponentsWithStats((smooth > smooth[peak_at] / 2).astype(np.uint8))
    part = labels[peak_at]
    left, top, w, h = stats[part, :4]
    if left <= 1 or top <= 1 or left + w >= smooth.shape[1] - 1 or top + h >= smooth.shape[0] - 1:
        return None       # cut off, or leftovers of the background fit
    outline, _ = cv2.findContours((labels == part).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    width = (float(min(cv2.minAreaRect(outline[0])[1])) + 1) * BIN
    return Detection((x + 0.5) * BIN, (y + 0.5) * BIN, float(reduced.image[peak_at]), area, False, time), width


class FixedSpots:
    """ Remembers bright spots that stay on the same pixels while the sky moves on: sensor faults, not sky """

    MIN_SKY_MOTION_PX = 40.0
    MAX_SPOT_MOTION_PX = 6.0
    RADIUS = 3   # binned pixels

    def __init__(self):
        self.mask: Optional[np.ndarray] = None
        self.first: Optional[Detection] = None

    def check(self, detection: Optional[Detection], shape, sky_px_per_s: float) -> bool:
        """ True if this detection is a fixed spot (masked from now on). sky_px_per_s: 0 if unknown or tracking """
        if detection is None or detection.large or sky_px_per_s <= 0:
            self.first = None
            return False
        first = self.first
        if first is None or np.hypot(detection.x - first.x, detection.y - first.y) > self.MAX_SPOT_MOTION_PX:
            self.first = detection
            return False
        if (detection.time - first.time) * sky_px_per_s < self.MIN_SKY_MOTION_PX:
            return False
        if self.mask is None or self.mask.shape != shape:
            self.mask = np.zeros(shape, bool)
        cx, cy, r = int(detection.x // BIN), int(detection.y // BIN), self.RADIUS
        self.mask[max(0, cy - r): cy + r + 1, max(0, cx - r): cx + r + 1] = True
        self.first = None
        return True
