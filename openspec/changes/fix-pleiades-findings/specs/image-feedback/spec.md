# Spec Delta

## MODIFIED Requirements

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
