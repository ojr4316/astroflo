""" Warnings about the imaging camera's picture, and which camera each screen warns about """
import numpy as np
import pytest

import analyzer as analyzer_mod
from analyzer import Analyzer
from capture.detect import Detection, detect, reduce_frame, star_width
from feedback.image_feedback import FeedbackResult, OK
from hardware import renderer
from hardware.input import Input
from hardware.screens.imaging import ImagingScreen
from hardware.state import ScreenState, UIState
from tests.imaging_sim import M31, SATURN, VEGA, Rig

ARCSEC = 0.49847
Y, X = np.mgrid[:1080, :1920].astype(np.float32)


# ---------- star width ----------
def picture(shape, amp=120, noise=4, x=900, y=500):
    rng = np.random.default_rng(1)
    return np.clip(20 + amp * shape(X - x, Y - y) + rng.normal(0, noise, X.shape), 0, 255).astype(np.uint8)


def star(fwhm_arcsec):
    s = fwhm_arcsec / ARCSEC / 2.355
    return lambda x, y: np.exp(-(x ** 2 + y ** 2) / (2 * s * s))


def ring(arcsec, hole=0.0):
    r = arcsec / ARCSEC / 2
    return lambda x, y: ((np.hypot(x, y) < r) & (np.hypot(x, y) >= hole * r)).astype(np.float32)


def trail(x, y, length=45, s=2.55):
    """ A sharp star drawn out diagonally by 22" """
    along, across = (x + y) / 2 ** 0.5, (x - y) / 2 ** 0.5
    return np.exp(-(np.maximum(np.abs(along) - length / 2, 0) ** 2 + across ** 2) / (2 * s * s))


def measured(shape, **kw):
    reduced = reduce_frame(picture(shape, **kw))
    width = star_width(reduced.gray, detect(reduced))
    return None if width is None else width * ARCSEC


@pytest.mark.parametrize("shape,arcsec", [(star(3), 3), (star(6), 6), (trail, 3), (ring(15), 15), (ring(30), 30),
                                          (ring(30, 0.33), 30), (ring(100, 0.33), 100)],
                         ids=["sharp", "poor air", "trail", "disc 15", "disc 30", "ring 30", "ring 100"])
@pytest.mark.parametrize("amp,noise", [(120, 4), (60, 6)])
def test_star_width(shape, arcsec, amp, noise):
    assert measured(shape, amp=amp, noise=noise) == pytest.approx(arcsec, abs=1.5)


def test_star_width_at_the_edge():
    assert measured(star(3), x=1900, y=20) == pytest.approx(3, abs=1.5)
    assert measured(ring(40), x=1900) is None      # cut off


def test_star_width_of_a_faint_star():
    reduced = reduce_frame(picture(star(6), amp=8, noise=4))
    assert star_width(reduced.gray, Detection(900, 500, 30, 4)) is None


# ---------- imaging camera under the simulated sky ----------
def feedback(r):
    f = r.state.get_feedback()
    return None if f is None else f.id


def defocus(r, arcsec, level=1500.0):
    """ From now on the star is a ring """
    def scene(t):
        image = np.zeros((1080, 1920), np.float32)
        col, row = r.sky.target_pixel(t)
        if arcsec:
            image += level * ring(arcsec, 0.33)(X - col, Y - row)
        return image
    r.sky.scene = scene


@pytest.mark.parametrize("calibrated", [True, False])
def test_star_in_and_out_of_focus(monkeypatch, tmp_path, calibrated):
    r = Rig(monkeypatch, tmp_path, target=VEGA, calibrated=calibrated)
    r.place(-200, 50)
    r.run(3)
    assert r.state.detection is not None and feedback(r) == "ok"
    sharp = r.sky.scene
    defocus(r, 30)
    assert r.run(until=lambda: feedback(r) == "blurred", limit=5)
    assert r.state.get_feedback().message == "Out of focus"
    r.sky.scene = sharp
    assert r.run(until=lambda: feedback(r) == "ok", limit=5)
    r.run(3)
    assert feedback(r) == "ok"


def test_long_exposure_trail_is_not_out_of_focus(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, target=VEGA, calibrated=True)
    r.place(-200, 0)

    def scene(t):
        col, row = r.sky.target_pixel(t)
        return 200 * trail(X - col, Y - row)
    r.sky.scene = scene
    r.state.exposure_override = 500_000.0
    r.run(5)
    assert r.state.detection is not None and feedback(r) == "ok"


def test_jupiter_is_not_out_of_focus(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, target=(10.0, 5.0, "JUPITER", "planet"), calibrated=True)
    r.place(-200, 0)
    defocus(r, 45)
    r.state.profile_override = "star"      # the kind of target counts, not the profile
    r.run(3)
    assert r.state.detection is not None and feedback(r) == "ok"


def test_cap_on_with_a_planet_in_the_field(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, target=SATURN, calibrated=True)
    shown, r.sky.brightness = r.sky.brightness, 1e-9
    r.place(-100, 0)
    r.run(4)
    assert feedback(r) == "ok"
    r.run(2.5)
    assert feedback(r) == "blocked" and r.state.get_feedback().message == "Blocked or cap on?"
    r.sky.brightness = shown
    assert r.run(until=lambda: r.state.last_seen > r.now - 0.5, limit=5) and feedback(r) == "ok"


@pytest.mark.parametrize("case", ["outside", "galaxy", "galaxy as star", "no target", "not solving", "lit"])
def test_not_blocked(monkeypatch, tmp_path, case):
    r = Rig(monkeypatch, tmp_path, target=M31 if "galaxy" in case else SATURN, calibrated=True, brightness=1e-9)
    r.place(0, 12 * 60 / ARCSEC if case == "outside" else 0)
    if case == "galaxy as star":
        r.state.profile_override = "star"
    elif case == "no target":
        r.ctx.target_state.set_target(None, None, "")
    elif case == "not solving":
        r.solving = False
    elif case == "lit":
        r.sky.black = 130.0
    seen = set()
    r.run(8, until=lambda: seen.add(feedback(r)))
    assert seen == {"ok"}


def test_warning_ends_with_target_live_view_and_camera(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, target=SATURN, calibrated=True, brightness=1e-9)

    def blocked():
        r.place(0, 0)
        return r.run(until=lambda: feedback(r) == "blocked", limit=10)
    assert blocked()
    r.select((40.0, 5.0, "MARS", "planet"))
    r.run(0.5)
    assert feedback(r) != "blocked"
    r.select(SATURN)
    assert blocked()
    r.state.live_view = False
    r.run(0.5)
    assert feedback(r) is None
    r.state.live_view = True
    assert blocked()
    r.now += 6
    assert feedback(r) is None      # stale
    r.controller._set_disconnected()
    assert feedback(r) is None


# ---------- screens ----------
BLURRED = FeedbackResult("blurred", "Out of focus", "warning")
BLOCKED = FeedbackResult("blocked", "Blocked or cap on?", "error")
STRIP = (2, renderer.HEIGHT - 2)
COLORS = {renderer.COLOR_FEEDBACK_WARNING: "blurred", renderer.COLOR_FEEDBACK_ERROR: "blocked"}


def strip(image):
    return COLORS.get(image.rotate(90).getpixel(STRIP))


@pytest.fixture
def finder(monkeypatch):
    a = Analyzer()
    monkeypatch.setattr(analyzer_mod, "analyzer", a)
    return a


@pytest.mark.parametrize("state", list(ScreenState))
def test_each_screen_warns_about_its_camera(sim_ui, finder, state):
    if state not in sim_ui.screens:
        pytest.skip("no such screen")
    sim_ui.context.camera_state.latest_image = np.zeros((512, 512, 3), np.uint8)
    imaging = sim_ui.context.imaging_state
    sim_ui.set_screen(state)          # also what the web does
    finder.set_feedback(BLOCKED)
    imaging.set_feedback(BLURRED)
    image = sim_ui.render() or sim_ui.render()      # Alignment draws from the second time on
    assert strip(image) == ("blurred" if state == ScreenState.IMAGING else "blocked")
    finder.set_feedback(OK)
    assert strip(sim_ui.render()) == ("blurred" if state == ScreenState.IMAGING else None)
    finder.set_feedback(BLOCKED)
    imaging.set_feedback(OK)
    assert strip(sim_ui.render()) == (None if state == ScreenState.IMAGING else "blocked")


def test_feedback_error_only_hides_the_strip(sim_ui, finder, monkeypatch):
    finder.set_feedback(BLOCKED)
    shown = sim_ui.render()
    monkeypatch.setattr(finder, "get_feedback", lambda: 1 / 0)
    assert strip(shown) == "blocked" and strip(sim_ui.render()) is None


def test_finder_trouble_on_the_imaging_screen(monkeypatch, tmp_path, finder):
    r = Rig(monkeypatch, tmp_path, target=SATURN, calibrated=True)
    screen = ImagingScreen(UIState(), Input(), r.ctx)
    messages = []
    monkeypatch.setattr(renderer, "render_guide", lambda **kw: messages.append(kw["message"]))

    def tell():
        finder.set_feedback(BLOCKED)
        screen.render()
        return messages[-1]
    r.place(0, 12 * 60 / ARCSEC)
    r.run(3)
    assert "outside" in tell()        # directions are good: the finder's warning doesn't matter
    r.solving = False
    r.run(12)
    assert tell() == "Finder: blocked or cap on?"
    finder.set_feedback(OK)
    screen.render()
    assert "out of date" in messages[-1]


def test_message_stays_visible_with_a_warning(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, target=VEGA, calibrated=True)
    screen = ImagingScreen(UIState(), Input(), r.ctx)
    r.run(1)
    texts = []
    draw = renderer.ImageDraw.ImageDraw.text
    monkeypatch.setattr(renderer.ImageDraw.ImageDraw, "text",
                        lambda self, xy, text, *a, **kw: (texts.append((xy[1], text)), draw(self, xy, text, *a, **kw))[1])
    r.state.set_message("Calibrated")
    for feedback, below in ((OK, True), (BLURRED, False)):
        texts.clear()
        r.state.set_feedback(feedback)
        screen.render()
        assert [y > renderer.HEIGHT - renderer.FEEDBACK_STRIP_HEIGHT for y, t in texts if t == "Calibrated"] == [below]
