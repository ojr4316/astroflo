# Design

## Context

- `build/SETUP.md` already has the user create a NetworkManager profile named `Hotspot` on `wlan0` with autoconnect on. Nothing in the code touches networking today.
- Screens only see shared state objects from `ObservationContext`. `ImagingController` is the pattern for slow hardware work: a thread that reads requests from, and publishes status to, such an object.
- `SettingsStore` persists settings, and the web form is generated from its schema, so any new settings group appears there automatically.
- The web server binds `0.0.0.0`, so it stays reachable after an address change without a restart.

## Goals / Non-Goals

**Goals:** reuse the controller/state and backend-registry patterns; keep all host commands in one module; make every path testable without Wi-Fi.

**Non-Goals:** a generic settings editor on the device; managing NetworkManager profiles or their autoconnect flags; storing Wi-Fi credentials in astroflo.

## Decisions

**1. `network/` package with a backend interface and a controller.**
- `NetworkBackend`: `unavailable_reason()`, `status()`, `start_hotspot()`, `join_local(deadline)`. `status()` returns the actual mode (`hotspot`/`local`/none), name and address; failures raise `NetworkError(message)`.
- `NmcliNetwork` (real) and `FakeNetwork` (in memory; `runtime.fake_local_network: false` makes local fail).
- `NetworkController` runs on its own thread and owns fallback, startup behaviour and persistence, so both backends share that logic.
- Alternative: call `nmcli` from the screen. Rejected because it blocks the input thread for up to a minute.

**2. `NetworkState` on `ObservationContext`.** Holds the saved mode, actual status, `switching`, message and unavailable reason, plus `request(mode)`. `request` sets `switching` under a lock before returning, so a second button press is ignored immediately. A single pending slot gives web requests latest-wins behaviour. The controller refreshes `status()` about every 5 s when idle, so rendering never runs a command.

**3. Settings.** New group `network.mode: Literal["unmanaged", "hotspot", "local"] = "unmanaged"`.
- `unmanaged` keeps an update from dropping a Pi off the network the user is connected through. Defaulting to `hotspot` would do that.
- An enum rather than an optional value, because the web form only renders plain enums, numbers, strings and booleans.
- The controller saves the mode before switching, so it survives a crash or power loss mid-switch.
- Selecting `unmanaged` in the web form stops applying a mode at startup and changes nothing now.

**4. `nmcli` through `subprocess.run`** with argument lists, timeouts and `-t` output. Changes use `sudo -n nmcli`, matching the existing `sudo` system actions; `-n` fails instead of hanging on a password prompt. Alternative: NetworkManager over D-Bus. Rejected because it adds a dependency for a handful of calls.
- Hotspot: check the `Hotspot` profile exists before changing anything, then `connection up id Hotspot`.
- Local: `connection down id Hotspot` first, because the Pi's radio generally cannot scan while hosting. Then rescan, and `connection up` each saved non-AP Wi-Fi profile whose SSID is visible, by autoconnect priority and then most recently used. The 60 s limit covers the whole attempt, with each command's timeout capped to the time left.
- `Hotspot` and `wlan0` are module constants matching `SETUP.md`.

**5. Backend registry entry `network`:** `pi` → `nmcli`, `sim` → `fake`, override with `runtime.network`. The registry check is Linux-only, like `sv105`. A missing `nmcli` is reported through `unavailable_reason()` instead, because a telescope that cannot toggle Wi-Fi should still start.

**6. Screen.** `SettingsScreen` uses `render_button_panel` like `ImagingScreen`: Back, `Wi-Fi: Hotspot|Local|Not set`, then status lines. It does not need `SettingsStore`; the web port is published on `NetworkState` at startup.

**7. Web.** `apply_settings` calls `request(mode)` only when `mode` is in the partial update and differs from the saved mode. The switch runs on the controller thread, so the HTTP response is normally sent before the connection drops. `app.js` asks for confirmation when the diff contains `network`.

## Risks / Trade-offs

- [Switching drops the browser and any SSH session] → confirmation in the web UI; fallback to hotspot; the device screen always shows the current address.
- [Local mode leaves the device without Wi-Fi for up to 60 s] → bounded, and shown as switching.
- [Hidden networks do not appear in scans, so they are not tried] → documented in `SETUP.md`.
- [`Hotspot` autoconnect may bring the hotspot up at boot before local mode is applied] → the controller switches at startup, at the cost of a short delay.
- [Local network lost later is not handled by astroflo] → NetworkManager's own autoconnect applies, and the user can toggle to Hotspot on the device.
- [`nmcli` behaviour cannot be verified in CI] → unit tests use recorded output; a manual check on the Pi is a task.

## Migration Plan

Existing `settings.json` files load with `unmanaged`, so nothing changes until the user picks a mode. To roll back, revert the code; the extra settings keys are ignored. The Pi keeps whichever connection was last active.
