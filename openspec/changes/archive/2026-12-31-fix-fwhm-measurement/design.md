# Design

## Context

`calculate_fwhm_radial` averages the rows of an 80 px crop and compares the averages with half the star's peak. A star a few pixels wide never gets there, so the result is 0. `_limit_values` keeps the first 100 values and readers show the last of those. `calculate_fwhm_linear` is unused.

## Goals / Non-Goals

**Goals:** one correct measurement for all three displays.

**Non-Goals:** using the median star width of the out-of-focus warning. That needs three stars, while strong defocus often leaves only one visible, which is when the number matters most.

## Decisions

**1. Width from area.** Subtract the large-scale sky brightness (a median over a wide window), so that glow near the horizon is not taken for a star. Smooth the frame as `find_brightest` already does, take the connected pixels around the brightest one that are above half its height, and use the diameter of a circle with that area. The Focus screen picks its picture with the same function, so number and picture belong together. Alternative: a Gaussian fit fails on the discs and rings of defocused stars.

**2. Whole frame, not a crop,** so that widths above 80 px are measured too.

**3. A star has to stand out** by 7 times the noise (pure noise reaches 5 somewhere in a frame) and at least 3 levels above the sky. Otherwise the current value is `None`. History and best value only contain real measurements.

**4. Keep the newest 100 values.** Both old methods are removed.

## Risks / Trade-offs

- [Smoothing makes the sharpest stars read about 1 px wide of the truth] → Only the comparison matters for focusing.
- [Trees or other foreground can be brighter than strongly blurred stars] → The Focus screen shows what is measured.
- [Very wide discs read up to 10 % too small, as part of them counts as sky] → Irrelevant for finding the sharpest point.
- [With the Moon in the frame its size is measured] → The Focus screen shows the Moon too, so the cause is visible.
