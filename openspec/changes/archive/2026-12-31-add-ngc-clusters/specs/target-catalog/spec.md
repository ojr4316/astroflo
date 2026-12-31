# Spec Delta

## ADDED Requirements

### Requirement: Bright NGC clusters can be selected
The deep-sky target lists on the device and in the web UI SHALL contain bright NGC star clusters besides the Messier objects, including NGC 457, NGC 869 and NGC 884. As with other targets, only those above the horizon and within the chosen magnitude limit SHALL be listed. Choosing one SHALL set a cluster target. The device's menu entry for this list SHALL be called "Deep Sky".

#### Scenario: Owl Cluster on the device
- **WHEN** the Owl Cluster is up, and the user opens the deep-sky list and raises the magnitude limit to 6.5
- **THEN** "NGC 457 Owl Cluster" is listed, and choosing it sets a cluster target at RA 19.89°, Dec +58.29°

#### Scenario: Both halves of the Double Cluster
- **WHEN** the Double Cluster is up and the user opens the deep-sky list with the limit at magnitude 4
- **THEN** "NGC 869 Double Cluster" and "NGC 884 Double Cluster" are listed next to each other as separate targets

#### Scenario: Faint limit
- **WHEN** the magnitude limit is 4
- **THEN** the Owl Cluster (magnitude 6.4) is not listed

### Requirement: NGC clusters can be found by number and name
Clusters with a common name SHALL be named with their NGC number followed by that name. Names SHALL fit a list entry on the device's screen.

#### Scenario: Search in the web UI
- **WHEN** the user searches the deep-sky list for "owl", "ngc 457" or "double"
- **THEN** the matching clusters are listed

### Requirement: NGC clusters on the star map
NGC clusters SHALL be drawn on the star map with the same marker as Messier objects, labelled with their NGC number.

#### Scenario: Pointing between the two halves
- **WHEN** the star map shows the area around RA 35.2°, Dec +57.1° with both halves in view
- **THEN** both are marked, and the labels "NGC 869" and "NGC 884" don't overlap
