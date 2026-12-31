# Proposal

## Why

The deep-sky list holds only the 110 Messier objects. Well-known clusters outside it, above all the Double Cluster (NGC 869 and NGC 884) and the Owl Cluster (NGC 457), can't be selected as targets.

## What Changes

- 28 bright NGC star clusters are added to the deep-sky target list on the device and in the web UI, among them the Double Cluster and the Owl Cluster.
- They are named with number and common name, such as "NGC 457 Owl Cluster", so that both can be searched for in the web UI.
- The Double Cluster is two targets, one per cluster. They are 29' apart, while the imaging camera sees 16' x 9'.
- The device's menu entry "Messier" is renamed to "Deep Sky".
- They behave like the Messier clusters: Cluster profile, stacking, and a marker on the star map.

Out of scope: NGC galaxies and nebulae, clusters south of declination -30°, NGC 1980 and other clusters that mostly show as a nebula, and a combined target between the two halves of the Double Cluster.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `target-catalog`: NGC clusters in addition to the Messier objects.

## Impact

- **Code**: `astronomy/catalog.py`, `astronomy/starfield.py`, `hardware/screens/target_list.py` and a new `astronomy/ngc_clusters.py`.
- **Docs**: `build/SETUP.md`.
- **Data**: positions and magnitudes from OpenNGC (CC-BY-SA-4.0), credited in the new file.
- No new dependencies or settings, no change to `data/tyc.fits` or the web API.
