import time
import threading
from typing import ClassVar
from dataclasses import field
from enum import IntEnum
import numpy as np
from dataclasses import dataclass
from skyfield.api import Time
from astropy.coordinates import EarthLocation
from utils import radec_to_altaz, BASE_DIR
from skyfield.api import wgs84, load
import astropy.units as u
import os
from PIL import Image
from astronomy.stellarium import StellariumConnection
from capture.pointing import Calibration, SkyPointing, finder_pixel
from astropy.time import Time as AstropyTime

# File Locations
offset_file = os.path.join(BASE_DIR, "offset.npy")
coordinate_log = os.path.join(BASE_DIR, "coord_log.txt")

# Observation Location
rochesterLat = 43.1566
rochesterLong = -77.6088
rochesterElevation = 150

@dataclass
class CameraState:
    enabled: bool = False
    exposure: float = 600_000 # microseconds, in use by the camera
    gain: float = 16.0
    latest_image: Image = None
    fake_image_test: bool = False
    _requested: tuple = None    # (exposure, gain) last asked for
    _pending: bool = False      # not taken by the capture thread yet
    _configuring: bool = False
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @property
    def requested(self) -> tuple:
        """ (exposure, gain) last asked for: what the user interfaces show """
        return self._requested or (self.exposure, self.gain)

    @property
    def applying(self) -> bool:
        return self._pending or self._configuring

    def request(self, exposure: float, gain: float):
        """ Ask for new values. The capture thread applies the newest ones before its next frame. """
        with self._lock:
            if self._requested != (exposure, gain):
                self._requested = (exposure, gain)
                self._pending = True

    def take_request(self):
        """ For the capture thread: the values to configure or None. Call request_done() afterwards. """
        with self._lock:
            if not self._pending:
                return None
            self._pending, self._configuring = False, True
            return self._requested

    def request_done(self):
        self._configuring = False

@dataclass
class ImagingState:
    """Shared state for the SV105 imaging camera. Written by the imaging controller, read by the UI."""
    connected: bool = False
    auto_enabled: bool = False
    exposure_us: float = 0.0
    gain: float = 0.0
    limits: object = None          # ImagingLimits of the connected camera
    target_in_field: bool = False
    frames_saved: int = 0
    last_result: str = ""        # e.g. "Saved", "Failed"
    last_result_time: float = 0.0
    manual_requested: threading.Event = field(default_factory=threading.Event)

    live_view: bool = False        # the Imaging screen is open: keep taking frames
    profile: str = "star"          # active capture profile (capture/profiles.py)
    # User choices; None = automatic. Reset by the controller when another target is selected.
    profile_override: str = None
    exposure_override: float = None
    gain_override: float = None
    stack_override: bool = None

    calibration: Calibration = None        # None: not calibrated
    calibration_requested: threading.Event = field(default_factory=threading.Event)
    calibrating: bool = False
    message: str = ""                      # calibration progress and results
    message_time: float = 0.0

    preview: object = None                 # latest capture.preview.Preview
    detection: object = None               # latest capture.detect.Detection of the target, if any
    last_seen: float = 0.0                 # when anything was last visible in the live view
    live_since: float = 0.0                # when the live view started for this target
    captured: object = None                # latest manually captured picture (capture.preview.Preview)

    black: bool = False                    # nothing at all in the latest live picture
    _feedback: tuple = (None, 0.0)         # (feedback.image_feedback.FeedbackResult, time)
    feedback_max_age: ClassVar[float] = 5.0

    def set_feedback(self, result):
        self._feedback = (result, time.time())

    def get_feedback(self):
        """ Current warning about the imaging camera's picture (or OK); None if unknown or stale """
        result, stamp = self._feedback
        return result if time.time() - stamp <= self.feedback_max_age else None

    def set_message(self, message: str):
        self.message = message
        self.message_time = time.time()

    def clear_overrides(self):
        self.profile_override = self.exposure_override = self.gain_override = self.stack_override = None

    def set_result(self, result: str):
        self.last_result = result
        self.last_result_time = time.time()

@dataclass(frozen=True)
class NetworkStatus:
    """ The actual Wi-Fi connection """
    mode: str = ""       # "hotspot", "local" or "" (not connected)
    name: str = ""
    address: str = ""

class NetworkState:
    """ Wi-Fi state shared by the network controller (writer) and the UI/web server (readers, requests) """

    def __init__(self):
        self.saved_mode = "unmanaged"   # config.NetworkSettings.mode
        self.actual = NetworkStatus()
        self.switching = False
        self.message = ""               # why the last switch failed or fell back
        self.unavailable = None         # why the network can't be controlled
        self.web_port = None            # None: web UI not running
        self._pending = None
        self._lock = threading.Lock()
        self._wake = threading.Event()

    def request(self, mode: str, if_idle: bool = False) -> bool:
        """ Ask the controller for a mode. The latest request wins; `if_idle` refuses during a switch. """
        with self._lock:
            if if_idle and self.switching:
                return False
            self.saved_mode = mode
            self.switching = True
            self._pending = mode
            self._wake.set()
            return True

    def wait_request(self, timeout: float):
        """ Controller: the next requested mode, or None """
        self._wake.wait(timeout)
        with self._lock:
            self._wake.clear()
            mode, self._pending = self._pending, None
            return mode

    def finish_switch(self):
        """ Controller: a switch ended (stays `switching` if another request is waiting) """
        with self._lock:
            self.switching = self._pending is not None

    def wake(self):
        self._wake.set()

class TelescopeState:
    stel: StellariumConnection = StellariumConnection()

    def __init__(self):
        self.pointing = SkyPointing()
        self.logging = False

    @property
    def position(self):
        """ Current (ra, dec), following the sky between solves; None before the first solve """
        return self.pointing.at(time.time())

    @position.setter
    def position(self, coordinates):
        if coordinates is None:
            self.pointing.fix = None
        else:
            self.pointing.set(coordinates[0], coordinates[1], self.roll)

    @property
    def roll(self) -> float:
        fix = self.pointing.fix
        return 0.0 if fix is None else fix.roll

    def is_solved(self):
        return self.position is not None

    def solve_result(self, coordinates: tuple, roll: float = 0.0, t: float = None):
        """ t: when the solved image was exposed (default: now) """
        self.pointing.add_solve(coordinates[0], coordinates[1], roll, time.time() if t is None else t)
        self._log_coordinates()
        self.stel.update_position(coordinates[0], coordinates[1])

    def _log_coordinates(self):
        if self.logging and self.position is not None:
            with open(coordinate_log, "a", encoding="utf-8") as f:
                log = f"{time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime())} - {self.position}\n"
                f.write(log)

@dataclass
class TelescopeOptics:
    focal_length: float = 1200.0 # All measured in mm
    aperture: float = 200.0
    eyepiece: float = 25.0
    eyepiece_fov: float = 40.0 # Apparent field of view in degrees of eyepiece
    zoom: float = 1.0 # Represent zoom eyepiece or Barlow lens

    def magnification(self):
        return self.focal_length / self.eyepiece # https://skyandtelescope.org/observing/stargazers-corner/simple-formulas-for-the-telescope-owner/
    
    def get_limiting_magnitude(self):
         # https://www.rocketmime.com/astronomy/Telescope/MagnitudeGain.html
        limiting_magnitude = (2 + 5 * np.log10(self.aperture))
        light_pollution_offset = 1 # TODO: Make this more dynamic or remove. But currently is too generous
        return limiting_magnitude - light_pollution_offset - (self.zoom/3)
    
    def field_radius(self):
        fov = self.eyepiece_fov / self.magnification()
        return (fov / 2) * self.zoom

def load_target_pixel():
    if os.path.exists(offset_file):
        offsets = np.load(offset_file)
        return offsets
    return None

@dataclass
class SolverState:
    fov: float = 21.0
    target_pixel: ClassVar[tuple] = load_target_pixel()
    last_solved: float = 0.0  # exposure time of the last successfully solved image
    
    def save_offset(self, offset):
        self.target_pixel = offset
        np.save(offset_file, offset)


class CatalogType(IntEnum):
    STARS = 0
    DSOS = 1
    SOLAR = 2

@dataclass
class TargetState:
    name: str = ""
    ra: float = None
    dec: float = None
    catalog_filter: CatalogType = CatalogType.STARS
    kind: str = "star"      # moon, planet, star, cluster, galaxy or nebula
    mag: float = None       # None: unknown
    moving: bool = False    # solar-system object: position changes (see refresh)
    revision: int = 0       # changes when a different target is selected

    def has_target(self):
        return self.ra is not None and self.dec is not None

    def set_target(self, ra: float, dec: float, name: str = None, kind: str = None, moving: bool = False,
                   mag: float = None):
        same = name == self.name and (moving or (ra, dec) == (self.ra, self.dec))
        self.ra = ra
        self.dec = dec
        self.name = name
        self.kind = kind or "star"
        self.moving = bool(moving)
        known = mag is not None and not np.ma.is_masked(mag) and np.isfinite(mag)
        self.mag = float(mag) if known else None
        if not same:
            self.revision += 1

    def refresh(self, catalog):
        """ Follow a solar-system target; keeps the position if the catalog has none """
        name, revision = self.name, self.revision
        if not self.moving or not self.has_target():
            return
        current = catalog.current_solar_position(name)
        if current and revision == self.revision:
            self.ra, self.dec = current["RAdeg"], current["DEdeg"]


@dataclass
class Environment:
    timescale = load.timescale()
    min_visible_altitude: float = 20.0
    astropy_location = EarthLocation(lat=rochesterLat*u.deg, lon=rochesterLong*u.deg, height=rochesterElevation*u.m)
    skyfield_location = wgs84.latlon(rochesterLat, rochesterLong, rochesterElevation)

    @property
    def time(self) -> Time:
        """ The current time. Kept for a second, as skyfield caches slow calculations per Time object. """
        now = time.time()
        cached = getattr(self, "_time", None)
        if cached is None or not 0 <= now - cached[0] < 1:
            cached = self._time = (now, self.timescale.now())
        return cached[1]

    def astropy_time(self):
        return AstropyTime(self.time.tt, format='jd', scale='tt')
    
    def set_location(self, lat: float, lon: float, elevation: float):
        self.astropy_location = EarthLocation(lat=lat*u.deg, lon=lon*u.deg, height=elevation*u.m)
        self.skyfield_location = wgs84.latlon(lat, lon, elevation)

    def is_target_visible(self, ra: float, dec: float):
        alt, az = radec_to_altaz(ra, dec, self.astropy_time(), self.astropy_location)
        return alt > self.min_visible_altitude

class ObservationContext:
    def __init__(self):
        self.environment = Environment()
        self.camera_state = CameraState()
        self.imaging_state = ImagingState()
        self.telescope_state = TelescopeState()
        self.telescope_optics = TelescopeOptics()
        self.solver_state = SolverState()
        self.target_state = TargetState()
        self.network_state = NetworkState()
        self.lock = threading.RLock() # Guards writes coming from the web server

    def apply_settings(self, settings):
        """ Push a config.Settings into the live state objects """
        with self.lock:
            o = settings.optics
            self.telescope_optics.focal_length = o.focal_length
            self.telescope_optics.aperture = o.aperture
            self.telescope_optics.eyepiece = o.eyepiece
            self.telescope_optics.eyepiece_fov = o.eyepiece_fov
            self.telescope_optics.zoom = o.zoom

            self.camera_state.request(settings.finder_camera.exposure_us, settings.finder_camera.gain)
            self.camera_state.fake_image_test = settings.finder_camera.fake_image_test
            self.solver_state.fov = settings.solver.fov
            self.telescope_state.logging = settings.integrations.coordinate_logging
            self.telescope_state.pointing.drift = settings.integrations.sky_drift

            guide = settings.imaging_guide
            self.imaging_state.calibration = Calibration(
                guide.offset_x, guide.offset_y, guide.rotation, guide.mirrored, guide.finder_pixel
            ) if guide.calibrated_at else None

            loc = settings.location
            self.environment.set_location(loc.latitude, loc.longitude, loc.elevation)
            self.environment.min_visible_altitude = loc.min_visible_altitude