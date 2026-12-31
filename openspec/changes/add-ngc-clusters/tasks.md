# Tasks

## 1. Catalog

- [ ] 1.1 Add the cluster list (design 1); verify with tests that numbers are unique, none is a Messier object, all values are in range, and names fit a list entry in both fonts
- [ ] 1.2 Collect Messier objects and NGC clusters in one deep-sky table and use it for the target list and for looking up the kind (design 2); verify with tests that all 110 Messier objects are still listed with the same values, that the magnitude limit and horizon apply to NGC clusters, and that bright stars are unchanged
- [ ] 1.3 Show NGC clusters on the star map; verify with a test for the search by coordinates and by viewing the rendered map around the Double Cluster and the Owl Cluster

## 2. Selecting

- [ ] 2.1 Verify the whole way with tests: choose the Owl Cluster and both halves of the Double Cluster with the device's buttons and in the web UI, search for "owl", "ngc 457" and "double", and check position, kind, magnitude and the Cluster profile on the Imaging screen
- [ ] 2.2 Simulate imaging of the Owl Cluster and one half of the Double Cluster with real star positions; verify that stacking runs and that no single star is taken for the cluster while the telescope moves

## 3. Documentation

- [ ] 3.1 Describe the NGC clusters in `build/SETUP.md`: the magnitude limit needed for the Owl Cluster, what fits the imaging camera, and Ruchbah for focusing; verify the button steps in the simulator

## 4. Integration

- [ ] 4.1 Run the full `pytest` suite, including the tetra3 tests, and verify that it passes
- [ ] 4.2 On the sky, select the Owl Cluster and both halves of the Double Cluster; verify that the directions lead to them
