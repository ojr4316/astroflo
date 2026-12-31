# Tasks

## 1. Finder camera

- [ ] 1.1 Replace the cap and field-blocked rules by one blocked rule (design 3); verify with tests for black, black with noise 2 ± 1 and 4 ± 2, `image.jpg`, all star images in `test_data/` including darker versions, and a solved dark frame

## 2. Imaging camera

- [ ] 2.1 Measure the target star's narrower width (design 5); verify with tests for sharp, poor air, trailed, disc and ring stars, and stars near the frame's edge
- [ ] 2.2 Publish imaging feedback from the controller: focus and blocked, with expiry (design 2, 4, 5); verify under the simulated sky with a sharp and a defocused star, a cap with a planet in the field, empty sky, a galaxy, Jupiter, and an object that appears again

## 3. Screens

- [ ] 3.1 Let the open screen choose the feedback (design 1); verify with tests that each screen shows the right camera's warning, also when changed from the web, and that an error in reading it hides the strip only
- [ ] 3.2 Update the Imaging screen's messages for black pictures and finder trouble (design 4, 6); verify with tests and by viewing the rendered screens that text and strip fit
- [ ] 3.3 Describe the warnings per camera and checking focus on a star in `build/SETUP.md`; verify the described steps in the simulator

## 4. Integration

- [ ] 4.1 Run the full `pytest` suite, including the tetra3 tests, and verify that it passes
- [ ] 4.2 On the Pi, cover each camera in turn and defocus each on a bright star; verify that the warning appears only on the matching screens and ends afterwards
