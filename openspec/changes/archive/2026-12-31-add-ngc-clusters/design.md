# Design

## Context

Deep-sky objects are rows of `data/tyc.fits` whose `TYC` value starts with "M". `Catalog.get_dsos`, `get_bright_stars`, `build_targets` and `find_kind` all test for that letter, partly by scanning a million rows. The kind of object comes from a table in `catalog.py`. The device's list starts with a limit of magnitude 4, which left/right changes in steps of 0.5 up to 10.

## Goals / Non-Goals

**Goals:** the Double Cluster, the Owl Cluster and other clusters worth looking at, without a much longer list to scroll through.

**Non-Goals:** the full NGC. It has about 90 clusters down to magnitude 7 alone, many of them hard to tell from the star field around them.

## Decisions

**1. A selected list in the code.** `astronomy/ngc_clusters.py` holds number, name, position and magnitude. Alternative: rows in `tyc.fits` would add 94 MB to the repository for 28 lines. Alternative: `pyongc` as a dependency brings 13,000 objects for the same 28 lines.

| Cluster | RA | Dec | Mag | Size |
|---|---|---|---|---|
| NGC 129 | 7.492 | 60.211 | 6.5 | 5' |
| NGC 225 | 10.902 | 61.767 | 7.0 | 4' |
| **NGC 457 Owl Cluster** | 19.886 | 58.291 | 6.4 | 8' |
| NGC 663 | 26.567 | 61.218 | 7.1 | 6' |
| NGC 752 | 29.395 | 37.833 | 5.7 | 39' |
| **NGC 869 Double Cluster** | 34.744 | 57.117 | 3.7 | 14' |
| **NGC 884 Double Cluster** | 35.634 | 57.144 | 3.8 | 11' |
| NGC 1502 Kemble | 61.955 | 62.332 | 6.9 | 10' |
| NGC 1528 | 63.829 | 51.211 | 6.4 | 10' |
| NGC 1647 | 71.482 | 19.095 | 6.4 | 27' |
| NGC 1981 | 83.790 | -4.425 | 4.2 | 9' |
| NGC 2169 37 Cluster | 92.101 | 13.965 | 5.9 | 7' |
| NGC 2232 | 97.005 | -4.847 | 3.9 | 10' |
| NGC 2244 Rosette | 97.981 | 4.943 | 4.8 | 9' |
| NGC 2264 Xmas Tree | 100.243 | 9.895 | 3.9 | 11' |
| NGC 2281 | 102.074 | 41.079 | 5.4 | 11' |
| NGC 2301 Great Bird | 102.939 | 0.459 | 6.0 | 10' |
| NGC 2362 Tau CMa | 109.673 | -24.954 | 4.1 | 7' |
| NGC 2539 | 122.654 | -12.821 | 6.5 | 12' |
| NGC 6633 | 276.813 | 6.508 | 4.6 | 12' |
| NGC 6709 | 282.829 | 10.319 | 6.7 | 9' |
| NGC 6811 | 294.325 | 46.389 | 6.8 | 7' |
| NGC 6819 Fox Head | 295.325 | 40.187 | 7.3 | 7' |
| NGC 6871 | 301.498 | 35.777 | 5.2 | 9' |
| NGC 6940 | 308.611 | 28.283 | 6.3 | 11' |
| NGC 7160 | 328.418 | 62.603 | 6.1 | 4' |
| NGC 7243 | 333.786 | 49.898 | 6.4 | 15' |
| NGC 7789 Rose | 359.350 | 56.708 | 6.7 | 14' |

**2. One small deep-sky table.** At load the catalog collects the Messier rows and the NGC clusters into one table of 138 rows. `get_dsos` and `find_kind` use it, and `search_by_coordinate` adds the NGC clusters in view. The NGC clusters are not appended to the star table: copying a million rows costs time and memory on the Pi. This also makes opening the deep-sky list faster, as it no longer scans the star table.

**3. Two targets for the Double Cluster.** The point between the halves would show almost empty sky in the imaging camera. In an eyepiece with a field of 50' (25 mm, 1200 mm), centering one half shows part of the other as well.

**4. Number before name.** The list is sorted by name, so the halves of the Double Cluster stay together, and the web search finds both number and name without a change to the API. The names above need at most 195 of the 200 pixels of a list entry, also in the wider of the two fonts.

**5. Only the number on the star map.** With full names, the labels of the Double Cluster's halves run into each other.

**6. The menu entry "Messier" becomes "Deep Sky",** as the web UI already calls it.

## Risks / Trade-offs

- [Magnitudes of large clusters differ between sources, e.g. 3.7 or 5.3 for NGC 869] → They only affect when the entry appears in the list.
- [Only the centre of the larger clusters fits the imaging camera] → `build/SETUP.md` says which ones fit: the Owl Cluster nearly does, the Double Cluster doesn't.
- [Clusters give no focus warning] → The guide suggests focusing on Ruchbah, which is near the Owl Cluster and on the way to the Double Cluster.
