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
The Settings screen SHALL show the actual connection: its type, network name and web address. It SHALL show when a switch is in progress and the reason when the last switch failed or fell back.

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
