# settings-ui Specification

## Purpose

Gives the user an on-device Settings screen for changing device settings with the buttons, without needing the web UI or a network connection.

## Requirements

### Requirement: Settings screen reachable from main menu
The main menu SHALL include a "Settings" entry as its last item that opens the Settings screen. The back button SHALL return to the main menu.

#### Scenario: Open settings
- **WHEN** the user selects "Settings" in the main menu
- **THEN** the Settings screen is displayed

#### Scenario: Leave settings during a switch
- **WHEN** the user presses back while a network switch is in progress
- **THEN** the main menu is displayed and the switch continues

### Requirement: Wi-Fi mode toggle
The Settings screen SHALL show a Wi-Fi control with the saved mode (Hotspot or Local), and selecting it SHALL request the other mode. If no mode has been saved, the control SHALL show the mode the device is currently in, or "Not set" if there is none.

#### Scenario: Toggle to local
- **WHEN** the user selects the control while it shows Hotspot
- **THEN** it shows Local and the device tries to join a local network

#### Scenario: Toggle to hotspot
- **WHEN** the user selects the control while it shows Local
- **THEN** it shows Hotspot and the device starts its hotspot

#### Scenario: First use without a connection
- **WHEN** the user selects the control while it shows "Not set"
- **THEN** hotspot mode is requested

#### Scenario: Pressed during a switch
- **WHEN** the user selects the control while a switch is in progress
- **THEN** the press is ignored

### Requirement: Network status display
While the Wi-Fi control or Back is selected, the Settings screen SHALL show the actual connection: its type, network name and web address. It SHALL show when a switch is in progress and the reason when the last switch failed or fell back.

#### Scenario: Connected
- **WHEN** the device is joined to a local network
- **THEN** the screen shows the network name and the address and port of the web UI

#### Scenario: Switching
- **WHEN** a switch is in progress
- **THEN** the screen shows that it is switching

#### Scenario: Fell back to hotspot
- **WHEN** joining a local network failed and the hotspot was activated
- **THEN** the screen shows the hotspot as the actual connection and that no local network was found

### Requirement: Network control unavailable
If the network cannot be controlled on this device, the Settings screen SHALL say so with the reason, and selecting the Wi-Fi control SHALL have no effect.

#### Scenario: Network tool missing
- **WHEN** the Settings screen is opened on a device without the required network tool
- **THEN** it shows that Wi-Fi control is unavailable and why

### Requirement: Finder camera controls
The Settings screen SHALL show the finder camera's exposure and gain. Up and down SHALL select a control; with one of these selected, left SHALL lower and right SHALL raise its value by one step, stopping at the ends. Steps SHALL cover exposures from 50 ms to 5 s and gains from 1 to 16.

#### Scenario: Longer exposure
- **WHEN** Exposure is selected at 600 ms and the user presses right
- **THEN** the screen shows the next longer step at once and the camera is asked to use it

#### Scenario: End of the range
- **WHEN** Gain is at 16 and the user presses right
- **THEN** it stays at 16

#### Scenario: Value set in the web
- **WHEN** the exposure was set to 750 ms in the web UI
- **THEN** the screen shows 750 ms, and left or right moves to the nearest step in that direction

#### Scenario: Wi-Fi is not changed by accident
- **WHEN** the Wi-Fi control is selected and the user presses left or right
- **THEN** the Wi-Fi mode does not change

### Requirement: Finder camera status display
While Exposure or Gain is selected, the Settings screen SHALL show whether a change is still being applied and how long ago a frame was last plate-solved.

#### Scenario: Applying
- **WHEN** a value was changed and the camera has not taken it over yet
- **THEN** the screen shows that it is being applied

#### Scenario: Checking the effect
- **WHEN** the change is applied and frames are being solved
- **THEN** the screen shows the time since the last solve

#### Scenario: Never solved
- **WHEN** no frame has been solved since the start
- **THEN** the screen says so
