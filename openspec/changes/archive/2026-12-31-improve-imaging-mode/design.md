# Design

## Context

See proposal.md for what the trial showed. Constraints that shape the approach:

- **Field**: 1920×1080 pixels of 2.9 µm at 1200 mm is 0.50" per pixel, 16.0' × 9.0'.
- **No tracking**: the code assumes an unmoved, hand-pushed telescope. The sky crosses the field at up to 15"/s, so an object takes 18–32 s from centre to edge and smears about 15 pixels in a 0.5 s exposure at the equator.
- **Finder**: 512×512 at 16.8° is 118" per pixel. Star positions in solved test images scatter by 26–50", so one solve is good to roughly 10–20" after averaging over its stars. That is enough for this field; the alignment step is not.
- **Camera**: 8-bit YUYV over UVC, at most about 0.5 s. In the samples, brightness takes only the values 17, 23, 29 and 35, and 1.6 of 2.07 million pixels sit on the lowest one.
- **Threads**: only the imaging controller thread may use the camera. Screens read shared state.
- **Clock**: the Pi has no battery-backed clock and no internet on its hotspot, so altitude/azimuth can be wrong in the field. Position and roll from a solve do not need the clock.

## Goals / Non-Goals

**Goals:** target reliably inside the field after one calibration; one pointing model used by guidance, in-field test and stacking; everything testable in `sim`.

**Non-Goals:** plate-solving the imaging camera's own frames (too few stars in the field and too little signal); replacing the eyepiece alignment used by Navigation; correcting field rotation within a stack.

## Decisions

**1. One pointing model (`capture/pointing.py`).** It takes the last successful solve (position, roll, exposure time) and gives the pointing at any time.
- Unmoved telescope: right ascension advances 15.041" per second at every declination; declination is constant. This replaces `sky_drift`, which multiplies by the cosine of degrees read as radians.
- Successive solves that agree with an unmoved telescope within 1' are averaged, which cuts solve noise. A larger difference means movement and starts a new average.
- `TelescopeState.position` keeps its meaning for other screens and gets the corrected drift.
- Alternative: use each solve directly. Rejected because 10–20" jitter is up to 40 imaging pixels and would blur stacks.

**2. Timestamps and newest frame.** Finder frames carry their mid-exposure time. The solver drains its queue and solves the newest frame. `last_solved` is set only on success, with the exposure time. Today it is set before every attempt.

**3. Directions in the finder's frame.** Offsets are projected with the same tangent-plane projection and roll as `project_to_view`, which matched two solved test images to 1.4 pixels or better. "Up" is up in the finder image, as in Navigation, and needs no clock. `distance_north_east`, used by the web arrow, applies roll with the opposite sign and is off by hundreds of pixels on the same images; it is replaced by the shared function.
- Alternative: altitude/azimuth directions. Rejected because of the clock.
- This assumes the finder camera is mounted upright on the tube, as Navigation already does.

**4. Calibration (`capture/calibration.py`).** A rotation and an offset, both in the finder's frame, plus an optional mirror setting (off by default; a plain Newtonian does not mirror).
- Rotation: the user leaves the telescope still. The detected object is followed for up to 15 s or 200 pixels. The sky's drift direction in the finder frame is known from position and roll, so the object's path gives the rotation.
- Check: the path must be straight, and its speed must match the expected 15.04" × cos(declination) per second within 10% at the configured focal length. Otherwise calibration fails and keeps the old values.
- Targets above 75° declination drift too slowly and are refused with a message.
- Offset: target's known position, compared with the solved pointing and its pixel position, averaged over the run.
- Stored in settings group `imaging_guide` with date and the finder alignment pixel. A different alignment pixel makes it invalid.
- Finding the first object: the Moon is twice the field's width, so it is the easiest first step; then a bright star or planet for the actual calibration. The Moon is refused for calibration because its centre does not fit in the field.
- Alternative: let the user move a marker by hand, like Alignment. Rejected as slow and imprecise at this scale.

**5. In-field test.** Calibrated: the target's predicted pixel is on the sensor. Uncalibrated: the existing circle. A detection in the current frame always counts.

**6. Object detection (`capture/detect.py`).** 3×3 median to remove hot pixels, 8× binning to 240×135, subtraction of a smooth background fitted with outlier rejection, then the brightest connected area above both 5× noise and two output steps. The step limit matters because this camera's noise is often exactly zero; it is relaxed when the noise is larger than half a step. The background is a fourth-order polynomial, as second order does not follow the corner glow. An object that stays on the same pixel while the sky drifts is rejected.

**7. Profiles (`capture/profiles.py`).** Starting points, tuned on the device in the last task group:

| Profile | Start | Exposure limit | Brightness measured on | Stack |
|---|---|---|---|---|
| Moon | 2 ms, lowest gain | 50 ms | whole frame (existing method) | no |
| Planet | 10 ms, middle gain | 30 ms | detected object, bright but unsaturated | no |
| Star | 50 ms, middle gain | 100 ms | detected object | no |
| Cluster | maximum, 80% gain | maximum | whole frame | yes |
| Galaxy | maximum, 100% gain | maximum | whole frame | yes |

- The planet and star limits keep drift smear to about 1 and 3 pixels.
- Search exposure for planet and star is 100 ms at 80% gain until something is detected.
- `next_settings` keeps its policy but takes the brightness measurement and limits from the profile.

**8. Kind of target.** `TargetState` gains `kind`. `Catalog` derives it: Moon and planets by name, Messier objects from a built-in table of all 110 types (the star catalogue has no type column), everything else a star. The kind is set inside `set_target` callers, including the web server, which looks up the name.

**9. Live preview and stack (`capture/preview.py`).** The controller captures whenever the Imaging screen is open, auto mode is saving, or a capture is requested; the screen sets a flag when opened and closed.
- Binned frames are shifted by the pointing model's prediction into a sky-fixed frame and averaged with a weight per pixel. When a detection exists in both, the measured shift is used instead.
- One binned pixel is 4", so remaining pointing error of 10" is about 2–3 preview pixels: fine for galaxies, soft for stars.
- A frame waits until the next solve shows that the telescope was still when it was taken. Movement above 60"/s pauses stacking.
- Display brightening is an asinh curve between background and the 99.7th percentile, with a minimum range so that an empty frame looks empty instead of showing amplified noise.
- Preview, detection and stack work on the controller thread; the result is published as a finished image, so drawing stays cheap. Saving moves to a small bounded writer thread, because full-size PNG writing would stall the preview.

**10. Camera image controls.** `tools/sv105_probe.py` gains a capped-telescope sweep of brightness, gamma, contrast and sharpness, scoring distinct levels and the share of pixels on the lowest level, and writes the best set to `data/sv105_limits.json`. The driver applies what the camera supports. This runs first, because stacking cannot recover signal the camera has already rounded to its floor.

**11. Screen (240×240).**

| Rows | Content |
|---|---|
| 0–17 | Target, profile, age of pointing |
| 18–181 | Guidance graphic with the live image inside the field outline; exposure, gain, stack and saved counts in the corners |
| 182–201 | Directions, e.g. `▲ 12.3'  ▶ 4.1'`, or `Centred` |
| 202–219 | Selected setting, e.g. `‹ Exposure: Auto 500ms ›` |
| 220–239 | Message (shared with the warning strip) |

- The field outline is drawn at its calibrated rotation, and the image is rotated with it, so image and push directions always agree.
- Scale steps show 10°, 3°, 1°, 30' and the field itself, with 20% overlap between steps to stop flicker.
- Buttons: A capture, B back, joystick up/down selects the setting, left/right changes it, press switches auto mode. For calibration, right starts it.
- The two existing on-screen buttons go away; auto mode and capture stay available as the specs require.

**12. Clock use.** `Environment.time` returns the current time instead of the time of import, which also corrects the Directions screen. The target's solar-system position is refreshed every 30 s.

## Risks / Trade-offs

- [The camera may clip faint signal whatever the controls] → measured first (decision 10). Bright cores, clusters and planets still work, and the tool says so plainly. If it does clip, revisit stacking before building it.
- [The black frames may have been caused by lost light, not pointing] → the first field test is the Moon, which separates the two in a minute, and the screen names the likely cause.
- [Calibration changes when the camera or finder is moved or the tube flexes] → takes under a minute to repeat; fine guidance from the image corrects the rest once the object is visible.
- [Wrong focal length, e.g. a Barlow] → the drift-speed check fails calibration and reports the measured focal length.
- [Pi load from solving, preview and drawing together] → all heavy work is on binned frames; a task measures frame and redraw rates on the device.
- [Pi clock wrong without internet] → affects only the Moon (about 0.5° per hour of error) and the altitude/azimuth screen. Noted in the documentation; setting the clock is a separate change.
- [Existing tests use the old button layout and drift] → updated in the same tasks.

## Migration Plan

Settings gain a group with defaults, so existing files load unchanged and start uncalibrated. Existing images are untouched. To roll back, revert the code; extra settings and `.json` files are ignored.
