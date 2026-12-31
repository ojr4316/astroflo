# target-catalog Specification

## Purpose

Defines which deep-sky objects the user can choose as a target and that each of them has a usable position.

## Requirements

### Requirement: Every Messier object has a position
The catalog SHALL provide right ascension and declination for all 110 Messier objects. An object above the horizon SHALL appear in the target lists on the device and in the web UI.

#### Scenario: Complete catalog
- **WHEN** the catalog has been loaded
- **THEN** M1 to M110 all have finite coordinates

#### Scenario: Choosing the Pleiades
- **WHEN** the Pleiades are above the horizon and the user opens the deep-sky target list
- **THEN** they are listed, and choosing them sets a cluster target at RA 56.75°, Dec +24.12°
