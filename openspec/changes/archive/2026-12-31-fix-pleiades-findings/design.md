# Design

## Context

The findings come from about 250 simulated runs with the real star positions, 1200 mm focal length and a light-polluted sky. Star brightness follows the existing simulator's scale; "dimmed" below means 30 % of it.

- `data/tyc.fits` has rows for M45, M40 and M102 with empty coordinates. `ra_to_deg` in `build/catalog.ipynb` returns NaN when the source has none, and `Catalog.get_dsos` then drops them as below the horizon. The other 107 agree with the former `messier.csv`.
- `guidance.is_target` accepts any extended detection for clusters and galaxies. Trails and defocus make a single star extended. While the telescope moves, the prediction lags, so the distance limit of 6' doesn't catch it.
- `detect` works per 1/8-size pixel and needs 5 times the noise. A disc of 60" spreads a star over some 180 of these pixels.
- `bright_target` knows the kind of target only, and `TargetState` has no magnitude.

## Goals / Non-Goals

**Goals:** fix the four findings without changing how sharp, bright targets behave.

**Non-Goals:** making faint stars visible.

## Decisions

**1. Fill in the coordinates when the catalog is loaded.** A small table with M45 (56.75, 24.117), M40 (185.55, 58.083) and M102 (226.623, 55.763) replaces empty values only. Alternative: a corrected `tyc.fits` adds another 94 MB to the repository for three rows. M102 is taken as NGC 5866, whose position the former list used too.

**2. Clusters and galaxies: still and within 2'.** With a calibrated camera, `is_target` additionally requires that the last solve showed no movement (`pointing.fix.speed` is 0) and that the object is within 2' of the prediction. The prediction is good to about 10" then, so little is lost by not measuring. In a prototype with the Pleiades as target, single stars were taken for the cluster in 50 of 144 frames before and in none after. Without calibration nothing changes, as the position isn't used for directions there. Alternative: telling a defocused star from a compact cluster by shape is unreliable.

**3. A second, softer look for defocused stars.** Only when a star of magnitude 4 or brighter is the target, is predicted in the field and the normal detection finds nothing or its width can't be measured: smooth the reduced picture (Gaussian, 2 binned pixels), look for one object of at least 6 times the noise near the prediction, and measure its narrower width at half height. Above 30" it counts as a wide frame, and three in a row give "Out of focus". The limit is above the 20" that a sharp star measures after smoothing. An object touching the frame's edge is ignored. The result is used for warnings only, never for directions or exposure.

| Ring | Alcyone | Alcyone dimmed | Contrast needed: 6 |
|---|---|---|---|
| 45" | 46" measured | 44" | 63 – 84 / 10 – 22 |
| 60" | 60" | 56" | 39 – 53 / 6 – 10 |
| 90" | 85" | not reliable | 10 – 28 / 5 – 6 |
| 150" | not reliable | not found | 5 – 6 / – |
| Empty sky, three brightnesses | nothing, except spots at the edge | | |

**4. Blocked needs a target of magnitude 4 or brighter.** `TargetState` gets an optional magnitude, set from the catalog on the device, in the web UI and at start. In the simulation a sharp star was found up to magnitude 7, or about 5.7 dimmed. The limit leaves room for haze and slight defocus. The Moon and the planets out to Saturn pass, Uranus and beyond don't. A target entered by coordinates has no magnitude and counts as faint. For faint stars and planets the message is "Not seen: may be too faint".

**5. A wide disc ends "Blocked".** If the softer look finds something, the picture isn't black.

## Risks / Trade-offs

- [Magnitude limit and contrast come from the simulator's scale] → Both are single constants, checked on the sky (task 5.2).
- [A cap on with a faint star selected gives no warning] → The message still says that nothing is seen, and `build/SETUP.md` recommends a bright star for checks.
- [A disc above about 90" can still show as blocked] → The guide names strong defocus as a possible cause, as today.
- [Uneven light pollution could look like a wide disc] → The smooth background is removed before; tests cover gradients.
- [The softer look costs time per frame on the Pi] → It works on the 240×135 picture and runs only when a bright star isn't found or measured.
