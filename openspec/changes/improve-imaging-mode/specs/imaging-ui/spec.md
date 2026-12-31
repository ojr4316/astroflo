# Spec Delta

## MODIFIED Requirements

### Requirement: Imaging status display
The Imaging screen SHALL display the target, active profile, current exposure, gain, whether the target is in field, and the number of frames saved this session, together with the guidance graphic and directions. All of this SHALL be readable on the device's 240×240 screen without switching screens.

#### Scenario: Auto imaging running
- **WHEN** automatic imaging is saving frames of the target
- **THEN** the screen shows the target as in field and the saved-frame count increases as frames are written

#### Scenario: Everything on one screen
- **WHEN** the Imaging screen is open with a target selected and a recent solve
- **THEN** the graphic, distance, directions, exposure and gain are visible at the same time

## ADDED Requirements

### Requirement: Imaging screen controls
On the Imaging screen, one button SHALL take a capture directly and one SHALL go back. The joystick SHALL choose a setting (auto mode, profile, exposure, gain, stacking, calibration) and change its value, while the guidance graphic stays visible.

#### Scenario: Capture without navigating
- **WHEN** the user presses A on the guidance view
- **THEN** one manual capture is taken, whichever setting is selected

#### Scenario: Change exposure while guiding
- **WHEN** the user selects exposure and moves the joystick right
- **THEN** the next longer exposure is shown and applied, and the graphic keeps updating

### Requirement: Guidance stays responsive
Taking frames, stacking and saving SHALL NOT delay the Imaging screen's response to buttons, and the guidance graphic SHALL be redrawn at least twice per second on the device.

#### Scenario: Long exposure
- **WHEN** a frame with the camera's longest exposure is being taken
- **THEN** button presses are still handled and directions keep updating
