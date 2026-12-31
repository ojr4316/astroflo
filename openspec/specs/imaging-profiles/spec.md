# imaging-profiles Specification

## Purpose

Gives each kind of target suitable imaging settings without the user having to know camera values, while still allowing them to be changed on the device.

## Requirements

### Requirement: Capture profiles
The system SHALL provide capture profiles for Moon, planet, star, cluster and galaxy. Each SHALL define starting exposure and gain, exposure and gain limits, how brightness is measured, and whether the preview is stacked. Nebulae SHALL use the galaxy profile.

#### Scenario: Bright profile
- **WHEN** the Moon or planet profile is active
- **THEN** short exposures are used and the preview is not stacked

#### Scenario: Faint profile
- **WHEN** the cluster or galaxy profile is active
- **THEN** exposure starts at the camera's maximum and the preview is stacked

### Requirement: Automatic profile selection
Unless overridden, the profile SHALL follow the kind of the selected target, and SHALL change when the target changes. Without a target, or for an unknown kind, the star profile SHALL be used.

#### Scenario: Saturn selected
- **WHEN** the user selects Saturn
- **THEN** the planet profile becomes active

#### Scenario: Andromeda selected
- **WHEN** the user selects M31
- **THEN** the galaxy profile becomes active

#### Scenario: Globular cluster selected
- **WHEN** the user selects M13
- **THEN** the cluster profile becomes active

#### Scenario: Target set from the web
- **WHEN** a target is set from the web UI by name
- **THEN** the profile is selected as if it had been chosen on the device

### Requirement: On-device setting changes
The user SHALL be able to change profile, exposure, gain and stacking on the Imaging screen, each with an automatic choice. Exposure and gain SHALL be offered in steps within the camera's limits. A change SHALL take effect on the next frame.

#### Scenario: Manual exposure
- **WHEN** the user sets exposure to a fixed value
- **THEN** that exposure is used and only gain remains automatic

#### Scenario: Back to automatic
- **WHEN** the user returns exposure to automatic
- **THEN** exposure is controlled by the active profile again

#### Scenario: Override profile
- **WHEN** the user selects the planet profile while a star is the target
- **THEN** the planet profile is used until the target changes or the user returns to automatic

### Requirement: Overrides end with the target
Manual profile, exposure, gain and stacking choices SHALL return to automatic when a different target is selected.

#### Scenario: Moving from the Moon to a galaxy
- **WHEN** exposure was fixed at 2 ms for the Moon and the user selects M31
- **THEN** the galaxy profile is active with automatic exposure

### Requirement: Search exposure
For planet and star profiles, while no object is detected in the live image, the system SHALL use a longer search exposure so that an out-of-focus or off-centre object is easy to see, and SHALL return to normal brightness control once an object is detected.

#### Scenario: Planet enters the field
- **WHEN** a planet enters the field during search
- **THEN** it is detected and exposure is reduced until the planet is not saturated
