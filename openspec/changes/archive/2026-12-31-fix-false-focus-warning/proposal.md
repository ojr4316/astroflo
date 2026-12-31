# Proposal

## Why

"Out of focus" is often shown while the finder camera is in focus and plate solving works. The check measures the average edge strength of the whole frame relative to its brightest pixel. A dark sky with a few sharp stars has almost no edges on average, so it counts as blurred, while real blur raises the value.

Measured on the repository's images:

| Frame | Plate solve | Value (warning below 0.005) | Shown today |
|---|---|---|---|
| `vega_focus.jpg` | solved | 0.0054 | OK, barely |
| same, sky 1 level darker | solved | 0.0035 | Out of focus |
| same, half the exposure | solved | 0.0029 | Out of focus |
| same, blurred until it no longer solves | failed | 0.0073 | OK |

## What Changes

- A frame that was plate-solved never shows "Out of focus", "Lens cap on?" or "Field blocked?": solving proves that stars are visible and sharp enough. "Over-exposed" can still be shown.
- For frames that were not solved, focus is judged by the size of the stars instead of the average edge strength. Without enough stars to judge, no focus warning is shown.
- The `Sharpness` metric in the state API is replaced by `StarWidth`. Nothing in this repository reads `Sharpness`.

Out of scope: the thresholds of the other warnings on unsolved frames, and the FWHM number on the Focus screen (it has separate faults, see design.md).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `image-feedback`: warnings take the plate solve into account, and the focus warning is based on star size.

## Impact

- **Code**: `solve/solver.py`, `solve/fake_solver.py`, `analyzer.py`, `feedback/` (metric, blur rule, classification).
- **API**: `feedback.metrics` in `/api/state` contains `StarWidth` instead of `Sharpness`.
- **Tests**: the defocused images in `tests/test_image_feedback.py` are smooth glows without stars and have to be replaced by blurred star fields.
- No new dependencies or settings.
