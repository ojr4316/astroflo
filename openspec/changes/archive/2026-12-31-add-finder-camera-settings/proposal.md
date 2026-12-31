# Proposal

## Why

The finder camera's exposure and gain can only be changed in the web UI. At the telescope, sky brightness and moonlight change what the plate solver needs, and a phone or laptop is not always at hand. The device's own Settings screen should offer both.

## What Changes

- Add "Exposure" and "Gain" for the finder camera to the Settings screen on the device. Left and right change the selected value in steps.
- Show the effect while adjusting: whether the change is still being applied and how long ago the last plate solve was.
- Changes take effect without a restart and are kept after one. They are the same settings the web UI edits.
- Apply changes between two frames, with only the newest one counting. Today every web change reconfigures the camera from its own thread while it is capturing, which quick button presses would make worse.
- The finder controls on the web's Live tab follow changes made on the device, so that Apply does not write old values back.

"App settings" is taken to mean the Settings screen on the device; the web settings already contain both values.

Out of scope: automatic exposure for the finder camera, imaging camera settings (these are on the Imaging screen), and new limits in the web UI.

## Capabilities

### New Capabilities
- `finder-camera`: how exposure and gain changes of the plate-solving camera are applied, kept and shown in all interfaces.

### Modified Capabilities
- `settings-ui`: the Settings screen gets the two controls, and its status area follows the selected control.

## Impact

- **UI**: `hardware/screens/settings.py`, `hardware/renderer.py` (more compact button panel), `hardware/screen_factory.py`, `hardware/ui.py` (access to the saved settings).
- **Core**: `capture/camera.py`, `capture/rpi_camera.py`, `observation_context.py`, `main.py`.
- **Web**: `web/server.py` requests changes instead of starting threads; `web/static/app.js` keeps the finder controls current. The API stays the same.
- **Docs**: `build/SETUP.md`.
- No new dependencies or settings.
