# Proposal

## Why

The warning strip on the device always describes the finder camera, also on the Imaging screen, where "Out of focus" reads as if it meant the imaging camera. The imaging camera has no focus warning at all. The finder's cap check misses a covered camera as soon as its picture has a little noise: simulated black frames with levels of 2 ± 1 are reported as OK.

## What Changes

- The strip shows warnings of the camera that the open screen is about: the imaging camera on the Imaging screen, the finder on all others (Focus, Alignment, target selection, Navigation, Directions, Info, Settings, menus).
- New imaging camera warnings:
  - **"Out of focus"** when the selected star is seen clearly wider than a sharp star.
  - **"Blocked or cap on?"** when the whole picture stays black although a star, planet or the Moon should be in it.
- Finder: one simple **"Blocked or cap on?"** when the whole picture is black. It replaces "Lens cap on?" and "Field blocked?". **BREAKING** for readers of the state API: the ids `cap_on` and `field_blocked` become `blocked`.
- While imaging, a finder warning is mentioned only when it makes the directions out of date.

Out of scope: partly blocked views such as trees; focus warnings on planets, the Moon, clusters and galaxies; a focus number on the Imaging screen; warnings in the web UI for the imaging camera (its banner stays about the finder).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `image-feedback`: one blocked condition for the finder, and new conditions for the imaging camera.
- `imaging-ui`: the strip follows the camera of the open screen.
- `imaging-preview`: an all-black picture is reported as blocked.

## Impact

- **Code**: `feedback/`, `capture/detect.py`, `capture/imaging.py`, `capture/guidance.py`, `observation_context.py`, `hardware/screens/screen.py`, `hardware/screens/imaging.py`, `hardware/ui.py`.
- **API**: `feedback.id` in `/api/state`, see above. The web UI shows the message only and needs no change.
- **Docs**: `build/SETUP.md`.
- No new dependencies or settings.
