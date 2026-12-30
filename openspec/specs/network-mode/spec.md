# network-mode Specification

## Purpose

Lets the device switch its Wi-Fi between hosting its own hotspot and joining a saved local network, while keeping the web UI reachable in the field.

## Requirements

### Requirement: Hotspot mode
When hotspot mode is requested, the system SHALL activate the hotspot already configured on the device, leaving any Wi-Fi network it had joined.

#### Scenario: Switch to hotspot
- **WHEN** hotspot mode is requested while the device is joined to a local network
- **THEN** the device hosts its hotspot and reports the hotspot name and its address

#### Scenario: Hotspot not configured
- **WHEN** hotspot mode is requested and no hotspot is configured on the device
- **THEN** the switch is reported as failed with a message that the hotspot is not set up, and the current connection is left unchanged

### Requirement: Local network mode
When local mode is requested, the system SHALL stop the hotspot and try to join the Wi-Fi networks saved on the device that are in range, until one succeeds or 60 seconds have passed.

#### Scenario: Saved network in range
- **WHEN** local mode is requested and a saved network is in range
- **THEN** the device joins it and reports the network name and the device's address

#### Scenario: First network fails
- **WHEN** two saved networks are in range and joining the first fails
- **THEN** the device tries the second

### Requirement: Fallback to hotspot
If local mode cannot join any network, the system SHALL activate the hotspot and report that it fell back. The saved mode SHALL remain local.

#### Scenario: No saved network in range
- **WHEN** local mode is requested and no saved network is in range
- **THEN** the hotspot is active again and the status says no local network was found

#### Scenario: Next start after a fallback
- **WHEN** astroflo starts after a previous fallback
- **THEN** it tries the local network again

#### Scenario: Fallback also fails
- **WHEN** no local network can be joined and the hotspot cannot be activated
- **THEN** the status reports that there is no Wi-Fi connection and astroflo keeps running

### Requirement: Mode is saved and applied at startup
The system SHALL save the mode when it is requested and SHALL apply it at the next startup. If the device is already in the saved mode, startup SHALL NOT interrupt the connection.

#### Scenario: Restart in the other mode
- **WHEN** hotspot mode is saved and astroflo starts while joined to a local network
- **THEN** the device switches to the hotspot

#### Scenario: Already in the saved mode
- **WHEN** local mode is saved and astroflo starts while joined to a local network
- **THEN** the connection is not interrupted

### Requirement: Network untouched until a mode is chosen
Until a mode has been chosen for the first time, the system SHALL NOT change the host's network and SHALL only report its current state.

#### Scenario: First start after an update
- **WHEN** astroflo starts with settings that contain no network mode
- **THEN** the existing Wi-Fi connection stays as it is

### Requirement: Switching does not block the application
A network switch SHALL run in the background, and a failed switch SHALL NOT stop the application. Only one switch SHALL run at a time.

#### Scenario: Switching while observing
- **WHEN** a switch is in progress
- **THEN** the screen, buttons, camera and solver keep working

#### Scenario: Request during a switch
- **WHEN** a different mode is saved from the web UI while a switch is in progress
- **THEN** the latest requested mode is applied after the current switch ends

### Requirement: Mode change from the web settings
The web settings form SHALL allow the network mode to be changed. It SHALL ask for confirmation first, stating that the browser may be disconnected.

#### Scenario: Change confirmed
- **WHEN** a user changes the network mode in the web settings and confirms
- **THEN** the setting is saved, the request is answered, and the switch starts

#### Scenario: Change cancelled
- **WHEN** the user declines the confirmation
- **THEN** nothing is saved and the network is unchanged

#### Scenario: Other setting changed
- **WHEN** a user saves settings without changing the network mode
- **THEN** no network switch is started

### Requirement: Simulated network
In the `sim` profile the system SHALL simulate mode switches, including a failed local connection, and SHALL NOT read or change the host's network.

#### Scenario: Toggle on a development machine
- **WHEN** the mode is switched while running in `sim`
- **THEN** the Settings screen shows the new mode and the host's Wi-Fi is unaffected
