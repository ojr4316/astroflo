# Tasks

## 1. Use the solve result

- [ ] 1.1 Let `classify` take the solve outcome and skip rules that a solve disproves (design 2, 3); verify with tests for solved, failed and unknown frames: dark sky with sharp stars, cap on, field blocked and over-exposed
- [ ] 1.2 Queue frames for measurement before the solve and for classification after it (design 1), with the fake solver reporting unknown; verify with solver pipeline tests that a solved frame clears a warning, that measurements arrive while a slow solve runs, and that a black frame with the fake solver gives `cap_on`

## 2. Judge focus by star size

- [ ] 2.1 Add the `StarWidth` metric and remove `Sharpness` (design 4); verify with tests that sharp test images stay below 6 px with darker sky, shorter exposure and noise, and that a frame with fewer than three stars gives 0
- [ ] 2.2 Base `BlurRule` on `StarWidth` and replace the defocused images in `tests/test_image_feedback.py` with blurred star fields; verify that unsolved frames blurred with sigma 4 are `blurred`, and that `vega_focus.jpg`, `test.jpg`, `out_of_focus.jpg` (Moon and sharp stars) and a cloud-like glow are not
- [ ] 2.3 Verify with tetra3 that `vega_focus.jpg` with a sky 1, 2 and 4 levels darker and with half the exposure solves and gives `ok` through the whole pipeline

## 3. Integration

- [ ] 3.1 Run the full `pytest` suite, including the tetra3 tests, and verify that it passes
- [ ] 3.2 On the Pi under the sky, verify that no focus warning appears in five minutes of successful solving, and that defocusing until solves fail shows it. If it doesn't, save the frame and adjust the threshold
