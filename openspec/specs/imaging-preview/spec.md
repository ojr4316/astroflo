# imaging-preview Specification

## Purpose

Shows on the device what the imaging camera sees, live, after a capture and stacked for faint objects, so the user can confirm the target is in the field without a computer.

## Requirements

### Requirement: Live view
While the Imaging screen is open and the camera is connected, the system SHALL show the imaging camera's current view inside the field outline of the guidance graphic, refreshed after every frame. Live frames SHALL NOT be saved unless a capture was requested or automatic imaging is saving.

#### Scenario: Screen open without auto mode
- **WHEN** the Imaging screen is open and automatic imaging is off
- **THEN** the live view updates and no files are written

#### Scenario: Screen closed
- **WHEN** the user leaves the Imaging screen with automatic imaging off
- **THEN** the camera stops taking live frames

### Requirement: Captured image is shown
After a manual capture succeeds, the Imaging screen SHALL show the captured image across the full width of the screen for 3 seconds or until a button is pressed, and then return to guidance. That button press SHALL only close the image. When a stack was saved with the capture, the stacked view SHALL be shown.

#### Scenario: Manual capture
- **WHEN** the user takes a capture
- **THEN** the captured image is shown with its exposure and gain, followed by the guidance view

#### Scenario: Automatic captures
- **WHEN** automatic imaging is saving frames
- **THEN** the latest frame is shown in the live view and guidance stays visible

### Requirement: Preview contrast
Preview images SHALL be brightened for display so that faint detail is visible, with single hot pixels and the camera's smooth corner glow removed. The brightening SHALL NOT change saved camera frames.

#### Scenario: Faint object
- **WHEN** a frame contains an extended object only slightly brighter than its surroundings
- **THEN** the object is visible in the preview

#### Scenario: Moon
- **WHEN** a frame is filled by a well-exposed Moon
- **THEN** surface detail is visible and not blown out by the brightening

### Requirement: Empty view is explained
When no object is detected in the live view, the Imaging screen SHALL say so and give the most likely next step: move towards the target if it is predicted outside the field, or check for a cap or obstruction if a bright target is predicted inside. For a star or planet fainter than magnitude 4 or of unknown brightness it SHALL say that the target may be too faint.

#### Scenario: Target outside field
- **WHEN** nothing is detected and the target is predicted 12' from the field centre
- **THEN** the screen says the target is outside the field and shows the directions

#### Scenario: Bright target missing
- **WHEN** nothing is detected for 5 seconds although a planet, bright star or the Moon is predicted inside the field
- **THEN** the screen shows "Blocked or cap on?" if the picture is black, and otherwise suggests checking calibration and focus

#### Scenario: Faint star not seen
- **WHEN** nothing is detected for 5 seconds although a star of magnitude 8 is predicted inside the field
- **THEN** the screen says that the target may be too faint

### Requirement: Automatic stacking
With stacking active, the live view SHALL show the average of recent frames aligned to the sky, so that a fixed object builds up while noise falls. The number of stacked frames and total exposure SHALL be shown.

#### Scenario: Unmoved telescope
- **WHEN** a faint object drifts through the field of an unmoved telescope
- **THEN** it stays in one place in the stack and becomes clearer as frames are added

#### Scenario: Small correction
- **WHEN** the user nudges the telescope and most of the stacked area is still in the field
- **THEN** stacking continues aligned to the sky after the next solve

#### Scenario: Not calibrated
- **WHEN** stacking is active but the camera is not calibrated
- **THEN** single frames are shown with a message that stacking needs calibration

### Requirement: Stack restart
The stack SHALL restart when the target, profile, exposure or gain changes, or when less than half of the stacked area is still in the field. Frames taken while the telescope is moving quickly SHALL NOT be added.

#### Scenario: New target
- **WHEN** the user selects a different target
- **THEN** no frame of the previous target remains in the stack

#### Scenario: Large movement
- **WHEN** the telescope is moved by more than one field width
- **THEN** a new stack starts once it is still
