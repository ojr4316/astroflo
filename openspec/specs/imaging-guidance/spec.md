# imaging-guidance Specification

## Purpose

Tells the user precisely and quickly how to move the telescope so that the selected target lands and stays in the centre of the imaging camera's very small field.

## Requirements

### Requirement: Guidance graphic
The Imaging screen SHALL show a central graphic with the imaging field's outline at its centre and the target's position relative to it, drawn to scale. The graphic SHALL use the same orientation as the Navigation screen and SHALL update without the user leaving the Imaging screen.

#### Scenario: Target in field
- **WHEN** the target is predicted to be inside the imaging field
- **THEN** the target marker is drawn inside the field outline at its predicted position

#### Scenario: Telescope is moved
- **WHEN** the user moves the telescope towards the target
- **THEN** the marker moves towards the centre of the field outline after the next solve

#### Scenario: No target selected
- **WHEN** no target is selected
- **THEN** the field outline and live image are shown, with a message that no target is selected

### Requirement: Automatic graphic zoom
The graphic SHALL choose its scale from the distance to the target, so that the target is visible whenever it is within 5° and the field outline fills the graphic when the target is in or next to the field. It SHALL show its current scale and SHALL NOT flicker between scales when the distance is near a threshold.

#### Scenario: Approaching the target
- **WHEN** the distance falls from 3° to 5'
- **THEN** the graphic zooms in by steps until the field outline fills it

#### Scenario: Target far away
- **WHEN** the target is more than 5° away
- **THEN** an arrow at the edge of the graphic points towards it

### Requirement: Distance and push directions
The Imaging screen SHALL show the total distance to the target and the up/down and left/right amounts to move, in degrees from 1° upward and in arcminutes with one decimal below 1°. Directions SHALL agree with the graphic.

#### Scenario: Far target
- **WHEN** the target is 3.2° up and 1.5° right
- **THEN** the screen shows an up amount of 3.2° and a right amount of 1.5°

#### Scenario: Close target
- **WHEN** the target is 0.1° left and level
- **THEN** the screen shows a left amount of 6.0' and no significant up/down amount

#### Scenario: Centred
- **WHEN** the target is within 1' of the field centre
- **THEN** the screen shows that the target is centred

### Requirement: Pointing follows the sky between solves
Between solves the system SHALL advance the pointing of an unmoved telescope at the sky's apparent rotation rate, correct at every declination, starting from the time the solved image was exposed.

#### Scenario: Drift near Andromeda
- **WHEN** the telescope is still at declination +41° for 10 seconds without a new solve
- **THEN** its right ascension has increased by 150 arcseconds of right ascension, within 2%, and its declination is unchanged

#### Scenario: Solve takes time
- **WHEN** a solve finishes 2 seconds after its image was exposed
- **THEN** the pointing shown accounts for the sky's movement during those 2 seconds

### Requirement: Pointing freshness
The age of the pointing SHALL be measured from the last successful solve. Failed solve attempts SHALL NOT make it fresh. The Imaging screen SHALL show the age, and SHALL mark guidance as out of date when it exceeds 10 seconds.

#### Scenario: Solves start failing
- **WHEN** every solve has failed for 12 seconds
- **THEN** guidance is marked as out of date and automatic capture is paused

### Requirement: Newest finder frame is solved
When finder frames arrive faster than they are solved, the system SHALL solve the newest frame and skip older waiting ones, so guidance delay does not grow over time.

#### Scenario: Slow solver
- **WHEN** solving takes three times as long as capturing for one minute
- **THEN** each solved frame is no older than one solve plus one capture at the time solving starts

### Requirement: Imaging calibration
The system SHALL let the user calibrate on the Imaging screen using a visible bright target. Calibration SHALL measure the offset between solved position and field centre, and the camera's rotation, and SHALL then use them for all imaging guidance. No image or solve SHALL be required from outside the device.

#### Scenario: Calibrate on a bright star
- **WHEN** the selected bright star is visible in the live image, the user starts calibration and leaves the telescope still
- **THEN** the system follows the star as it drifts, stores offset and rotation, and shows that calibration succeeded

#### Scenario: Guidance after calibration
- **WHEN** calibration is done and the telescope is moved to another target within 30°
- **THEN** a target predicted at the field centre is within 2' of the centre in the live image

#### Scenario: Nothing to calibrate on
- **WHEN** calibration is started while no object is detected in the live image
- **THEN** calibration does not start, any earlier calibration is kept, and the reason is shown

#### Scenario: Movement during calibration
- **WHEN** the object's path does not match the sky's drift, because the telescope was moved or the wrong object was followed
- **THEN** calibration fails with a reason and the earlier calibration is kept

### Requirement: Calibration is kept and checked
Calibration SHALL survive a restart. The Imaging screen SHALL show when the camera is not calibrated. Calibration SHALL be treated as missing once the finder alignment has changed since it was made.

#### Scenario: Restart
- **WHEN** astroflo restarts after a successful calibration
- **THEN** the calibration is still in use

#### Scenario: Finder realigned
- **WHEN** the user saves a new finder alignment
- **THEN** the Imaging screen shows that imaging calibration is needed

#### Scenario: Not calibrated
- **WHEN** no valid calibration exists
- **THEN** guidance still works from the solved position and is marked as approximate

### Requirement: Fine guidance from the live image
When the camera is calibrated and the target is detected in the live image, the system SHALL use its measured position there for distance, directions and the marker instead of the predicted one. For cluster and galaxy targets only an extended object SHALL be taken as the target. While the camera is not calibrated, a detected object SHALL be marked in the picture, with a request to calibrate instead of directions.

#### Scenario: Planet visible off-centre
- **WHEN** a planet is detected in the live image away from the centre
- **THEN** the directions lead that measured position to the centre, updated with each live frame

#### Scenario: Visible before calibration
- **WHEN** a bright star is visible in the live image and the camera is not calibrated
- **THEN** the star is marked where it is seen and the screen asks to calibrate

#### Scenario: Hot pixels
- **WHEN** the live image contains only single bright pixels at fixed positions
- **THEN** they are not treated as the target

### Requirement: Solar-system targets stay current
While the Moon, a planet or another solar-system object is the target, the system SHALL keep its position current to within 30 seconds of the device's clock.

#### Scenario: Following the Moon
- **WHEN** the Moon has been the target for one hour
- **THEN** guidance leads to its current position, not to where it was when selected

### Requirement: Directions agree everywhere
The directions shown on the Imaging screen, the Navigation screen and the web UI SHALL agree for the same pointing, target and finder camera roll, and SHALL match the orientation of the solved finder image.

#### Scenario: Rolled finder camera
- **WHEN** a recorded star field with a finder roll of about 64° is solved and one of its stars is the target
- **THEN** all three views show the star in the direction in which it lies in the recorded image

### Requirement: A single star is not a cluster or galaxy
With a calibrated camera, an object SHALL be taken as a cluster or galaxy target only while the telescope is still and the object is within 2' of the predicted position. Otherwise the predicted position SHALL be used.

#### Scenario: Bright star while pushing towards a cluster
- **WHEN** the Pleiades are the target and Alcyone is drawn out or defocused in the picture while the telescope moves
- **THEN** the distance and arrow keep pointing to the predicted position of the cluster

#### Scenario: Defocused star beside a cluster's position
- **WHEN** the telescope is still and a defocused star appears 5' from the predicted position of a cluster
- **THEN** the star is not taken as the target
