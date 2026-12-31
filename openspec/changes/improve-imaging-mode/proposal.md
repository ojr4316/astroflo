# Proposal

## Why

A 35-image trial on Saturn and Andromeda produced only black frames, and the Imaging screen gives no picture, direction or explanation to correct it in the field. The imaging camera sees only 16' × 9' of sky, far less than the current alignment can reliably hit, so the user needs precise guidance and immediate visual confirmation on one screen.

### What the trial shows

Three sample frames and the code were examined.

- **The frames contain no recognisable object.** About three quarters of each frame sits at one black level, and the rest is a corner glow that looks the same in every frame. The few bright dots are mostly hot pixels at the same position in each frame.
- **Saturn should be obvious even when badly out of focus**, so it was most likely outside the field. Lost light (cap, camera not seated) is the other possibility and cannot be excluded from the frames.
- **Aiming is too coarse.** One finder pixel is about 2' of sky (the recorded test images solve to a 16.8° field, not the configured 21°), and alignment moves in whole finder pixels, shown at about 4' per screen pixel. The field is only 4.5' from centre to its long edge.
- **"In field" is too generous.** It uses a circle around the sensor, and only 54% of that circle is on the sensor. It also counts failed solves as fresh, so an old position can pass.
- **Position between solves drifts wrongly.** The estimate uses the wrong rate, and near Andromeda's declination it moves in the wrong direction.
- **The clock is read once at startup.** The Moon moves about 5' in 10 minutes, enough to leave this field, so its position goes out of date quickly.
- **The web UI's direction arrow turns the wrong way** as the finder camera's roll changes. Checked against two solved test images, the Navigation screen is right and the web arrow is not.
- **The camera discards faint signal.** Its output has only 4–5 brightness steps with a flat black floor, so exposure alone will not reveal faint objects.

## What Changes

- **Guidance on the Imaging screen**: a central graphic showing the sensor's field and the target, zooming in automatically as the target gets closer, with distance and push directions.
- **Imaging calibration**: a short one-time step on a bright object that measures where the imaging camera really points and how it is rotated.
- **Accurate pointing**: correct drift between solves, freshness based on successful solves only, use of the newest finder frame, current positions for the Moon and planets, an exact in-field test, and a corrected web arrow.
- **Live preview**: the Imaging screen shows a contrast-stretched live view, and each captured image for a few seconds after capture. It says when the camera sees nothing.
- **Capture profiles**: Moon, planet, star, cluster and galaxy, chosen from the target, with on-device override of profile, exposure and gain.
- **Auto-stacking**: for cluster and galaxy profiles the preview adds up frames, following the sky's drift.
- **Camera image controls**: measure and apply the camera settings that preserve faint signal.
- **Saved details**: each image gets a small file recording its settings and pointing; a manual capture during stacking also saves the stacked view.
- **Simulation**: a simulated sky for the imaging camera, so all of this can be tested without hardware.

Out of scope: motor control, tracking or guiding; dark and flat calibration frames; stacking saved images for final results; 16-bit or raw output; changes to the web UI's separate imaging camera.

## Capabilities

### New Capabilities
- `imaging-guidance`: where the imaging camera points relative to the target, its calibration, and the directions and graphic that bring the target to the centre.
- `imaging-profiles`: capture profiles per kind of target, automatic selection, and on-device overrides.
- `imaging-preview`: the live, captured and stacked images shown on the device.

### Modified Capabilities
- `imaging-camera`: in-field test uses the sensor's real outline, exposure control follows the active profile, and faint signal is preserved.
- `imaging-ui`: the Imaging screen layout, status and controls.
- `image-storage`: capture details file and saved stack.
- `hardware-simulation`: simulated sky for the imaging camera.

## Impact

- **Imaging**: `capture/imaging.py`, `capture/auto_exposure.py`, `capture/image_store.py`, `capture/sv105_camera.py`, `capture/fake_imaging_camera.py`, `tools/sv105_probe.py`, and new modules for pointing, calibration, profiles, preview and stacking.
- **Pointing**: `observation_context.py` (drift, solve time, target kind), `solve/solver.py`, `capture/camera.py`, `utils.py`. The Navigation, Directions and web views benefit from the same fixes.
- **Targets**: `astronomy/catalog.py` and `hardware/screens/target_select.py` provide the kind of target; `web/server.py` passes it on.
- **UI**: `hardware/screens/imaging.py` is rebuilt, with new drawing helpers in `hardware/renderer.py`.
- **Settings**: new `imaging_guide` group in `config.py`.
- **User**: must run the camera probe once and calibrate once on a bright object, and again after moving the finder or remounting the camera.
- No new dependencies.
