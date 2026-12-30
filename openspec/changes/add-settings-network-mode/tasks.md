# Tasks

## 1. Settings, state and backends

- [x] 1.1 Add the `network.mode` group and `runtime.network` (`auto`/`nmcli`/`fake`) to `config.py`; add a test that old settings files load as `unmanaged` and verify it passes
- [x] 1.2 Add `NetworkState` to `observation_context.py` with a locked `request(mode)` and single pending slot; add `tests/test_network.py` cases for immediate `switching` and latest-wins, and verify they pass
- [x] 1.3 Create `network/` with the `NetworkBackend` interface, `NetworkError` and `FakeNetwork` (including forced local failure); verify with unit tests of its mode changes
- [x] 1.4 Implement `NmcliNetwork` per design decision 4; verify with tests that stub `subprocess.run` with recorded output: status for AP/client/none, names containing escaped colons, hotspot profile missing (no change made), first network failing then second succeeding, none in range, 60 s limit, `sudo` refused, `nmcli` missing
- [x] 1.5 Register the `network` component in `backends.py` and document it in the `build/SETUP.md` backend table; extend `tests/test_platform.py` for the profile defaults, non-Linux rejection, and startup allowed without `nmcli`, and verify they pass

## 2. Controller

- [x] 2.1 Implement `NetworkController` (save, switch, fallback, idle status refresh, stop); verify with `FakeNetwork` tests for success, fallback keeping `local` saved, fallback also failing, and an unexpected backend error not ending the thread
- [x] 2.2 Apply the saved mode at startup; verify with tests that `unmanaged` and already-in-mode make no changes, and that a differing mode switches
- [x] 2.3 Start and stop the controller in `main.py` and publish the web port on `NetworkState`; verify `tests/test_smoke.py` still exits cleanly in `sim`

## 3. Settings screen

- [x] 3.1 Add `ScreenState.SETTINGS` and `hardware/screens/settings.py`, and register it in `screen_factory.py`; verify with tests for the toggle in both directions, "Not set", ignored presses while switching or unavailable, and each status line, plus `tests/test_screens_render.py`
- [x] 3.2 Add "Settings" as the last main menu entry; update `tests/test_sim_input.py` (`MENU_ITEMS`, and the two tests that reach Imaging by wrapping upward) and verify it passes
- [x] 3.3 View the rendered Settings screen in `sim` for connected, switching and fallback states, and verify that long network names and messages fit the 240 px width

## 4. Web settings

- [x] 4.1 Request a switch from `apply_settings` in `web/server.py` only when the mode changed; verify with `tests/test_web.py` cases for changed, unchanged, unrelated and `unmanaged` updates
- [x] 4.2 Ask for confirmation in `app.js` when the diff contains `network`; verify in `python -m web.dev_server` that cancelling saves nothing and confirming switches the simulated mode

## 5. Integration

- [ ] 5.1 Document the toggle, saving a home network with `nmcli`, fallback, hidden networks and the `sudo` requirement in `build/SETUP.md`; verify the commands during 5.3
- [x] 5.2 Run the full `pytest` suite and verify it passes
- [ ] 5.3 On the Pi, verify from the device buttons: hotspot to local, local to hotspot, fallback with no known network in range, and the saved mode after a reboot
