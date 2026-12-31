# Spec Delta

## MODIFIED Requirements

### Requirement: Frame classification with readable messages
Each analysed finder frame SHALL be classified into at most one feedback condition, choosing the highest-priority matching condition. Each condition SHALL have a stable id, a short human-readable message, and a severity (`warning` or `error`). When no condition matches, the result SHALL be `OK`.

#### Scenario: Lens cap on
- **WHEN** a frame with near-zero brightness is analysed
- **THEN** the result id is `blocked` with message "Blocked or cap on?" and severity `error`

#### Scenario: Multiple conditions match
- **WHEN** a frame matches both the over-exposed and the blur condition
- **THEN** only the higher-priority condition (over-exposed) is reported

#### Scenario: Good frame
- **WHEN** a frame matches no condition
- **THEN** the result id is `ok` and no warning is shown

### Requirement: Solved frames are not reported as unusable
When a frame was plate-solved, the system SHALL NOT report it as out of focus or blocked. Over-exposure SHALL still be reported. Results of a simulated solver SHALL NOT count as a plate solve.

#### Scenario: Dark sky with sharp stars
- **WHEN** a frame with a dark sky and few sharp stars is plate-solved
- **THEN** the feedback is `ok`

#### Scenario: Earlier warning
- **WHEN** an out-of-focus warning is active and the next frame is plate-solved
- **THEN** the feedback becomes `ok`

#### Scenario: Solved but over-exposed
- **WHEN** a plate-solved frame has too many saturated pixels
- **THEN** the feedback is `over_exposed`

#### Scenario: Simulated solver
- **WHEN** the simulated solver returns its position for a black frame
- **THEN** the feedback is `blocked`

## ADDED Requirements

### Requirement: Black finder frame means blocked
An unsolved finder frame SHALL be reported as blocked when all of it is black apart from sensor noise and no stars are detected. A frame that is only partly dark, or dark with visible stars, SHALL NOT be reported as blocked.

#### Scenario: Cap on with sensor noise
- **WHEN** a capped camera delivers a black picture with slight noise
- **THEN** the feedback is `blocked`

#### Scenario: Very dark sky
- **WHEN** an unsolved frame has a nearly black sky with several stars
- **THEN** the feedback is not `blocked`

### Requirement: Imaging camera focus warning
While a star is the target and is seen in the imaging camera's picture, the system SHALL report the imaging camera as out of focus when the star stays clearly wider than a sharp star. Trails from the sky's movement SHALL NOT count as width. Planets, the Moon, clusters and galaxies SHALL NOT cause this warning.

#### Scenario: Defocused star
- **WHEN** the selected star appears as a disc or ring 30" wide in several frames in a row
- **THEN** the imaging feedback is `blurred` with message "Out of focus"

#### Scenario: Sharp star that trails
- **WHEN** a sharp star is drawn out by a long exposure
- **THEN** no focus warning is reported

#### Scenario: Jupiter
- **WHEN** Jupiter is the target and appears 45" wide
- **THEN** no focus warning is reported

### Requirement: Imaging camera blocked warning
The system SHALL report the imaging camera as blocked when its whole picture has been black with nothing detected for 5 seconds, although a star, planet or the Moon is predicted inside its field. It SHALL NOT report this when no target is expected in the picture, or for clusters and galaxies.

#### Scenario: Cap left on
- **WHEN** Saturn is predicted inside the field and the picture stays black for 5 seconds
- **THEN** the imaging feedback is `blocked` with message "Blocked or cap on?"

#### Scenario: Empty sky
- **WHEN** the picture is black and the target is predicted outside the field
- **THEN** no blocked warning is reported

#### Scenario: Object appears
- **WHEN** the blocked warning is active and an object is detected
- **THEN** the warning ends
