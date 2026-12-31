# Spec Delta

## MODIFIED Requirements

### Requirement: Fine guidance from the live image
When the camera is calibrated and the target is detected in the live image, the system SHALL use its measured position there for distance, directions and the marker instead of the predicted one. For cluster and galaxy targets only an extended object SHALL be taken as the target, and with a calibrated camera only while the telescope is still and the object is within 2' of the predicted position. While the camera is not calibrated, a detected object SHALL be marked in the picture, with a request to calibrate instead of directions.

#### Scenario: Planet visible off-centre
- **WHEN** a planet is detected in the live image away from the centre
- **THEN** the directions lead that measured position to the centre, updated with each live frame

#### Scenario: Visible before calibration
- **WHEN** a bright star is visible in the live image and the camera is not calibrated
- **THEN** the star is marked where it is seen and the screen asks to calibrate

#### Scenario: Hot pixels
- **WHEN** the live image contains only single bright pixels at fixed positions
- **THEN** they are not treated as the target

#### Scenario: Bright star while pushing towards a cluster
- **WHEN** the Pleiades are the target and Alcyone is drawn out or defocused in the picture while the telescope moves
- **THEN** the distance and arrow keep pointing to the predicted position of the cluster

#### Scenario: Defocused star beside a cluster's position
- **WHEN** the telescope is still and a defocused star appears 5' from the predicted position of a cluster
- **THEN** the star is not taken as the target
