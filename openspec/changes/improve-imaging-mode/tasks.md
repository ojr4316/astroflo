# Tasks

## 1. Find out what the camera can deliver

- [ ] 1.1 Extend `tools/sv105_probe.py` with the capped sweep of image controls (design 10), scoring distinct levels and share of pixels on the lowest level; verify the scoring with unit tests on synthetic clipped and unclipped frames
- [ ] 1.2 Apply measured image controls in `capture/sv105_camera.py`, skipping unsupported ones; verify with tests using stubbed `v4l2-ctl` output for supported, partly supported and unsupported cameras
- [ ] 1.3 Document the probe steps in `build/SETUP.md`; then on the Pi, run the probe capped and look at the Moon through the web or saved frames. Verify that `data/sv105_limits.json` contains image controls and that the Moon is visible in a saved frame. If dark frames are still clipped, stop and revisit group 6 with the user

## 2. Pointing accuracy

- [ ] 2.1 Stamp finder frames with their mid-exposure time and solve only the newest one; set `last_solved` only on success; verify with solver pipeline tests for a slow solver and for failing solves
- [ ] 2.2 Implement the pointing model (design 1) and use it for `TelescopeState` drift; verify with tests at declinations 0°, 41° and −30°, for averaging while still, and for movement
- [ ] 2.3 Add the shared projection with roll and replace `distance_north_east` in the web server; verify with a tetra3 test on `vega_focus.jpg` and `test.jpg` that directions match star positions in the image, and that web and Navigation agree
- [ ] 2.4 Make `Environment.time` current and refresh solar-system targets every 30 s; verify with a test using a stubbed ephemeris that a moving target's position follows the clock

## 3. Simulated sky

- [ ] 3.1 Extend `FakeImagingCamera` to draw the target from the simulated pointing with offset, rotation, drift, noise and clipping, and add the matching `runtime` settings; verify with tests for a target in the field, outside it, and drifting
- [ ] 3.2 Document the simulated sky settings in `build/SETUP.md` and verify the documented settings show a target in `python -m web.dev_server`

## 4. Profiles and exposure

- [ ] 4.1 Add `TargetState.kind`, the Messier type table and lookup in `Catalog`, and pass the kind from target selection and the web server; verify with tests that all 110 Messier objects have a kind and that Saturn, M31, M13, Vega and the Moon map as specified
- [ ] 4.2 Implement detection (design 6); verify with tests for a planet, a defocused disc, an extended galaxy, hot pixels only, corner glow only and an empty clipped frame, and that the three trial patterns (flat floor with corner glow) yield no detection
- [ ] 4.3 Implement profiles, search exposure and overrides, and make `next_settings` use them; verify with tests for a saturated small planet, the existing Moon and cluster convergence tests, fixed exposure, and overrides ending with the target

## 5. Calibration and in-field test

- [ ] 5.1 Implement calibration (design 4) with the `imaging_guide` settings; verify in simulation that offset is within 0.5' and rotation within 1°, and that movement, no detection, high declination, the Moon and a wrong focal length are refused with the old values kept
- [ ] 5.2 Use the calibrated sensor outline for the in-field test, with detection override and the uncalibrated circle; verify with tests for both edges, rotation, staleness and a changed finder alignment

## 6. Preview and stacking

- [ ] 6.1 Take live frames only while the screen is open or auto mode is on, publish the brightened preview, and move saving to the writer thread; verify with tests that live frames write no files and that all requested frames are saved, including at shutdown
- [ ] 6.2 Implement stacking (design 9); verify in simulation that a galaxy invisible in one noisy frame is detected after 30 drifting frames, and that restart, nudge, fast movement and uncalibrated cases behave as specified
- [ ] 6.3 Write the details file and the `_stack` image in `capture/image_store.py`; verify with tests for contents, null values, name collisions and a failed details write

## 7. Imaging screen

- [ ] 7.1 Add the guidance graphic to `hardware/renderer.py` (outline, live image, marker, arrow, scale steps); verify with tests for marker position at each scale, rotation, and no flicker around a threshold
- [ ] 7.2 Rebuild `hardware/screens/imaging.py` with layout, controls and messages (design 11), including the 3 s capture view; update `tests/test_imaging_ui.py` and `tests/test_sim_input.py` and verify they pass
- [ ] 7.3 View rendered screens for far, near, centred, stacking, uncalibrated, nothing detected and out-of-date states, and verify that text fits and the graphic is readable at 240×240
- [ ] 7.4 Document the imaging workflow in `build/SETUP.md`: Moon check, focus, calibration, choosing a target, reading the screen, and the clock limitation; verify each step against the simulator

## 8. Integration

- [ ] 8.1 Run the full `pytest` suite, including the tetra3 tests, and verify it passes
- [ ] 8.2 In `sim`, run the whole sequence with buttons only: calibrate on a star, select M31, follow directions, stack and capture; verify the saved files and details
- [ ] 8.3 On the Pi, measure redraw rate, live frame rate and button response with solver and stacking running; verify at least two redraws per second
- [ ] 8.4 Under the sky, calibrate on a bright star, then verify that Saturn and the core of M31 appear in the live view by following the directions, and tune the profile table from the details files
