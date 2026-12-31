# Spec Delta

## ADDED Requirements

### Requirement: A single star is not a cluster or galaxy
With a calibrated camera, an object SHALL be taken as a cluster or galaxy target only while the telescope is still and the object is within 2' of the predicted position. Otherwise the predicted position SHALL be used.

#### Scenario: Bright star while pushing towards a cluster
- **WHEN** the Pleiades are the target and Alcyone is drawn out or defocused in the picture while the telescope moves
- **THEN** the distance and arrow keep pointing to the predicted position of the cluster

#### Scenario: Defocused star beside a cluster's position
- **WHEN** the telescope is still and a defocused star appears 5' from the predicted position of a cluster
- **THEN** the star is not taken as the target
