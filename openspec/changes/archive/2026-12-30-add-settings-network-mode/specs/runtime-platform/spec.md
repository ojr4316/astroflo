# Spec Delta

## MODIFIED Requirements

### Requirement: Per-component backend override
The system SHALL let each hardware component (finder camera, imaging camera, solver, display, buttons, network) be set to a specific backend, overriding the profile default for that component only.

#### Scenario: Real solver with simulated camera
- **WHEN** the profile is `sim` and the solver backend is set to `tetra3`
- **THEN** simulated finder images are plate-solved by tetra3 while all other components stay simulated

#### Scenario: Backend unavailable on this platform
- **WHEN** a backend is requested that cannot run on the current OS or is not installed
- **THEN** startup fails with a message naming the backend and the reason, and does not fall back silently

#### Scenario: Network tool missing on Linux
- **WHEN** the real network backend is used on Linux but its host tool is not installed
- **THEN** startup continues, and network control is reported as unavailable with the reason
