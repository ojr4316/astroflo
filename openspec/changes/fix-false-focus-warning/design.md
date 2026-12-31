# Design

## Context

`Solver.process` hands each frame to the analyzer before solving it, so feedback never knows the solve's outcome. `ImagingFeedback.classify` divides the frame by its maximum; `Sharpness` is the mean Sobel gradient of that, compared with 0.005 in `BlurRule`. The value therefore follows background noise and the brightest star instead of focus. `CapOnRule` (mean below 1 % of the maximum) and `ObjectBlockingField` suffer from the same division.

`test_data/out_of_focus.jpg` shows sharp stars and the Moon despite its name, so it is a test for *no* warning. There is no real defocused frame in the repository.

## Goals / Non-Goals

**Goals:** no contradiction between a working solve and the warnings; a focus check that reacts to focus.

**Non-Goals:**
- Correcting the shared normalisation for the other rules. `image_overexposed.jpg` (uniform 201) depends on it.
- The Focus screen's FWHM. It reads 0 for all sharp test images because it averages over rows, and stops changing after 100 frames because the oldest values are kept. That deserves its own change; the new star width could replace it.

## Decisions

**1. Classify after the solve, measure before it.** `process` still queues the frame before solving, for FWHM and background. After solving it queues the frame again with the outcome, and only that step sets the feedback. Alternatives: moving everything after the solve delays the Focus screen by the solve time, which is longest when out of focus; hiding warnings for some seconds after any solve would delay a real "cap on" and still let a warning flash before the first solve.

**2. Outcome has three values:** solved, failed, unknown. The fake solver always succeeds, so it reports unknown and the frame is judged by its image alone. Warnings stay testable in the `sim` profile.

**3. Rules state whether a solve disproves them** (`disproved_by_solve`: blur, cap, field blocked). `classify(image, solved=None)` skips those for a solved frame. This keeps the knowledge in the rules and the priority order unchanged.

**4. `StarWidth` replaces `Sharpness`:**
- Reduce the frame to 512 px (the Pi's frame size), so that the value means the same for every source.
- Subtract a smoothed median background, smooth slightly, and threshold at 5× the robust noise and at least 1.5 levels.
- Ignore spots under 4 px and at the border. Take the five brightest, measure each one's width at half its own peak, and use the median.
- Fewer than three spots give 0, meaning unknown.
- `BlurRule` matches above 7 px.

It uses the original levels, not the normalised image. Prototype results (width in px):

| Frames | Width |
|---|---|
| All sharp images, also with darker sky and added noise | 2.8 – 5.4 |
| Blurred with sigma 2 (three of four sources; the two checked with a solver still solve) | 5.3 – 5.5 |
| `vega_focus.jpg` blurred with sigma 2 / 2.5 (still solve) | 6.9 / 7.7 |
| Blurred with sigma 3 to 4 (the two checked with a solver no longer solve) | 6.8 – 9.8 |

The median of five ignores the Moon or one planet. It took 7 ms per frame on the development machine. Alternatives: FWHM of the brightest star alone fails with the Moon or a planet; the variance of the Laplacian has the same dependence on brightness and noise as today's value; a "no solve for N seconds" rule cannot tell focus from clouds.

## Risks / Trade-offs

- [Very strong defocus spreads faint stars into the noise, and no warning is shown] → Accepted, as the user's problem is false warnings. The missing solve is still visible on the device.
- [Small bright clouds or lights could count as wide stars] → At least three spots are needed and only unsolved frames are checked.
- [The threshold comes from artificially blurred images] → Check on the Pi by defocusing on purpose (task 3.2). It is one constant.
- [The cause was reproduced with altered test images, not with a frame from the user's Pi] → Solved frames cannot show the warning any more, whatever the cause.
