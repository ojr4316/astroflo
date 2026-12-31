# Design

## Context

The capture thread (`Camera.capturer`) loops over `capture()`. The web calls `Camera.configure` from a new thread per change; on the Pi that sets the controls and then captures up to ten frames until the metadata match, in parallel with the capture loop. `CameraState.exposure` is overwritten at once, although the running frame still uses the old value; the time stamp of finder frames is calculated from it. The Settings screen only knows `NetworkState` and has one control, with room for eight status lines below.

## Goals / Non-Goals

**Goals:** one safe way to change the settings for device and web; quick button response.

**Non-Goals:** reading limits from the camera, and changing what the web accepts (100 µs – 30 s, gain 0 – 64).

## Decisions

**1. Request and applied values are separate.** `CameraState` gets `request(exposure, gain)` and `requested`; `exposure` and `gain` remain what the camera uses. Before each frame the capture thread takes the newest request and calls `configure`, which sets `exposure` and `gain` when it is done. `applying` is true while a request is open. The web endpoints, `apply_settings` and the screen all use `request`, and `Camera.start` uses the requested values. Alternative: a lock around `configure` and `capture` would still queue every intermediate value.

**2. The screen shows the requested value and saves on each press.** The request is only stored, so a press never waits for the camera. Saving is a small file written through `SettingsStore.update`, which is locked and also used by the web. Alternative: saving when leaving the screen loses the value if the power is cut, which is common in the field.

**3. Fixed steps:** 50, 100, 150, 200, 300, 400, 500, 600, 800 ms, 1, 1.5, 2, 3, 5 s; gain 1, 2, 4, 6, 8, 10, 12, 14, 16. These contain today's defaults (600 ms, 16). Sixteen is the highest gain the code has used so far. Five seconds, because the Imaging screen treats a solve older than 10 s as out of date and an unmoved telescope smears stars in longer exposures. Other values from the web stay valid and are left by the next press.

**4. Buttons as on the Imaging screen:** up/down select, left/right change, B back. A keeps toggling the Wi-Fi mode or going back, and does nothing on Exposure and Gain. Left/right do nothing on Wi-Fi, since a mode change can cut the connection. The selected value is drawn as `< Exposure: 600 ms >`.

**5. Status by selected control.** Three controls leave too little room for network and camera status together, so the panel shows the lines of the selected control. Rows become lower and closer, which leaves about seven lines. The longest network message (eight lines today) has to fit without cutting the reason; if needed, the lines are set closer.

**6. Web fields.** The Live tab fills the finder fields once per page load. They will be updated from the state stream whenever its values change, unless the field has the focus or contains an unapplied edit. The state keeps reporting `exposure_us` and `gain`, now as the requested values, so that fields don't jump back while a change is being applied.

## Risks / Trade-offs

- [After a long exposure, a change takes one frame plus the camera's settling frames] → The screen shows that it is being applied.
- [A setting too dark or bright stops solving] → The status shows the age of the last solve, and the values are one press away.
- [Behaviour of the real camera can't be tested off the Pi] → `RPiCamera.configure` keeps its logic and only moves to the capture thread; task 4.2 checks it on the Pi.
- [`capture/camera.py` has had local edits on the Pi] → Mentioned in the deployment steps.
