# Tasks

## 1. Catalog

- [ ] 1.1 Fill in the three missing positions at load (design 1); verify with tests that all 110 Messier objects have finite coordinates, that the three match the values in the design, and that the Pleiades can be chosen on the device and in the web UI when above the horizon
- [ ] 1.2 Keep the target's magnitude in `TargetState` (design 4); verify with tests for a star, a planet and the Pleiades chosen on the device and in the web UI, for the target set at start, and for coordinates without a magnitude

## 2. Clusters and galaxies

- [ ] 2.1 Accept them only while still and within 2' (design 2); verify with real Pleiades star positions at 1' and 3' per second, sharp and defocused by 20" and 60", that no star is taken for the cluster, and that a galaxy is still recognised in the stack

## 3. Warnings

- [ ] 3.1 Add the softer look for defocused stars (design 3, 5); verify with rings of 45", 60" and 90" at the centre and near the edges, with sharp and trailed stars, empty sky, uneven light pollution and Jupiter
- [ ] 3.2 Limit "Blocked" to bright targets and add the message for faint ones (design 4); verify with stars of magnitude 3 and 8, Saturn, Neptune and coordinates, and that the message fits the screen

## 4. Documentation

- [ ] 4.1 Update the warnings table in `build/SETUP.md`, with the hint to choose a bright star such as Alcyone for focusing on the Pleiades; verify that the texts match the screens

## 5. Integration

- [ ] 5.1 Run the full `pytest` suite, including the tetra3 tests, and verify that it passes
- [ ] 5.2 On the sky, select the Pleiades and then Alcyone; verify that the arrow stays on the cluster while pushing, that defocusing Alcyone far shows "Out of focus", and that a faint star doesn't show "Blocked"
