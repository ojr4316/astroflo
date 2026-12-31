""" Capture profiles: imaging settings for each kind of target. Tune PROFILES from the .json files next to saved images. """
from dataclasses import dataclass
from typing import Optional

from capture.imaging_camera import ImagingLimits


@dataclass(frozen=True)
class Profile:
    name: str
    label: str
    start_exposure_us: Optional[float]   # None: the camera's maximum
    start_gain: float                    # fraction of the camera's gain range
    max_exposure_us: Optional[float]     # None: the camera's maximum
    meter_object: bool                   # expose for the detected object instead of the whole frame
    stack: bool
    search: bool = False                 # use the search exposure while nothing is detected


SEARCH_EXPOSURE_US = 100_000.0
SEARCH_GAIN = 0.8

# The planet and star limits keep the sky's movement during one exposure to about 1 and 3 pixels
PROFILES = {p.name: p for p in (
    Profile("moon", "Moon", 2_000, 0.0, 50_000, False, False),
    Profile("planet", "Planet", 10_000, 0.5, 30_000, True, False, search=True),
    Profile("star", "Star", 50_000, 0.5, 100_000, True, False, search=True),
    Profile("cluster", "Cluster", None, 0.8, None, False, True),
    Profile("galaxy", "Galaxy", None, 1.0, None, False, True),
)}
FAINT_PROFILES = tuple(p.name for p in PROFILES.values() if p.stack)


def profile_for(kind: Optional[str]) -> Profile:
    return PROFILES.get("galaxy" if kind == "nebula" else kind, PROFILES["star"])


def gain_at(limits: ImagingLimits, fraction: float) -> float:
    return limits.min_gain + (limits.max_gain - limits.min_gain) * fraction


def start_settings(profile: Profile, limits: ImagingLimits):
    exposure = limits.max_exposure_us if profile.start_exposure_us is None else profile.start_exposure_us
    return limits.clamp_exposure(exposure), limits.clamp_gain(gain_at(limits, profile.start_gain))


def search_settings(limits: ImagingLimits):
    return limits.clamp_exposure(SEARCH_EXPOSURE_US), limits.clamp_gain(gain_at(limits, SEARCH_GAIN))


def limits_for(profile: Profile, camera: ImagingLimits, exposure: Optional[float] = None,
               gain: Optional[float] = None) -> ImagingLimits:
    """ Range for automatic control: the profile's, or a single value where the user fixed one """
    limits = ImagingLimits(camera.min_exposure_us, camera.max_exposure_us, camera.min_gain, camera.max_gain)
    if profile.max_exposure_us is not None:
        limits.max_exposure_us = camera.clamp_exposure(profile.max_exposure_us)
    if exposure is not None:
        limits.min_exposure_us = limits.max_exposure_us = camera.clamp_exposure(exposure)
    if gain is not None:
        limits.min_gain = limits.max_gain = camera.clamp_gain(gain)
    return limits


# ---------- steps offered on the device ----------
def exposure_steps(limits: ImagingLimits) -> list:
    steps = [m * 10 ** e for e in range(1, 7) for m in (1, 2, 5)]
    inside = [float(s) for s in steps if limits.min_exposure_us < s < limits.max_exposure_us]
    return [limits.min_exposure_us, *inside, limits.max_exposure_us]


def gain_steps(limits: ImagingLimits) -> list:
    return [round(gain_at(limits, i / 10), 1) for i in range(11)]


def next_step(steps: list, chosen: Optional[float], current: float, direction: int) -> Optional[float]:
    """ Next choice in this direction. None is automatic: it lies beyond both ends of the range. """
    tolerance = 1e-6 * max(1.0, abs(steps[-1]))
    value = current if chosen is None else chosen
    if direction > 0:
        larger = [s for s in steps if s > value + tolerance]
        return larger[0] if larger else (steps[-1] if chosen is None else None)
    smaller = [s for s in steps if s < value - tolerance]
    return smaller[-1] if smaller else (steps[0] if chosen is None else None)
