""" Where the target is relative to the imaging camera's field, and what to tell the user about it """
import math
import time
from dataclasses import dataclass
from typing import Optional, Tuple

from capture.pointing import (Calibration, SENSOR_HEIGHT_PX, SENSOR_WIDTH_PX, finder_pixel, pixel_scale,
                              pixel_to_sensor, sensor_to_pixel)
from capture.profiles import FAINT_PROFILES, profile_for
from observation_context import ObservationContext, TelescopeOptics

MAX_SOLVE_AGE_S = 10.0
CENTRED_DEG = 1.0 / 60
SEEN_NEAR_DEG = 0.5          # a detected object this close to the predicted position is taken as the target
SEEN_NEAR_CALIBRATED_DEG = 0.1
SEEN_NEAR_FAINT_DEG = 2 / 60  # clusters and galaxies: any star in their field can look extended out of focus
NOTHING_SEEN_S = 5.0
BRIGHT_MAG = 4.0             # targets up to this one are visible for certain, also in haze or slightly defocused


@dataclass(frozen=True)
class Guidance:
    right: float               # push directions to the target in degrees
    up: float
    calibrated: bool
    measured: bool             # position measured in the live image instead of predicted
    age: float                 # seconds since the last solved finder image
    in_field: bool

    @property
    def distance(self) -> float:
        return math.hypot(self.right, self.up)

    @property
    def centred(self) -> bool:
        return self.distance <= CENTRED_DEG

    @property
    def out_of_date(self) -> bool:
        return self.age > MAX_SOLVE_AGE_S and not self.measured


def valid_calibration(ctx: ObservationContext) -> Optional[Calibration]:
    """ None if never calibrated, or if the finder was realigned since """
    c = ctx.imaging_state.calibration
    if c is None or c.finder_pixel != finder_pixel(ctx.solver_state.target_pixel):
        return None
    return c


def imaging_field_radius(optics: TelescopeOptics, margin: float = 1.0) -> float:
    """ Half of the diagonal field of view of the imaging sensor, in degrees. """
    return math.hypot(SENSOR_WIDTH_PX, SENSOR_HEIGHT_PX) / 2 * pixel_scale(optics.focal_length) * margin


def solve_age(ctx: ObservationContext, now: float) -> float:
    return max(0.0, now - ctx.solver_state.last_solved)


def predicted_offset(ctx: ObservationContext, t: float) -> Optional[Tuple[float, float]]:
    """ Target relative to the center of the imaging field at time t, finder frame """
    target = ctx.target_state
    if not target.has_target():
        return None
    offset = ctx.telescope_state.pointing.offset_to(target.ra, target.dec, t)
    if offset is None:
        return None
    c = valid_calibration(ctx) or Calibration()
    return offset[0] - c.offset_x, offset[1] - c.offset_y


def predicted_pixel(ctx: ObservationContext, t: float) -> Optional[Tuple[float, float]]:
    """ Sensor pixel (column, row) of the target at time t; None unless calibrated """
    c, offset = valid_calibration(ctx), predicted_offset(ctx, t)
    if c is None or offset is None:
        return None
    return sensor_to_pixel(*c.finder_to_sensor(*offset), ctx.telescope_optics.focal_length)


def on_sensor(pixel: Tuple[float, float]) -> bool:
    return 0 <= pixel[0] < SENSOR_WIDTH_PX and 0 <= pixel[1] < SENSOR_HEIGHT_PX


def is_target(ctx: ObservationContext, detection) -> bool:
    """ Can this detection be the target? A single star in a cluster's or galaxy's field is not. """
    if detection is None:
        return False
    offset = predicted_offset(ctx, detection.time)
    if offset is None:
        return False
    faint = ctx.imaging_state.profile in FAINT_PROFILES
    if faint and not (detection.extended or detection.large):
        return False
    c = valid_calibration(ctx)
    if c is None or detection.large:
        return math.hypot(*offset) <= SEEN_NEAR_DEG
    if faint and ctx.telescope_state.pointing.fix.speed > 0:
        return False      # the prediction lags behind, and trails make stars look extended
    seen = c.sensor_to_finder(*pixel_to_sensor(detection.x, detection.y, ctx.telescope_optics.focal_length))
    near = SEEN_NEAR_FAINT_DEG if faint else SEEN_NEAR_CALIBRATED_DEG
    return math.hypot(seen[0] - offset[0], seen[1] - offset[1]) <= near


def target_in_field(ctx: ObservationContext, now: Optional[float] = None, detection=None) -> bool:
    """ detection: what the current live image shows as the target, if anything """
    now = time.time() if now is None else now
    if not ctx.target_state.has_target() or ctx.telescope_state.pointing.fix is None:
        return False
    if solve_age(ctx, now) > MAX_SOLVE_AGE_S:
        return False
    if detection is not None:
        return True
    pixel = predicted_pixel(ctx, now)
    if pixel is not None:
        return on_sensor(pixel)
    return math.hypot(*predicted_offset(ctx, now)) <= imaging_field_radius(ctx.telescope_optics)


def current_detection(ctx: ObservationContext, now: float):
    """ The target as last seen in the live image, unless that was too long ago """
    state = ctx.imaging_state
    d = state.detection
    if not state.connected or d is None or now - d.time > max(2.0, 4 * state.exposure_us / 1e6):
        return None
    return d


def guidance(ctx: ObservationContext, now: Optional[float] = None) -> Optional[Guidance]:
    """ None without a target or before the first solve """
    now = time.time() if now is None else now
    offset = predicted_offset(ctx, now)
    if offset is None:
        return None
    c = valid_calibration(ctx)
    d = current_detection(ctx, now)
    measured = c is not None and d is not None and not d.large
    if measured:
        seen = c.sensor_to_finder(*pixel_to_sensor(d.x, d.y, ctx.telescope_optics.focal_length))
        then = predicted_offset(ctx, d.time)
        offset = (seen[0] + offset[0] - then[0], seen[1] + offset[1] - then[1])   # moved on since the frame
    return Guidance(offset[0], offset[1], c is not None, measured, solve_age(ctx, now), target_in_field(ctx, now, d))


def compact_target(ctx: ObservationContext) -> bool:
    """ Should the target show in a single frame? Clusters and galaxies don't. """
    return (ctx.imaging_state.profile not in FAINT_PROFILES
            and profile_for(ctx.target_state.kind).name not in FAINT_PROFILES)


def bright_target(ctx: ObservationContext) -> bool:
    """ Is the target visible in a single frame for certain? """
    target = ctx.target_state
    return compact_target(ctx) and (target.kind == "moon" or target.mag is not None and target.mag <= BRIGHT_MAG)


def advice(ctx: ObservationContext, g: Optional[Guidance], now: Optional[float] = None, finder=None) -> str:
    """
    The most useful thing to tell the user now; "" if all is well.
    finder: feedback.image_feedback.FeedbackResult of the finder camera: why there may be no directions
    """
    now = time.time() if now is None else now
    s = ctx.imaging_state
    if not s.connected:
        return "Imaging camera not connected"
    if not ctx.target_state.has_target():
        return "No target selected"
    if (g is None or g.out_of_date) and finder is not None and not finder.ok:
        reason = finder.message.split(" - ")[0]
        return f"Finder: {reason[0].lower()}{reason[1:]}"
    if g is None:
        return "Waiting for first solve..."
    if g.out_of_date:
        return "Directions out of date: hold still"
    seen = now - s.last_seen < 2.0
    inside = g.in_field
    faint = s.profile in FAINT_PROFILES
    if not seen and not inside:
        return "Target outside field: follow arrows"
    if not seen and compact_target(ctx) and now - max(s.live_since, s.last_seen) >= NOTHING_SEEN_S:
        if not bright_target(ctx):
            return "Not seen: may be too faint"
        if not s.black:       # black: the warning strip says it
            return "Not seen: check calibration, focus" if g.calibrated else "Not seen: center it, check focus"
    if not g.calibrated:
        stacking = faint if s.stack_override is None else s.stack_override
        return "Stacking needs calibration" if stacking else "Approximate: calibrate on a star"
    return ""
