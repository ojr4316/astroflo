# Tasks

## 1. Applying changes

- [x] 1.1 Add requested values to `CameraState` and apply the newest request between frames in `Camera.capturer` (design 1); verify with tests with a fake camera that a change during a frame applies to the next one, that five quick changes configure once, that `start` uses the saved values, and that frame times use the exposure the frame was taken with
- [x] 1.2 Set the state in `RPiCamera.configure` only once the camera has settled, and keep capturing when a value isn't reached; verify with a stubbed `picamera2`
- [x] 1.3 Use requests in `web/server.py` and `ObservationContext.apply_settings`; verify with web tests that `/api/finder/camera` and `PUT /api/settings` save and request the values and start no thread

## 2. Settings screen

- [x] 2.1 Make the button panel compact enough for three controls and mark changeable values with arrows; verify by viewing rendered screens, including the longest network message, that nothing is cut off
- [x] 2.2 Add Exposure and Gain with steps, saving and status (design 2 – 5) and give the screen access to camera state, solver state and settings store; verify with tests for steps, both ends, a value between steps, left/right on Wi-Fi, a failing save, and all status texts
- [x] 2.3 Add a button-only test in `tests/test_sim_input.py` that changes exposure and gain and finds them in the settings file; verify that it passes and that the existing Wi-Fi tests still do

## 3. Web and documentation

- [x] 3.1 Keep the Live tab's finder fields current without overwriting edits (design 6); verify in a browser against `python -m web.dev_server`
- [x] 3.2 Describe the controls in `build/SETUP.md`, with how to choose values: raise exposure when stars are too faint, lower it when "Over-exposed" shows or stars trail; verify the described button presses in the simulator

## 4. Integration

- [x] 4.1 Run the full `pytest` suite and verify that it passes
- [ ] 4.2 On the Pi, change exposure and gain several times quickly while solving; verify that capturing continues, solves resume, and the values are still set after a restart
