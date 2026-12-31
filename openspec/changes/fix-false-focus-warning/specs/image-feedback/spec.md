# Spec Delta

## ADDED Requirements

### Requirement: Solved frames are not reported as unusable
When a frame was plate-solved, the system SHALL NOT report it as out of focus, cap on or field blocked. Over-exposure SHALL still be reported. Results of a simulated solver SHALL NOT count as a plate solve.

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
- **THEN** the feedback is `cap_on`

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
