# focus-measurement Specification

## Purpose

Gives the user a number to focus the finder camera by: the width of the brightest star in the current frame, and the best one so far.

## Requirements

### Requirement: Star width of the brightest star
For each analysed finder frame the system SHALL measure the full width at half maximum of the brightest star in pixels. The value SHALL grow as the star is defocused.

#### Scenario: Sharp star
- **WHEN** a frame with sharp stars is analysed
- **THEN** the value is above zero and close to the width of the brightest star

#### Scenario: Turning the focuser
- **WHEN** the same field is analysed with increasing defocus
- **THEN** each value is larger than the one before

#### Scenario: Long session
- **WHEN** more than 100 frames have been analysed and the focus changes
- **THEN** the shown value changes with the next frame

### Requirement: Best value
The system SHALL keep the smallest star width measured since the start and show it next to the current one.

#### Scenario: Focus passed
- **WHEN** the star gets wider again after its sharpest point
- **THEN** the best value still shows the sharpest width

### Requirement: No star to measure
When no star stands out from the background, the Focus screen, Info screen and web UI SHALL show that there is no measurement, and the best value SHALL NOT change.

#### Scenario: Cap on
- **WHEN** a black frame or a frame with only noise is analysed
- **THEN** no width is shown and the best value is unchanged
