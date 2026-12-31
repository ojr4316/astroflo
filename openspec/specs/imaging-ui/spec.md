# imaging-ui Specification

## Purpose
Gives the user on-device visibility and control of the imaging camera: connection status at a glance, an automatic-mode setting, and a manual capture button.

## Requirements

### Requirement: Connection indicator on every screen
Every screen SHALL show a small status dot in a fixed corner: green when the imaging camera is connected, red when it is disconnected. The dot SHALL reflect the current connection status on each redraw.

#### Scenario: Connected
- **WHEN** the imaging camera is connected
- **THEN** a green dot is shown on whichever screen is displayed

#### Scenario: Disconnected
- **WHEN** the imaging camera is disconnected
- **THEN** a red dot is shown on whichever screen is displayed

#### Scenario: Status change while viewing a screen
- **WHEN** the camera is unplugged while the user is on any screen
- **THEN** the dot turns from green to red on a subsequent redraw without user input

### Requirement: Imaging screen reachable from main menu
The main menu SHALL include an "Imaging" entry that opens an Imaging screen. The back button SHALL return from the Imaging screen to the main menu.

#### Scenario: Open imaging screen
- **WHEN** the user selects "Imaging" in the main menu
- **THEN** the Imaging screen is displayed

#### Scenario: Leave imaging screen
- **WHEN** the user presses back on the Imaging screen
- **THEN** the main menu is displayed and automatic mode keeps its current setting

### Requirement: Auto mode setting
The Imaging screen SHALL show an "Auto" setting with its current value (On/Off) that the user can toggle.

#### Scenario: Toggle auto on
- **WHEN** the user toggles Auto while it is Off
- **THEN** the setting shows On and automatic imaging is enabled

#### Scenario: Toggle auto off
- **WHEN** the user toggles Auto while it is On
- **THEN** the setting shows Off and automatic imaging stops after the current frame

### Requirement: Manual capture button
The Imaging screen SHALL provide a "Capture" button that triggers one manual capture, and SHALL briefly show the result (saved or failed).

#### Scenario: Capture succeeds
- **WHEN** the user presses Capture with the camera connected
- **THEN** one manual frame is saved and the screen shows a "Saved" confirmation

#### Scenario: Capture fails
- **WHEN** the user presses Capture with the camera disconnected
- **THEN** the screen shows a failure message and no file is written

### Requirement: Imaging status display
The Imaging screen SHALL display the target, active profile, current exposure, gain, whether the target is in field, and the number of frames saved this session, together with the guidance graphic and directions. All of this SHALL be readable on the device's 240×240 screen without switching screens.

#### Scenario: Auto imaging running
- **WHEN** automatic imaging is saving frames of the target
- **THEN** the screen shows the target as in field and the saved-frame count increases as frames are written

#### Scenario: Everything on one screen
- **WHEN** the Imaging screen is open with a target selected and a recent solve
- **THEN** the graphic, distance, directions, exposure and gain are visible at the same time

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
