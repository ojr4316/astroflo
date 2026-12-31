import time
import os
import numpy as np
from utils import BASE_DIR, is_within_radius, radec_to_altaz
from astropy.table import Table
from skyfield.api import load_file
from astronomy.ngc_clusters import ngc_targets
from observation_context import Environment
from skyfield.positionlib import ICRF

catalog_file = os.path.normpath(os.path.join(BASE_DIR, 'data', 'tyc.fits'))
ephemeris_file = os.path.join(BASE_DIR, 'data', "de440s.bsp")
asteroids_file = os.path.join(BASE_DIR, 'data', "sb441-n16.bsp")
EPHEMERIS_HELP = "download from https://ssd.jpl.nasa.gov/ftp/eph/ into data/ (see build/SETUP.md)"
PLANET_NAMES = ["MERCURY", "VENUS", "MARS", "JUPITER", "SATURN", "URANUS", "NEPTUNE", "PLUTO", "SUN", "MOON"]

# Kinds of the 110 Messier objects (the star catalog has no type column)
_MESSIER = {
    "cluster": (2, 3, 4, 5, 9, 10, 12, 13, 14, 15, 19, 22, 28, 30, 53, 54, 55, 56, 62, 68, 69, 70, 71, 72, 75, 79, 80,
                92, 107,  # globular
                6, 7, 11, 18, 21, 23, 24, 25, 26, 29, 34, 35, 36, 37, 38, 39, 41, 44, 45, 46, 47, 48, 50, 52, 67, 73,
                93, 103),  # open clusters, star cloud (24) and asterism (73)
    "nebula": (1, 8, 16, 17, 20, 27, 42, 43, 57, 76, 78, 97),
    "galaxy": (31, 32, 33, 49, 51, 58, 59, 60, 61, 63, 64, 65, 66, 74, 77, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91,
               94, 95, 96, 98, 99, 100, 101, 102, 104, 105, 106, 108, 109, 110),
    "star": (40,),  # double star
}
# Positions (RA, Dec in degrees) that are empty in tyc.fits
MISSING_POSITIONS = {"M40": (185.55, 58.083), "M45": (56.75, 24.117), "M102": (226.623, 55.763)}  # M102: NGC 5866
MESSIER_KINDS = {f"M{n}": kind for kind, numbers in _MESSIER.items() for n in numbers}

def solar_kind(name: str) -> str:
    if name.upper() in ("MOON", "SUN"):  # discs larger than the imaging field
        return "moon"
    return "planet" if name.upper() in PLANET_NAMES else "star"

def kind_of_row(row) -> str:
    return MESSIER_KINDS.get(str(row['TYC']).strip(), "star")

def fill_missing_positions(stars):
    names = np.char.strip(stars['TYC'].astype(str))
    for name, (ra, dec) in MISSING_POSITIONS.items():
        for row in np.flatnonzero(names == name):
            if not (np.ma.is_masked(stars['RAdeg'][row]) or np.isnan(stars['RAdeg'][row])):
                continue
            stars['RAdeg'][row], stars['DEdeg'][row] = ra, dec

def alphabetical(targets):
    targets.sort(key=lambda x: str(x['Name']).upper() if x['Name'] is not None else 'ZZZZZ')
    return targets

def clean(n) -> str:
    if isinstance(n, list):
        if len(n) > 0:
            n = n[0]
        else:
            return ''
        
    if n is np.ma.masked:
        return ''
    n = str(n)
    n = n.strip()
    n = n[0].upper() + n[1:]
    return n.lower()

def get_planet_magnitude(planet_name):
    magnitudes = {
        'MERCURY': 0.0,
        'VENUS': -4.0,
        'MARS': 0.5,
        'JUPITER': -2.5,
        'SATURN': 0.5,
        'URANUS': 5.5,
        'NEPTUNE': 8.0,
        'PLUTO': 14.0,
        'SUN': -26.8,
        'MOON': -12.6
    }
    return magnitudes.get(planet_name, 7.0)

def load_stars():
    try:
        print("Loading Tycho catalog...", end=' ')
        start = time.time()
        stars = Table.read(catalog_file)
        fill_missing_positions(stars)
        print(f"Done in {time.time() - start:.2f} seconds")
        return stars
    except Exception as e:
        print(f"Error loading stars catalog: {e}")
        return []

def load_kernel(path: str, feature: str):
    """ Load a local SPICE kernel; never downloads. Missing file disables `feature`. """
    if not os.path.exists(path):
        print(f"Ephemeris file {path} not found: {feature} disabled ({EPHEMERIS_HELP})")
        return None
    try:
        return load_file(path)
    except Exception as e:
        print(f"Could not load ephemeris {path} ({e}): {feature} disabled")
        return None


class Catalog:

    def __init__(self, env: Environment):
        self.env = env
        
        self.load()
        self.setup()
    
    def load(self):
        self.stars: Table = load_stars()
        self.planets = load_kernel(ephemeris_file, "planet targets and solar-system objects")
        self.asteroids = load_kernel(asteroids_file, "asteroid targets") if self.planets is not None else None

    @property
    def has_ephemeris(self) -> bool:
        return self.planets is not None

    def setup(self):
        self.earth = self.planets["EARTH"] if self.has_ephemeris else None
        self.topocentric = (self.earth + self.env.skyfield_location) if self.has_ephemeris else None
        self.planet_cache = {}
        self.cache_time = None
        messier = np.char.startswith(self.stars['TYC'].astype(str), 'M') if len(self.stars) > 0 else []
        self.messier = self.stars[messier] if len(messier) > 0 else []    # searching a million rows takes a while: do it once
        self.ngc_clusters = ngc_targets()
        self.dso_kinds = {t['Name'].lower(): t['kind'] for t in self.ngc_clusters}
        for row in self.messier:
            for alias in (row['TYC'], row['Name']):
                self.dso_kinds[str(alias).strip().lower()] = kind_of_row(row)
        self.cache_duration = 3

    def search_by_name(self, n: str, clean: bool = True): # only for dsos
        if clean:
            n = clean(n)
        name_col = self.stars['Name'].filled('')
        name_strings = np.array([clean(n) for n in name_col])

        results = self.stars[name_strings == n]
        return results

    def search_by_coordinate(self, ra: float, dec: float, radius: float = 0.05, mag_limit: float = 13): # FOV in degrees
        within_radius = is_within_radius(ra, dec, self.stars['RAdeg'], self.stars['DEdeg'], radius)
        star_results = self.stars[within_radius]
        star_results = star_results[star_results['Vmag'] <= mag_limit]

        planets_in_fov = self.get_planets_in_fov(ra, dec, radius)
        clusters = [t for t in self.ngc_clusters if t['Vmag'] <= mag_limit
                    and is_within_radius(ra, dec, t['RAdeg'], t['DEdeg'], radius)]
        return self.build_targets(star_results, clusters + planets_in_fov)
    
    def build_targets(self, stars, ephem):
        combined = []
        for star in stars:
            is_planet = False
            if star['TYC'] is not None and str(star['TYC'])[0] == 'M':
                is_planet = True # DSOs
            name = str(star['Name'])
            if len(str(name).replace("-", "")) == 0:
                name = str(star['TYC'])
            combined.append({
                'Name': name,
                'RAdeg': star['RAdeg'],
                'DEdeg': star['DEdeg'],
                'Vmag': star['Vmag'],
                'is_planet': is_planet,
                'kind': kind_of_row(star)
            })
            
        for planet in ephem:
            combined.append(planet)
        return combined

    def here(self):
        return self.topocentric.at(self.env.time)

    def get_planet(self, planet_name: str):
        planet_name = planet_name.upper()
        if f'{planet_name} BARYCENTER' in self.planets:
            return self.planets[f'{planet_name} BARYCENTER']
        return self.planets[planet_name]
    
    def get_current_positions(self):
        positions = {}
        if not self.has_ephemeris:
            return positions

        for planet_name in PLANET_NAMES:
            position = self.get_current_position(planet_name)
            if position:
                positions[planet_name] = position

        for target_id in (self.asteroids.names() if self.asteroids is not None else []):
            if target_id == 10: 
                continue # Skip Sun!
            asteroid_position = self.get_current_position_asteroid(target_id)
            if asteroid_position:
                positions[asteroid_position['Name']] = asteroid_position
        
        return positions
    
    def get_current_position(self, planet_name: str):
        if not self.has_ephemeris:
            return None
        try:
            planet = self.get_planet(planet_name)
            # Not .apparent(): aberration (20") moves the stars used for solving just the same
            ra, dec, dist = self.here().observe(planet).radec()
            
            return {
                'Name': planet_name,
                'RAdeg': ra.degrees,
                'DEdeg': dec.degrees,
                'Vmag': get_planet_magnitude(planet_name),
                'is_planet': True,
                'kind': solar_kind(planet_name),
                'moving': True
            }
        except KeyError:
            print("failed to load ", planet_name)
                
        return {}
    
    def current_solar_position(self, name: str):
        """ Current position of a target from get_solar_system(), or None """
        if not self.has_ephemeris or not name:
            return None
        if name.upper() in PLANET_NAMES:
            return self.get_current_position(name.upper()) or None
        if self.asteroids is None:
            return None
        for target_id, asteroid in self.asteroids.names().items():
            if asteroid and clean(asteroid) == name:
                return self.get_current_position_asteroid(target_id)
        return None

    def find_kind(self, name: str):
        """ (kind, moving) for a target name, as when chosen on the device """
        key = (name or "").strip().lower()
        if key.upper() in PLANET_NAMES:
            return solar_kind(key), True
        if key in self.dso_kinds and key != "--":
            return self.dso_kinds[key], False
        if self.has_ephemeris and self.asteroids is not None:
            if any(n and clean(n) == key for n in self.asteroids.names().values()):
                return "star", True
        return "star", False

    def get_current_position_asteroid(self, target_id):
        if target_id not in self.asteroids.names():
            return None
        
        name = self.asteroids.names()[target_id]
        if name is None or clean(name) == '':
            return None
        
        try:
            obs_pos = self.here().position.km
            sun_pos = self.planets['SUN'].at(self.env.time).position.km
            asteroid_pos = self.asteroids[target_id].at(self.env.time).position.km

            pos = sun_pos + (asteroid_pos - obs_pos)

            geocentric = ICRF(pos, center=self.topocentric.center, t=self.env.time)
            ra, dec, dist = geocentric.radec()

            return {
                'Name': clean(name),
                'RAdeg': ra.degrees,
                'DEdeg': dec.degrees,
                'Vmag': 7.0,
                'is_planet': False,
                'kind': "star",
                'moving': True
            }
        except Exception as e:
            print(f"Error processing asteroid {name} ({target_id}): {e}")
        
        return None

    def get_planets_in_fov(self, ra, dec, radius):
        current_time = time.time()
        
        # Check planet cache
        if (self.cache_time is None or 
            current_time - self.cache_time > self.cache_duration or
            not self.planet_cache):

            self.planet_cache = self.get_current_positions()
            self.cache_time = current_time

        # Filter planets within FOV
        planets_in_fov = []
        
        for planet_name, planet_data in self.planet_cache.items():
            if is_within_radius(ra, dec, planet_data['RAdeg'], planet_data['DEdeg'], radius):
                planets_in_fov.append(planet_data)
        
        return planets_in_fov

    def get_bright_stars(self, mag_limit=6):
        tycho = self.stars
        stars = tycho[(tycho['Vmag'] <= mag_limit) & (tycho['Name'].filled('') != '') & ~(np.char.startswith(tycho['TYC'].astype(str), 'M'))]
        targets = self.build_targets(stars, [])
        ra_values = [target['RAdeg'] for target in targets]
        dec_values = [target['DEdeg'] for target in targets]
        alts, azs = radec_to_altaz(ra_values, dec_values, self.env.astropy_time(), self.env.astropy_location)

        mask = alts > self.env.min_visible_altitude
        targets = [targets[i] for i in range(len(targets)) if mask[i]]

        return alphabetical(targets)
    
    def get_dsos(self, mag_limit=15):
        dsos = self.messier[self.messier['Vmag'] <= mag_limit] if len(self.messier) > 0 else []
        targets = self.build_targets(dsos, [dict(t) for t in self.ngc_clusters if t['Vmag'] <= mag_limit])
        if not targets:
            return []
        ra_values = [target['RAdeg'] for target in targets]
        dec_values = [target['DEdeg'] for target in targets]
        alts, azs = radec_to_altaz(ra_values, dec_values, self.env.astropy_time(), self.env.astropy_location)
        mask = alts > self.env.min_visible_altitude
        targets = [targets[i] for i in range(len(targets)) if mask[i]]

        return alphabetical(targets)

    def get_solar_system(self):
        positions_dict = self.get_current_positions()
        
        # Convert dictionary to list of dictionaries
        if isinstance(positions_dict, dict):
            targets_list = []
            for name, data in positions_dict.items():
                planet_dict = {
                    'Name': name,
                    'RAdeg': data['RAdeg'],
                    'DEdeg': data['DEdeg'],
                    'Vmag': data.get('Vmag', 5.0),  # Default magnitude if not provided
                    'is_planet': True,
                    'kind': data.get('kind', "planet"),
                    'moving': True
                }
                targets_list.append(planet_dict)
        else:
            targets_list = positions_dict  # Already a list
        
        targets = self.build_targets([], targets_list)

        ra_values = [target['RAdeg'] for target in targets]
        dec_values = [target['DEdeg'] for target in targets]
        alts, azs = radec_to_altaz(ra_values, dec_values, self.env.astropy_time(), self.env.astropy_location)

        mask = alts > self.env.min_visible_altitude
        targets = [targets[i] for i in range(len(targets)) if mask[i]]

        return alphabetical(targets)