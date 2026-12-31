""" The Pleiades in the imaging camera's small field: light pollution, defocus and movement """
import cv2
import numpy as np
import pytest

from capture.detect import reduce_frame, wide_star
from capture.guidance import advice, guidance
from capture.pointing import sensor_to_pixel
from capture.sim_sky import SimulatedTelescope
from tests.imaging_sim import CAMERA, Rig
from utils import sky_offset

ARCSEC, WIDTH, HEIGHT = 0.49847, 1920, 1080
ALCYONE = (56.8711, 24.1052, "ALCYONE", "star")
CLUSTER = (56.75, 24.117, "Pleiades", "cluster")
STARS = ((56.8711, 24.1052, 2.88), (56.4566, 24.3679, 3.88), (56.5815, 23.9485, 4.17), (56.3020, 24.4674, 4.30),
         (56.4769, 24.5546, 5.77), (56.8376, 24.1164, 6.29), (56.8727, 24.2885, 6.83), (56.8517, 23.9148, 7.30),
         (56.6136, 24.2551, 7.38))
MAG_0_FLUX = 3000 * np.pi * 4.5 ** 2     # level * pixel per second at gain 0, as in capture.sim_sky


class Telescope(SimulatedTelescope):
    rate = (15.041 / 3600, 0.0)          # degrees per second; as given: unmoved under the sky

    def at(self, t):
        ra, dec, since = self._where
        return ra + self.rate[0] * (t - since), dec + self.rate[1] * (t - since)


def star_shape(defocus, trail):
    """ Obstructed disc (arcsec) with 3" seeing, drawn out along `trail` (pixels) """
    outer = defocus / ARCSEC / 2
    r = int(15 + outer + np.hypot(*trail) / 2)
    y, x = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
    d = np.hypot(x, y)
    disc = ((d <= max(outer, 0.5)) & (d >= 0.3 * outer)).astype(np.float32)
    disc = cv2.GaussianBlur(disc, (0, 0), 3 / ARCSEC / 2.355)
    steps = np.linspace(-0.5, 0.5, int(np.hypot(*trail) / 2) + 1) if np.hypot(*trail) >= 2 else [0.0]
    shape = sum(cv2.warpAffine(disc, np.float32([[1, 0, f * trail[0]], [0, 1, f * trail[1]]]), disc.shape) for f in steps)
    return shape / shape.sum(), r


class Session(Rig):
    def __init__(self, monkeypatch, tmp_path, target=ALCYONE, defocus=0.0, brightness=1.0, glow=3.0, **kw):
        super().__init__(monkeypatch, tmp_path, target=target, calibrated=True)
        self.telescope = self.sky.telescope = Telescope(target[0], target[1], now=self.now)
        self.defocus, self.dim = defocus, brightness
        y, x = np.mgrid[:HEIGHT, :WIDTH].astype(np.float32)
        self.glow = glow * (1 + 0.35 * (x / WIDTH - 0.5) + 0.25 * (y / HEIGHT - 0.5))
        self.noise = np.random.default_rng(4).standard_normal((HEIGHT + 499, WIDTH + 499), np.float32)
        self.shapes = {}
        self.sky.frame = self.frame

    def pixel(self, ra, dec, t):
        here = self.telescope.at(t)
        x, y = sky_offset(here[0], here[1], ra, dec, self.telescope.roll)
        return np.array(sensor_to_pixel(*CAMERA.finder_to_sensor(x - CAMERA.offset_x, y - CAMERA.offset_y), 1200.0))

    def sweep(self, start, velocity):
        """ The target moves over the sensor from `start` with this velocity (pixels per second) """
        target = self.ctx.target_state
        self.telescope.rate = (0.0, 0.0)
        self.place(start[0] - 960, start[1] - 540)
        ra, dec, since = self.telescope._where
        origin, effect = self.pixel(target.ra, target.dec, self.now), []
        for d_ra, d_dec in ((1e-3, 0), (0, 1e-3)):
            self.telescope._where = (ra + d_ra, dec + d_dec, since)
            effect.append((self.pixel(target.ra, target.dec, self.now) - origin) / 1e-3)
        self.telescope._where = (ra, dec, since)
        self.telescope.rate = tuple(np.linalg.solve(np.array(effect).T, velocity))

    def frame(self, t, exposure_us, gain_factor, gain_fraction, rng):
        seconds, target = exposure_us / 1e6, STARS[0]
        trail = np.round(self.pixel(*target[:2], t + seconds / 2) - self.pixel(*target[:2], t - seconds / 2))
        if tuple(trail) not in self.shapes:
            self.shapes[tuple(trail)] = star_shape(self.defocus, trail)
        shape, r = self.shapes[tuple(trail)]
        level = np.zeros((HEIGHT + 2 * r, WIDTH + 2 * r), np.float32)
        for ra, dec, mag in STARS:
            col, row = np.round(self.pixel(ra, dec, t)).astype(int)
            if -r < col < WIDTH + r and -r < row < HEIGHT + r:
                part = level[max(row, 0):row + 2 * r + 1, max(col, 0):col + 2 * r + 1]
                cut = shape[max(-row, 0):, max(-col, 0):][:part.shape[0], :part.shape[1]]
                part += MAG_0_FLUX * self.dim * 10 ** (-0.4 * mag) * cut
        level = (level[r:-r, r:-r] + self.glow) * seconds * gain_factor
        y, x = rng.integers(0, 500, 2)
        noise = np.sqrt((8 * gain_fraction) ** 2 + 0.5 * level * gain_fraction)
        level = level + self.noise[y:y + HEIGHT, x:x + WIDTH] * noise + 30 * gain_fraction + 0.5
        return np.clip(level, 0, 255).astype(np.uint8)

    def watch(self, seconds):
        """ Feedback ids over this time """
        seen = set()
        self.run(seconds, until=lambda: seen.add(self.state.get_feedback().id))
        return seen


@pytest.fixture
def session(monkeypatch, tmp_path):
    return lambda **kw: Session(monkeypatch, tmp_path, **kw)


# ---------- strong defocus ----------
POSITIONS = {"centre": (0, 0), "left": (-800, 0), "top right": (700, -380), "bottom": (0, 380)}


@pytest.mark.parametrize("where", POSITIONS)
@pytest.mark.parametrize("defocus,brightness", [(20, 0.3), (45, 0.3), (60, 0.3), (60, 1.0), (90, 1.0)])
def test_defocused_star_is_out_of_focus(session, where, defocus, brightness):
    r = session(defocus=defocus, brightness=brightness)
    r.place(*POSITIONS[where])
    r.run(1.5)
    assert r.run(until=lambda: r.state.get_feedback().id == "blurred", limit=3)
    assert "blocked" not in r.watch(1.5)


@pytest.mark.parametrize("where", POSITIONS)
def test_sharp_star_has_no_warning(session, where):
    r = session(brightness=0.3)
    r.place(*POSITIONS[where])
    assert r.watch(4) == {"ok"}


def test_strongly_defocused_star_is_not_blocked(session):
    r = session(defocus=60, brightness=0.3)
    r.place(0, 0)
    assert "blocked" not in r.watch(9)


@pytest.mark.parametrize("glow", [0.5, 3.0, 8.0, 20.0])
def test_empty_sky_is_not_out_of_focus(session, glow):
    r = session(brightness=1e-9, glow=glow)
    r.place(0, 0)
    assert "blurred" not in r.watch(5)


@pytest.mark.parametrize("step,noise", [(1, 0.0), (1, 0.3), (6, 0.0), (6, 3.0), (12, 4.0)])
def test_uneven_background_with_coarse_steps_is_no_star(step, noise):
    y, x = np.mgrid[:HEIGHT, :WIDTH]
    glow = 8 + 14 * x / WIDTH + 8 * np.exp(-((x - 1900) ** 2 + (y - 1000) ** 2) / 400_000)
    image = glow + np.random.default_rng(2).normal(0, noise, glow.shape)
    found = wide_star(reduce_frame((np.clip(image / step, 0, None).astype(int) * step).astype(np.uint8)))
    assert found is None


# ---------- one star is not the cluster ----------
@pytest.mark.parametrize("arcmin_per_s", [1, 3])
@pytest.mark.parametrize("defocus", [0, 20, 60])
@pytest.mark.parametrize("start,direction", [((-60, 540), (1, 0)), ((-60, -30), (0.872, 0.49))], ids=["middle", "diagonal"])
def test_star_is_not_the_cluster_while_pushing(session, arcmin_per_s, defocus, start, direction):
    r = session(target=CLUSTER, defocus=defocus)
    r.sweep(start, np.multiply(direction, arcmin_per_s * 60 / ARCSEC))
    marks = []
    r.run(12 / arcmin_per_s, until=lambda: marks.append(r.state.detection))
    assert len(marks) > 5 and not any(marks)


def test_defocused_star_beside_the_cluster_position(session):
    """ Unmoved telescope, with a bright star 5' from the position """
    r = session(target=(56.7802, 24.1052, "Cluster", "cluster"), defocus=40)
    r.place(-300, 0)
    r.run(6)
    assert r.state.last_seen > 0 and r.state.detection is None
    assert not guidance(r.ctx, r.now).measured


# ---------- faint targets ----------
def test_faint_star_is_not_blocked(session):
    r = session(brightness=1e-9, glow=0.5)
    tell = lambda: advice(r.ctx, guidance(r.ctx, r.now), r.now)
    for mag, kind, blocked in ((8.0, "star", False), (None, "star", False), (8.0, "planet", False),
                               (3.0, "star", True), (0.5, "planet", True), (None, "moon", True)):
        r.ctx.target_state.set_target(*ALCYONE[:2], f"{kind} {mag}", kind, mag=mag)
        r.place(0, 0)
        assert ("blocked" in r.watch(7)) == blocked, (mag, kind)
        assert tell() == ("" if blocked else "Not seen: may be too faint"), (mag, kind)
