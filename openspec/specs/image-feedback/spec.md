# image-feedback Specification

## Purpose
Tells the user when finder frames are unusable (cap on, over-exposed, out of focus, field blocked) and why, so they can correct it.

## Requirements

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

### Requirement: Feedback state is always readable
The current feedback SHALL be readable at any time, including before any frame has been analysed. A warning SHALL remain current until a later frame clears it or it is older than 5 seconds.

#### Scenario: Before first frame
- **WHEN** feedback is read before any frame is analysed
- **THEN** the result is `ok` and no error is raised

#### Scenario: Warning clears
- **WHEN** a warning was reported and the next analysed frame matches no condition
- **THEN** the current feedback becomes `ok`

#### Scenario: Warning expires
- **WHEN** a warning is more than 5 seconds old and no newer frame has been analysed
- **THEN** the current feedback is `ok`

### Requirement: Feedback in the state API
The state snapshot (`GET /api/state` and `/ws/state`) SHALL include a `feedback` object with `id`, `message`, `severity` (null when OK), `age_s`, and the latest metric values by name.

#### Scenario: Active warning
- **WHEN** the latest frame was classified as over-exposed
- **THEN** `feedback.id` is `over_exposed` and `feedback.metrics` includes the saturated-pixel fraction

#### Scenario: No frames yet
- **WHEN** the state is requested before any frame is analysed
- **THEN** `feedback.id` is `ok` and `feedback.metrics` is empty

### Requirement: Web feedback banner
The web Live tab SHALL show a banner with the feedback message while a warning is active, styled by severity, and SHALL hide it when feedback is OK.

#### Scenario: Warning shown
- **WHEN** the state stream reports `feedback.id` `blurred`
- **THEN** the Live tab shows the blur message in a warning-styled banner

#### Scenario: Warning cleared
- **WHEN** a later state update reports `feedback.id` `ok`
- **THEN** the banner is hidden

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

### Requirement: Focus is judged by star size
For a frame that was not plate-solved, the system SHALL report out of focus only when several stars are detected and they are wider than sharp stars of the finder camera. The result SHALL NOT depend on sky brightness, exposure or a single bright star. When too few stars are detected to judge, it SHALL NOT report out of focus.

#### Scenario: Defocused stars
- **WHEN** an unsolved frame shows several clearly widened stars
- **THEN** the feedback is `blurred`

#### Scenario: Sharp stars but no solve
- **WHEN** a frame with sharp stars could not be solved
- **THEN** the feedback is not `blurred`, also when the sky is darker or the exposure shorter

#### Scenario: Moon in the frame
- **WHEN** an unsolved frame contains the Moon and several sharp stars
- **THEN** the feedback is not `blurred`

#### Scenario: No stars
- **WHEN** an unsolved frame shows no stars, for example because of clouds
- **THEN** the feedback is not `blurred`

### Requirement: Focus measurement does not wait for the solver
The star measurements used while focusing SHALL be updated from a new frame without waiting for its plate solve to finish.

#### Scenario: Slow failing solves
- **WHEN** the finder is out of focus and each solve takes several seconds to fail
- **THEN** the Focus screen's measurement is updated when each solve starts, not when it ends

### Requirement: Black finder frame means blocked
An unsolved finder frame SHALL be reported as blocked when all of it is black apart from sensor noise and no stars are detected. A frame that is only partly dark, or dark with visible stars, SHALL NOT be reported as blocked.

#### Scenario: Cap on with sensor noise
- **WHEN** a capped camera delivers a black picture with slight noise
- **THEN** the feedback is `blocked`

#### Scenario: Very dark sky
- **WHEN** an unsolved frame has a nearly black sky with several stars
- **THEN** the feedback is not `blocked`

### Requirement: Imaging camera focus warning
While a star is the target and is seen in the imaging camera's picture, the system SHALL report the imaging camera as out of focus when the star stays clearly wider than a sharp star. This SHALL include a bright star whose light is spread so thin that the live view doesn't detect it as an object, as long as it stands out from the noise. Trails from the sky's movement SHALL NOT count as width. Planets, the Moon, clusters and galaxies SHALL NOT cause this warning.

#### Scenario: Defocused star
- **WHEN** the selected star appears as a disc or ring 30" wide in several frames in a row
- **THEN** the imaging feedback is `blurred` with message "Out of focus"

#### Scenario: Sharp star that trails
- **WHEN** a sharp star is drawn out by a long exposure
- **THEN** no focus warning is reported

#### Scenario: Jupiter
- **WHEN** Jupiter is the target and appears 45" wide
- **THEN** no focus warning is reported

#### Scenario: Strongly defocused bright star
- **WHEN** Alcyone (magnitude 2.9) appears as a ring 60" wide that is weaker than the noise of single pixels
- **THEN** the imaging feedback is `blurred` and not `blocked`

#### Scenario: Empty sky
- **WHEN** the picture shows only noise and light pollution
- **THEN** no focus warning is reported

### Requirement: Imaging camera blocked warning
The system SHALL report the imaging camera as blocked when its whole picture has been black with nothing detected for 5 seconds, although the Moon, a planet or a star of magnitude 4 or brighter is predicted inside its field. It SHALL NOT report this when no target is expected in the picture, for fainter targets and those of unknown brightness, or for clusters and galaxies.

#### Scenario: Cap left on
- **WHEN** Saturn is predicted inside the field and the picture stays black for 5 seconds
- **THEN** the imaging feedback is `blocked` with message "Blocked or cap on?"

#### Scenario: Empty sky
- **WHEN** the picture is black and the target is predicted outside the field
- **THEN** no blocked warning is reported

#### Scenario: Object appears
- **WHEN** the blocked warning is active and an object is detected
- **THEN** the warning ends

#### Scenario: Faint star
- **WHEN** a star of magnitude 8 is the target, it is predicted inside the field and the picture is black
- **THEN** no blocked warning is reported
