# Design

## Context

`renderer._transform` draws the strip on every screen from one global `feedback_provider`, set to the finder's `analyzer.get_feedback`. The Imaging screen has its own message row in the same place and explains a missing target through `guidance.advice` ("Not seen: calibration, focus, cap?"). `CapOnRule` and `ObjectBlockingField` compare values that were divided by the frame's maximum, so black noise looks bright to them.

Measured levels (0 – 255, reduced to 512 px):

| Frame | 99.9 % of pixels below | Stars found |
|---|---|---|
| Finder, darkest sky (`vega_focus.jpg`) | 12 | yes |
| Finder, `image.jpg` (black) | 1 | no |
| Finder, simulated cap, noise 2 ± 1 / 4 ± 2 | 5 / 10 | no |
| Imaging camera, the user's three trial frames | 10 / 35 / 35 | no object |

## Goals / Non-Goals

**Goals:** warnings that belong to the camera in use; few false ones.

**Non-Goals:** telling a cap from a tree, a cloud or wrong calibration in a black imaging frame. They look the same.

## Decisions

**1. The open screen provides its feedback.** `Screen.feedback()` returns the finder's result; `ImagingScreen` overrides it. `UIManager` points `feedback_provider` at the open screen. This also covers screens added later and changes from the web. Alternative: a camera argument in each render function would touch all of them.

**2. Same result type for both cameras.** The imaging controller stores a `FeedbackResult` with its time in `ImagingState`, with the same 5 s expiry. The strip then needs no knowledge of cameras. While a captured picture is shown, the strip stays as it is. The strip covers the Imaging screen's message line, so the message moves into the lower part of the picture meanwhile.

**3. Finder: one `BlockedRule`** replaces both old rules: 99.9 % of the pixels at or below 15 on the original levels, and fewer than three stars (`StarWidth` is 0). The two conditions together keep a dark sky with stars out. It is skipped for solved frames.

**4. Imaging camera: black means "no object found and not lit"**, which `detect` and `frame_is_lit` already tell. No fixed level is used, as the trial frames show a floor of 6 – 17 that depends on gain. Such a frame is normal on empty sky, so the warning also needs a bright target predicted in the field for 5 s, as `advice` requires today. It therefore replaces that message for black pictures. Faint targets are excluded: a galaxy is invisible in single frames by nature.

**5. Imaging focus from the narrower width of the star.** In the full-size frame around the detection, take the outline of the area above half height, holes filled by the outline, and the shorter side of its smallest enclosing rectangle, in arcseconds. "Out of focus" is above 10" in three frames in a row, and at least 10 pixels, as sharp stars are only a few pixels wide at short focal lengths. Prototype:

| Star | Measured |
|---|---|
| 3" sharp / 6" in poor air | 3.3" / 6.1" |
| 3" sharp, trailed by 7.5" | 3.5" |
| Defocused disc 15" / 30", ring 30" | 14.4" / 29.4" / 29.4" |

Saturated stars are skipped until the exposure has settled. The check needs a star as target, by kind and not by the chosen profile: Jupiter measures 44" when sharp. To check focus for a planet, select a bright star first; `build/SETUP.md` will say so.

**6. Finder warnings on the Imaging screen** only replace the texts "Directions out of date: hold still" and "Waiting for first solve...", for example with "Finder: out of focus". There they explain a problem the user has at that moment.

## Risks / Trade-offs

- [Wrong calibration or pointing also gives a black picture] → The message is a question. It ends as soon as anything is detected.
- [Strong defocus makes a star too faint to detect] → It shows as blocked. The guide lists focus as the next thing to check.
- [15 levels and 10" come from test images and a simulation] → Both are single constants and are checked on the Pi (task 4.2).
- [A brighter finder sensor floor would hide a cap] → As today; no solves are still visible.
