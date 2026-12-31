# Proposal

## Why

The FWHM number meant to help with focusing the finder camera is useless: it reads 0 for every sharp test image, and it stops changing after 100 frames. "Best" is therefore always 0 as well.

## What Changes

- FWHM is the real width of the brightest star, the one the Focus screen shows. It gets smaller as the star gets sharper.
- The number keeps following new frames for as long as the device runs.
- When no star stands out, "no star" is shown instead of a number, and the best value is not affected.

Out of scope: resetting the best value on request, choosing another star, and hot pixels brighter than all stars.

## Capabilities

### New Capabilities
- `focus-measurement`: the star width shown while focusing the finder camera.

### Modified Capabilities

None.

## Impact

- **Code**: `analyzer.py`, `hardware/screens/focus.py`, `hardware/screens/info.py`, `web/server.py` (`focus.fwhm` can be null), `web/static/app.js`.
- No new dependencies or settings.
