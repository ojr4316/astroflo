# Spec Delta

## MODIFIED Requirements

### Requirement: On-device feedback strip
While an image-feedback warning is active for the camera of the open screen, that screen SHALL show a one-line strip with the message along the bottom edge, coloured by severity. This SHALL be the imaging camera on the Imaging screen and the finder camera on every other screen. The strip SHALL disappear on a subsequent redraw once that camera's feedback is OK.

#### Scenario: Warning on any screen
- **WHEN** finder feedback reports "Blocked or cap on?" while the user is on the Navigation screen
- **THEN** the strip shows "Blocked or cap on?" in error colour without user input

#### Scenario: Finder warning while imaging
- **WHEN** the finder is out of focus and the imaging camera is not, and the Imaging screen is open
- **THEN** no strip is shown

#### Scenario: Imaging warning while navigating
- **WHEN** the imaging camera was reported out of focus and the user opens the Navigation screen
- **THEN** the strip shows only what the finder reports

#### Scenario: Warning cleared
- **WHEN** feedback returns to OK
- **THEN** the strip is no longer drawn on the next redraw

#### Scenario: Feedback unavailable
- **WHEN** reading feedback raises an error
- **THEN** the screen renders normally without a strip

## ADDED Requirements

### Requirement: Finder trouble while imaging
When the Imaging screen has no directions yet or they are out of date, and the finder camera has an active warning, the screen's message SHALL name the finder camera and its warning.

#### Scenario: Finder covered
- **WHEN** the finder camera is blocked and the last solve is older than 10 seconds
- **THEN** the Imaging screen's message says that the finder is blocked instead of asking to hold still

### Requirement: Message and warning visible together
While the strip is shown on the Imaging screen, the screen's message SHALL stay readable.

#### Scenario: Calibrating with a defocused star
- **WHEN** a calibration is running and the imaging camera is out of focus
- **THEN** both the calibration progress and the warning are visible
