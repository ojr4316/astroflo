# finder-camera Specification

## Purpose

Covers exposure and gain of the finder camera that is used for plate solving: how changes from the device or the web are applied, kept and shown.

## Requirements

### Requirement: Exposure and gain changes apply while running
A changed finder exposure or gain SHALL take effect without a restart. It SHALL be applied between two frames, never while a frame is being captured. When several changes are made before the camera is ready, only the newest values SHALL be applied.

#### Scenario: Change while solving
- **WHEN** the exposure is changed while frames are being captured
- **THEN** the frame in progress is finished and later frames use the new exposure

#### Scenario: Several quick changes
- **WHEN** the exposure is changed five times during one long frame
- **THEN** the camera is configured once, with the last value

#### Scenario: Camera cannot reach the value
- **WHEN** the camera does not reach the requested value
- **THEN** capturing continues with the closest value it accepted

### Requirement: Exposure and gain are kept
Finder exposure and gain set on the device or in the web UI SHALL be saved and used again after a restart. If saving fails, the change SHALL still apply until the restart, and the user SHALL be told that it was not saved.

#### Scenario: Restart
- **WHEN** the exposure is set to 1 s on the device and astroflo is restarted
- **THEN** the finder camera starts with 1 s

#### Scenario: Storage not writable
- **WHEN** a value is changed on the device and the settings file cannot be written
- **THEN** the camera uses the new value and the screen says that it was not saved

### Requirement: Interfaces show the same values
The device and the web UI SHALL show the same finder exposure and gain. The web's finder controls SHALL follow changes made elsewhere, except for a field that the user is editing.

#### Scenario: Changed on the device
- **WHEN** the gain is changed on the device while the web's Live tab is open
- **THEN** the web's gain field shows the new value

#### Scenario: Editing in the web
- **WHEN** the user has typed a new exposure that is not applied yet
- **THEN** state updates do not overwrite it
