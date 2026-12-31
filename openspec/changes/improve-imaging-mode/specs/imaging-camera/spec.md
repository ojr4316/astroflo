# Spec Delta

## MODIFIED Requirements

### Requirement: Automatic capture only while target is in field
While automatic mode is enabled, the system SHALL capture frames only when the camera is connected, a target is selected, the latest successful plate solve is no older than 10 seconds, and the target lies within the imaging camera's field of view. The field of view SHALL be the sensor's actual outline including its calibrated offset and rotation. A target detected in the current live image SHALL count as in the field.

#### Scenario: Target in field
- **WHEN** auto mode is enabled, the camera is connected, and the most recent solve (under 10 s old) places the selected target inside the imaging field of view
- **THEN** the system captures and saves frames

#### Scenario: Target leaves field
- **WHEN** the target moves outside the imaging field of view
- **THEN** the system stops saving frames until the target is back in field

#### Scenario: No target selected
- **WHEN** auto mode is enabled but no target is selected
- **THEN** no frames are saved

#### Scenario: Stale solve
- **WHEN** the most recent successful plate solve is older than 10 seconds
- **THEN** no automatic frames are saved until a fresh solve confirms the target is in field

#### Scenario: Target beyond the short edge
- **WHEN** the camera is calibrated and the target is 7' from the field centre in the direction of the sensor's short side
- **THEN** the target is not in the field and no automatic frames are saved

#### Scenario: Not calibrated
- **WHEN** the camera is not calibrated
- **THEN** the target counts as in the field within a circle enclosing the sensor around the solved position

### Requirement: Automatic exposure and gain adjustment
In automatic mode and live view the system SHALL adjust exposure and gain from the brightness of recent frames as measured by the active capture profile, aiming to keep the target neither under- nor over-exposed. It SHALL prefer longer exposure over higher gain, raise gain only when exposure is at the profile's maximum, and keep both within the camera's supported ranges. Values fixed by the user SHALL NOT be adjusted.

#### Scenario: Frame too dark
- **WHEN** a frame's brightness is below the target range and exposure is below its maximum
- **THEN** the next frames use a longer exposure with gain unchanged

#### Scenario: Frame too dark at max exposure
- **WHEN** a frame is below the target range and exposure is already at its maximum
- **THEN** gain is increased, up to the camera's maximum gain

#### Scenario: Frame overexposed
- **WHEN** a frame has more than the allowed fraction of saturated pixels or brightness above the target range
- **THEN** gain is reduced first; once gain is at its minimum, exposure is reduced

#### Scenario: Frame within range
- **WHEN** a frame's brightness is within the target range
- **THEN** exposure and gain are left unchanged

#### Scenario: Very bright target (Moon)
- **WHEN** auto mode starts on a target that saturates the frame (e.g. the Moon) while settings are at maximum exposure and gain
- **THEN** within a handful of frames gain reaches its minimum and exposure is shortened until brightness is within the target range

#### Scenario: Very dim target (cluster in light-polluted sky)
- **WHEN** auto mode starts on a dim, background-limited target with short exposure and minimum gain
- **THEN** exposure is raised to its maximum and gain is then raised until brightness is within range or gain reaches its maximum

#### Scenario: Small bright target on a dark sky (planet)
- **WHEN** a detected planet covers a tiny part of an otherwise black frame and is saturated
- **THEN** exposure and gain are reduced from the planet's own brightness, although the frame's median is black

## ADDED Requirements

### Requirement: Faint signal is preserved
The system SHALL set the camera's image controls so that, where the camera allows it, a dark sky is recorded above the lowest output level. The settings SHALL come from a measurement on the device when one exists. A camera without such controls SHALL keep working with its defaults.

#### Scenario: Measured image controls
- **WHEN** a measurement with image controls exists and the camera connects
- **THEN** those controls are applied before the first frame

#### Scenario: Control not supported
- **WHEN** a measured control is not offered by the connected camera
- **THEN** it is skipped and the camera connects normally

### Requirement: Image control measurement
The camera measurement tool SHALL also measure, with the telescope capped, which image controls leave the most distinct brightness levels and the fewest pixels at the lowest level, and SHALL report whether faint signal can be recovered by stacking.

#### Scenario: Camera clips dark areas
- **WHEN** no combination of controls keeps dark pixels above the lowest level
- **THEN** the tool says that stacking will be of limited use on this camera
