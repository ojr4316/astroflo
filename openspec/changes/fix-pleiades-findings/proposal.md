# Proposal

## Why

A simulated session on the Pleiades found four problems: the Pleiades can't be selected, a single star can pass for the whole cluster, strong defocus gives no focus warning, and a faint star causes a false "Blocked or cap on?".

## What Changes

- M45 (Pleiades), M40 and M102 get their missing coordinates, so all 110 Messier objects can be selected.
- Cluster and galaxy targets are recognised in the picture only while the telescope is still and close to the predicted position. One star no longer pulls the arrow away while the telescope is pushed.
- "Out of focus" also appears for a bright star that is so defocused that its light is spread too thin for the normal detection.
- "Blocked or cap on?" appears only for targets bright enough to be visible for certain. For fainter ones the screen says that the target may be too faint.

Out of scope: focus warnings for clusters and galaxies; longer exposures for faint stars; detecting discs so wide or faint that they disappear in the noise; replacing `data/tyc.fits`.

## Capabilities

### New Capabilities
- `target-catalog`: which Messier objects can be selected, and where they are.

### Modified Capabilities

- `imaging-guidance`: when a detected object counts as a cluster or galaxy target.
- `image-feedback`: focus warning for strongly defocused stars; blocked warning only for bright targets.
- `imaging-preview`: message for a faint target that isn't seen.

## Impact

- **Code**: `astronomy/catalog.py`, `observation_context.py` (`TargetState` gets a magnitude), `hardware/screens/target_select.py`, `web/server.py`, `main.py`, `capture/guidance.py`, `capture/detect.py`, `capture/imaging_feedback.py`, `capture/imaging.py`.
- **Docs**: `build/SETUP.md`.
- No new dependencies or settings, and no change to the web API.
