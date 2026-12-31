"""
Automatic exposure/gain for the imaging camera.

Designed for a wide range of targets, from the Moon (very bright, fills the field at long focal
lengths) to faint star clusters in light-polluted skies (background-limited, needs the longest
exposure and highest gain available).

Policy:
- Measure median brightness (background / surface level) and saturated pixel fraction.
- Too dark  -> lengthen exposure first; raise gain only once exposure is at its maximum.
- Too bright -> lower gain first; shorten exposure only once gain is at its minimum.
- In band   -> unchanged (the band gives hysteresis so settings don't oscillate).
- Steps are multiplicative and larger when far from target, so going Moon -> cluster
  (~4 decades of exposure) converges in a handful of frames.
"""
from typing import Optional, Tuple

import numpy as np

from capture.imaging_camera import ImagingLimits
from capture.profiles import Profile, limits_for, search_settings

TARGET_LOW = 40          # median brightness band (0-255)
TARGET_HIGH = 110
TARGET_MID = 70
SATURATION_LEVEL = 250
MAX_SATURATED_FRACTION = 0.005   # >0.5% clipped pixels counts as overexposed (stars alone stay below)
HEAVY_SATURATION = 0.2           # median unreliable; take the biggest step down

MAX_STEP_UP = 4.0
MIN_STEP_UP = 1.25
MAX_STEP_DOWN = 0.25
MIN_STEP_DOWN = 0.8

# Brightness band of a detected object (planet, star): bright, but not clipped
OBJECT_LOW = 100
OBJECT_HIGH = 215
OBJECT_MID = 160
LOST_FRAMES = 3          # frames without a detection before searching again

GAIN_STEP_SMALL = 0.10   # fraction of the gain range
GAIN_STEP_LARGE = 0.25


def frame_stats(frame: np.ndarray) -> Tuple[float, float]:
    """ (median brightness, saturated fraction) on a downsampled grayscale view. """
    view = frame[::4, ::4]
    if view.ndim == 3:
        view = view.mean(axis=2)
    if view.dtype != np.uint8:  # normalise >8-bit frames to 0-255
        view = view.astype(np.float32) * (255.0 / max(1.0, float(np.iinfo(frame.dtype).max)))
    return float(np.median(view)), float((view >= SATURATION_LEVEL).mean())


def classify(median: float, saturated: float) -> int:
    """ -1 too dark, 0 ok, +1 too bright """
    if saturated > MAX_SATURATED_FRACTION or median > TARGET_HIGH:
        return 1
    if median < TARGET_LOW:
        return -1
    return 0


def _gain_step(limits: ImagingLimits, large: bool) -> float:
    return (limits.max_gain - limits.min_gain) * (GAIN_STEP_LARGE if large else GAIN_STEP_SMALL)


def next_settings(frame: np.ndarray, exposure_us: float, gain: float, limits: ImagingLimits) -> Tuple[float, float]:
    """ Whole-frame metering """
    median, saturated = frame_stats(frame)
    return _adjust(classify(median, saturated), TARGET_MID / max(median, 1.0), saturated > HEAVY_SATURATION,
                   exposure_us, gain, limits)


def next_object_settings(peak: float, exposure_us: float, gain: float, limits: ImagingLimits) -> Tuple[float, float]:
    """ Metering on a detected object; `peak` is its brightness (0-255) """
    state = 1 if peak > OBJECT_HIGH else (-1 if peak < OBJECT_LOW else 0)
    if exposure_us > limits.max_exposure_us:   # still at the search exposure
        if state <= 0:
            return exposure_us, gain           # not bright enough for a shorter one
        return limits.max_exposure_us, limits.clamp_gain(gain)
    return _adjust(state, OBJECT_MID / max(peak, 1.0), peak >= SATURATION_LEVEL, exposure_us, gain, limits)


def _adjust(state: int, wanted: float, heavy: bool, exposure_us: float, gain: float,
            limits: ImagingLimits) -> Tuple[float, float]:
    """ One step. state: -1 too dark, 0 ok, 1 too bright; wanted: brightness factor to reach the target """
    exposure_us = limits.clamp_exposure(exposure_us)
    gain = limits.clamp_gain(gain)

    if state == 0:
        return exposure_us, gain

    if state > 0:
        ratio = MAX_STEP_DOWN if heavy else min(MIN_STEP_DOWN, max(MAX_STEP_DOWN, wanted))
        if gain > limits.min_gain:
            gain = limits.clamp_gain(gain - _gain_step(limits, large=ratio <= 0.5))
        else:
            exposure_us = limits.clamp_exposure(exposure_us * ratio)
        return exposure_us, gain

    ratio = max(MIN_STEP_UP, min(MAX_STEP_UP, wanted))
    if exposure_us < limits.max_exposure_us:
        exposure_us = limits.clamp_exposure(exposure_us * ratio)
    else:
        gain = limits.clamp_gain(gain + _gain_step(limits, large=ratio >= 2.0))
    return exposure_us, gain


class ProfileExposure:
    """ Exposure and gain for the active capture profile, frame by frame """

    def __init__(self):
        self.lost = LOST_FRAMES

    def reset(self):
        self.lost = LOST_FRAMES

    def next(self, profile: Profile, frame: np.ndarray, detection, exposure_us: float, gain: float,
             camera: ImagingLimits, fixed_exposure: Optional[float] = None,
             fixed_gain: Optional[float] = None) -> Tuple[float, float]:
        """ detection: capture.detect.Detection or None """
        limits = limits_for(profile, camera, fixed_exposure, fixed_gain)
        on_object = profile.meter_object and detection is not None and not detection.large
        self.lost = 0 if on_object else self.lost + 1
        if on_object:
            return next_object_settings(detection.peak, exposure_us, gain, limits)
        if profile.meter_object:
            median, saturated = frame_stats(frame)
            state = classify(median, saturated)
            if state < 0:      # nothing there: look with a long exposure
                if not profile.search or self.lost < LOST_FRAMES:
                    return exposure_us, gain
                exposure_us, gain = search_settings(camera)
                return (exposure_us if fixed_exposure is None else limits.max_exposure_us,
                        gain if fixed_gain is None else limits.max_gain)
            if state == 0:
                return exposure_us, gain
        return next_settings(frame, exposure_us, gain, limits)
