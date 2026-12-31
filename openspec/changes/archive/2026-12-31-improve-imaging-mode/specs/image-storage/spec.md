# Spec Delta

## ADDED Requirements

### Requirement: Capture details file
Each saved image SHALL be accompanied by a file with the same name and a `.json` extension containing the capture time, exposure, gain, profile, target name and coordinates, telescope pointing and its age, predicted distance of the target from the field centre, whether an object was detected, and whether the camera was calibrated. Unknown values SHALL be null.

#### Scenario: Automatic capture
- **WHEN** a frame is saved as `2026-11-11_21-04-05-123.png`
- **THEN** `2026-11-11_21-04-05-123.json` in the same directory describes it

#### Scenario: Details cannot be written
- **WHEN** the image is saved but writing its details fails
- **THEN** the capture still counts as saved

### Requirement: Saved stack
A manual capture taken while a stack is shown SHALL also save the stacked view next to the captured frame, with `_stack` added to its name. The captured frame itself SHALL remain unprocessed.

#### Scenario: Capture while stacking a galaxy
- **WHEN** the user takes a capture while a stack of 40 frames is shown
- **THEN** the unprocessed frame and a `_stack` image are saved, and the details record 40 stacked frames

#### Scenario: Capture without a stack
- **WHEN** the user takes a capture while no stack is shown
- **THEN** only the captured frame and its details are saved
