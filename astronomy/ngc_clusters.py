"""
Bright star clusters outside the Messier catalog.

Positions (J2000, degrees) and magnitudes: OpenNGC by Mattia Verga, https://github.com/mattiaverga/OpenNGC,
licensed under CC-BY-SA-4.0 (https://creativecommons.org/licenses/by-sa/4.0/); selected, rounded and some names shortened.
"""

# NGC number, common name, RA, Dec, magnitude
NGC_CLUSTERS = (
    (129, "", 7.492, 60.211, 6.5),
    (225, "", 10.902, 61.767, 7.0),
    (457, "Owl Cluster", 19.886, 58.291, 6.4),
    (663, "", 26.567, 61.218, 7.1),
    (752, "", 29.395, 37.833, 5.7),
    (869, "Double Cluster", 34.744, 57.117, 3.7),
    (884, "Double Cluster", 35.634, 57.144, 3.8),
    (1502, "Kemble", 61.955, 62.332, 6.9),
    (1528, "", 63.829, 51.211, 6.4),
    (1647, "", 71.482, 19.095, 6.4),
    (1981, "", 83.790, -4.425, 4.2),
    (2169, "37 Cluster", 92.101, 13.965, 5.9),
    (2232, "", 97.005, -4.847, 3.9),
    (2244, "Rosette", 97.981, 4.943, 4.8),
    (2264, "Xmas Tree", 100.243, 9.895, 3.9),
    (2281, "", 102.074, 41.079, 5.4),
    (2301, "Great Bird", 102.939, 0.459, 6.0),
    (2362, "Tau CMa", 109.673, -24.954, 4.1),
    (2539, "", 122.654, -12.821, 6.5),
    (6633, "", 276.813, 6.508, 4.6),
    (6709, "", 282.829, 10.319, 6.7),
    (6811, "", 294.325, 46.389, 6.8),
    (6819, "Fox Head", 295.325, 40.187, 7.3),
    (6871, "", 301.498, 35.777, 5.2),
    (6940, "", 308.611, 28.283, 6.3),
    (7160, "", 328.418, 62.603, 6.1),
    (7243, "", 333.786, 49.898, 6.4),
    (7789, "Rose", 359.350, 56.708, 6.7),
)


def ngc_targets() -> list:
    """ Targets like those of Catalog.build_targets() """
    return [{'Name': f"NGC {number} {name}".strip(), 'RAdeg': ra, 'DEdeg': dec, 'Vmag': mag,
             'map_label': f"NGC {number}",             # the halves of the Double Cluster are too close for full names
             'is_planet': True, 'kind': "cluster"}    # is_planet: large marker on the star map, as for Messier objects
            for number, name, ra, dec, mag in NGC_CLUSTERS]
