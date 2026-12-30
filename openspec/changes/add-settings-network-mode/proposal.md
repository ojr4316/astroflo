# Proposal

## Why

The web UI is reached either through the Pi's own hotspot (in the field) or through a home/observatory network, but switching between them means running `nmcli` over SSH, which itself depends on the network being changed. The device needs a way to switch from its own screen and buttons.

## What Changes

- Add a "Settings" entry at the end of the main menu that opens a new Settings screen.
- Add a Wi-Fi toggle to that screen with two modes:
  - **Hotspot**: the device hosts its own Wi-Fi network.
  - **Local**: the device tries to join a Wi-Fi network already saved on it. If none can be joined, it returns to the hotspot so the web UI stays reachable.
- Show the actual network, web address, and switching or failure status on the Settings screen.
- Remember the chosen mode and apply it at startup. Until a mode is first chosen, astroflo does not touch the host's network.
- The saved mode also appears in the web settings form (which lists all settings), with a confirmation because changing it can disconnect the browser.
- Simulate the network in the `sim` profile, so a development machine's Wi-Fi is never changed.

Out of scope: entering Wi-Fi passwords or adding networks on the device, creating the hotspot profile (still done once per `build/SETUP.md`), Ethernet, and reacting to a network lost after a successful switch.

## Capabilities

### New Capabilities
- `settings-ui`: the on-device Settings screen, its menu entry, and the Wi-Fi control and status shown on it.
- `network-mode`: switching between hotspot and local network, fallback, persistence, and startup behaviour.

### Modified Capabilities
- `runtime-platform`: networking becomes a per-component backend, and a missing network tool does not stop startup.

## Impact

- **UI**: `hardware/state.py`, `hardware/screen_factory.py`, `hardware/screens/main_menu.py`, new `hardware/screens/settings.py`. Pressing up from the first menu item now lands on Settings instead of Imaging.
- **Core**: new `network/` package, `config.py` (new `network` group, `runtime.network`), `observation_context.py`, `backends.py`, `main.py`.
- **Web**: `web/server.py` applies a changed mode; `web/static/app.js` asks for confirmation.
- **Host**: needs NetworkManager and passwordless `sudo` for `nmcli` on the Pi. No new Python dependencies.
