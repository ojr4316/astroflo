# Spec Delta

## ADDED Requirements

### Requirement: Simulated imaging sky
In the `sim` profile the simulated imaging camera SHALL be able to show the selected target where the simulated telescope pointing places it, with a configurable camera offset, rotation, noise and dark-level clipping, so that guidance, calibration and stacking can be tested without hardware. Objects SHALL drift through the view as for an unmoved telescope.

#### Scenario: Target in the simulated field
- **WHEN** the simulated pointing places the target 3' from the camera's centre
- **THEN** the object appears 3' from the centre of the simulated frame

#### Scenario: Calibration in simulation
- **WHEN** calibration is run on a simulated bright star with a camera offset of 8' and rotation of 30°
- **THEN** the measured offset is within 0.5' and the rotation within 1° of the configured values

#### Scenario: Target outside the simulated field
- **WHEN** the simulated pointing places the target 1° away
- **THEN** the simulated frame shows only background
