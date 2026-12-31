import os

import matplotlib
import numpy as np
import pytest
from PIL import Image, ImageFont

from capture.guidance import guidance
from capture.pointing import Calibration, pixel_scale
from hardware import renderer
from hardware.input import Input
from hardware.state import UIState, ScreenState
from hardware.screens.imaging import ImagingScreen
from hardware.screens.main_menu import MainMenu
from tests.imaging_sim import M31, SATURN, Rig

# The usual font on the Pi, wider than most
DEJAVU = os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans.ttf")

DOT_CENTER = (renderer.WIDTH - renderer.STATUS_DOT_MARGIN - renderer.STATUS_DOT_RADIUS,
              renderer.STATUS_DOT_MARGIN + renderer.STATUS_DOT_RADIUS)


def dot_color(connected):
    renderer.status_provider = lambda: connected
    img = Image.new("RGB", (renderer.WIDTH, renderer.HEIGHT))
    renderer.draw_status_dot(img)
    return img.getpixel(DOT_CENTER)


def test_status_dot_colors():
    try:
        assert dot_color(True) == renderer.COLOR_STATUS_OK
        assert dot_color(False) == renderer.COLOR_STATUS_BAD
    finally:
        renderer.status_provider = None


def test_status_dot_on_rendered_screen():
    renderer.status_provider = lambda: True
    try:
        out = renderer.render_many_text(["hello"])
        # _transform rotates -90 (clockwise): logical top-right -> physical bottom-right
        px = out.getpixel((renderer.WIDTH - 1 - DOT_CENTER[1], DOT_CENTER[0]))
        assert px == renderer.COLOR_STATUS_OK
    finally:
        renderer.status_provider = None


STRIP_PX = (2, renderer.HEIGHT - 2)  # logical bottom-left, inside the strip, clear of the text


def strip_pixel(provider):
    renderer.feedback_provider = provider
    try:
        img = Image.new("RGB", (renderer.WIDTH, renderer.HEIGHT))
        renderer.draw_feedback_strip(img)
        return img.getpixel(STRIP_PX)
    finally:
        renderer.feedback_provider = None


def test_feedback_strip():
    from feedback.image_feedback import FeedbackResult, OK
    warn = FeedbackResult("blurred", "Out of focus", "warning")
    err = FeedbackResult("blocked", "Blocked or cap on?", "error")
    assert strip_pixel(lambda: warn) == renderer.COLOR_FEEDBACK_WARNING
    assert strip_pixel(lambda: err) == renderer.COLOR_FEEDBACK_ERROR
    assert strip_pixel(lambda: OK) == renderer.COLOR_BLACK

    def boom():
        raise RuntimeError("analyzer gone")
    assert strip_pixel(boom) == renderer.COLOR_BLACK


def test_feedback_strip_on_rendered_screen():
    from feedback.image_feedback import FeedbackResult
    renderer.feedback_provider = lambda: FeedbackResult("blocked", "Blocked or cap on?", "error")
    try:
        out = renderer.render_many_text(["hello"])
        # rotate -90 (clockwise): logical (x, y) -> physical (HEIGHT - 1 - y, x)
        assert out.getpixel((renderer.HEIGHT - 1 - STRIP_PX[1], STRIP_PX[0])) == renderer.COLOR_FEEDBACK_ERROR
    finally:
        renderer.feedback_provider = None


class FakeUIState(UIState):
    def change_screen(self, screen):
        self.state = screen


@pytest.fixture
def rig(monkeypatch, tmp_path):
    """ rig(target=..., ...) -> tests.imaging_sim.Rig with an open Imaging screen """
    def make(**kw):
        r = Rig(monkeypatch, tmp_path, **kw)
        r.ui, r.input = FakeUIState(), Input()
        r.screen = ImagingScreen(r.ui, r.input, r.ctx)
        r.screen.setup_input()
        return r
    return make


def press(r, button):
    r.input.controls[button]["press"]()


def choose(r, setting):
    r.screen.selected = ImagingScreen.SETTINGS.index(setting)


def test_capture_and_back_work_from_every_setting(rig):
    r = rig()
    for _ in ImagingScreen.SETTINGS:
        press(r, "A")
        assert r.state.manual_requested.is_set()
        r.state.manual_requested.clear()
        press(r, "L")
    r.state.auto_enabled = True
    press(r, "B")
    assert r.ui.state == ScreenState.MAIN_MENU and r.state.auto_enabled


def test_auto_mode_switch(rig):
    r = rig()
    press(r, "C")
    assert r.state.auto_enabled and "On" in r.screen.setting_text()
    press(r, "U")  # auto mode is the first setting
    assert not r.state.auto_enabled


def test_up_and_down_select_settings(rig):
    r = rig()
    press(r, "L")
    assert "Profile" in r.screen.setting_text()
    press(r, "R")
    press(r, "R")
    assert "Calibrate" in r.screen.setting_text()


def test_change_exposure_while_guiding(rig):
    r = rig(target=SATURN, calibrated=True)
    r.place(300, 0)
    r.run(3)
    choose(r, "exposure")
    before = r.state.exposure_us
    press(r, "U")
    chosen = r.state.exposure_override
    assert chosen > before and "Auto" not in r.screen.setting_text()
    r.run(0.2)
    assert r.camera.exposure_us == chosen
    assert r.screen.render().size == (renderer.WIDTH, renderer.HEIGHT)
    for _ in range(12):  # past the longest one: automatic again
        if r.state.exposure_override is None:
            break
        press(r, "U")
    assert r.state.exposure_override is None and "Auto" in r.screen.setting_text()


def test_change_profile_gain_and_stack(rig):
    r = rig()
    r.run(0.5)
    choose(r, "profile")
    press(r, "U")
    assert r.state.profile_override == "moon"
    press(r, "D")
    assert r.state.profile_override is None
    choose(r, "gain")
    press(r, "D")
    assert r.state.gain_override < r.state.gain
    choose(r, "stack")
    assert r.screen.setting_text() == "Stack: Auto (Off)"
    press(r, "U")
    assert r.state.stack_override is True and r.screen.setting_text() == "Stack: On"


def test_calibrate_from_the_screen(rig):
    r = rig()
    r.place(-300, 100)
    r.run(4)
    choose(r, "calibrate")
    press(r, "D")
    assert not r.state.calibration_requested.is_set()
    press(r, "U")
    r.run(1)
    assert r.state.calibrating and "hold still" in r.screen.message(None, r.now)
    r.run(until=lambda: not r.state.calibrating, limit=30)
    assert r.screen.message(None, r.now) == "Calibrated" and r.screen.setting_text() == "Calibrate: again"


def test_captured_picture_is_shown_then_closes(rig):
    r = rig(target=SATURN, calibrated=True)
    r.place(0, 0)
    r.run(2)
    press(r, "A")
    r.run(0.1)
    assert r.state.last_result == "Saved" and r.screen.captured_picture() is r.state.captured
    assert r.screen.render().size == (renderer.WIDTH, renderer.HEIGHT)
    press(r, "B")  # only closes the picture
    assert r.ui.state != ScreenState.MAIN_MENU or r.screen.captured_picture() is None
    assert r.state.live_view and r.screen.captured_picture() is None

    press(r, "A")
    r.run(0.1)
    assert r.screen.captured_picture() is not None
    r.now += 3.1
    assert r.screen.captured_picture() is None


def test_reopened_screen_does_not_show_an_old_capture(rig):
    r = rig()
    r.state.manual_requested.set()
    r.run(0.1)
    r.screen.setup_input()
    assert r.screen.captured_picture() is None


def test_failed_capture_is_reported(rig):
    r = rig()
    r.run(0.5)
    r.camera.present = False
    press(r, "A")
    r.run(0.1)
    assert r.screen.message(None, r.now) == "Failed"


def test_leaving_stops_the_live_view(sim_ui):
    state = sim_ui.context.imaging_state
    sim_ui.set_screen(ScreenState.IMAGING)
    assert state.live_view
    sim_ui.set_screen(ScreenState.NAVIGATE)  # also when changed from the web
    assert not state.live_view


# ---------- guide ----------
def unrotated(r):
    return np.array(r.screen.render().rotate(90)).astype(int)


def marker_position(r):
    marked = np.all(unrotated(r)[18:182] == renderer.COLOR_MARKER, axis=-1)
    ys, xs = np.nonzero(marked)
    return (xs.min() + xs.max()) / 2 - 120, 100 - ((ys.min() + ys.max()) / 2 + 18)  # right, up


@pytest.mark.parametrize("right,up", [(0.05, 0.02), (-0.1, 0.17), (0.3, -0.3), (-1.0, 0.8), (3.0, 3.0)])
def test_marker_is_drawn_to_scale(rig, right, up):
    r = rig(target=SATURN, calibrated=True, brightness=1e-9, solve_noise=0)
    c = r.state.calibration = Calibration(0, 0, 30.0, False, (250, 260))
    r.telescope.roll = 0.0
    r.telescope.point_at(SATURN[0] + right / np.cos(np.radians(SATURN[1])), SATURN[1] - up, r.now)
    r.solve()
    r.screen.render()
    k = pixel_scale(1200)
    corners = [c.sensor_to_finder(u * 960 * k, v * 540 * k) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    scale = renderer.guide_scale(r.screen.zoom_step, corners)
    assert marker_position(r) == pytest.approx((right * scale, up * scale), abs=2.5)


def test_uncalibrated_marks_what_is_in_the_picture(rig):
    """ ... instead of approximate directions that could lead away from it """
    r = rig(target=SATURN)
    r.place(-400, 200)
    r.run(3)
    assert not guidance(r.ctx, r.now).calibrated
    x, y = r.sky.target_pixel(r.now)  # it drifts
    assert marker_position(r) == pytest.approx(((x - 960) / 8, (540 - y) / 8), abs=4)


def test_uncalibrated_galaxy_does_not_ask_to_calibrate_on_it(rig, monkeypatch):
    texts = []
    original = renderer.render_guide
    monkeypatch.setattr(renderer, "render_guide", lambda **kw: texts.append(kw["directions"]) or original(**kw))
    for target, text in ((M31, "In view"), (SATURN, "In view: calibrate now")):
        r = rig(target=target, brightness=0.3 if target is M31 else 1000.0)
        r.place(-100, 0)
        r.run(3)
        r.screen.render()
        assert texts[-1] == text


def test_far_target_is_an_arrow_at_the_edge():
    x, y, inside = renderer.guide_marker(6.0, 6.0, renderer.guide_scale(0, []))
    assert not inside and x - 120 == pytest.approx(100 - y) and 100 - y == pytest.approx(72)


def test_zoom_steps_do_not_flicker():
    field = 0.168
    steps, step = [], None
    for d in np.linspace(3.0, 5 / 60, 200):
        step = renderer.guide_step(d, field, step)
        steps.append(step)
    assert steps == sorted(steps) and set(steps) == {0, 1, 2, 3, 4}
    for limit in (1.5, 0.5, 0.25, field):  # wobbling around a threshold
        step = renderer.guide_step(limit, field)
        for d in (limit * 0.99, limit * 1.01, limit * 0.95, limit * 1.01) * 5:
            new = renderer.guide_step(d, field, step)
            assert new <= step
            step = new
        assert all(renderer.guide_step(d, field, step) == step for d in (limit * 0.95, limit * 1.05))


@pytest.mark.parametrize("rotation", [0.0, 90.0, 200.0])
def test_field_fills_the_graphic(rotation):
    k = pixel_scale(1200)
    c = Calibration(rotation=rotation)
    corners = [c.sensor_to_finder(u * 960 * k, v * 540 * k) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    scale = renderer.guide_scale(len(renderer.GUIDE_RADII), corners)
    w, h = (2 * scale * max(abs(p[i]) for p in corners) for i in (0, 1))
    assert w <= 240 and h <= 164 and (w > 230 or h > 155)


def test_live_image_is_turned_like_the_directions(rig):
    """ An object right of center on a camera mounted at 90 degrees appears above the center, and so do its directions """
    r = rig(target=SATURN, camera=Calibration(0, 0, 90.0), calibrated=True)
    r.place(400, 0)
    r.run(3)
    g = guidance(r.ctx, r.now)
    assert g.measured and g.up > 0.05 and abs(g.right) < 0.02  # drifts a little
    picture = unrotated(r)
    ys, xs = np.nonzero(picture[36:160, 40:200].min(axis=-1) > 200)
    assert len(ys) and abs(np.median(xs) + 40 - 120) < 14 and np.median(ys) + 36 < 90


def test_angle_text():
    assert [renderer.angle_text(d) for d in (3.2, -1.0, 0.1, 59.99 / 60)] == ["3.2\u00b0", "1.0\u00b0", "6.0'", "1.0\u00b0"]
    assert renderer.significant(0.1, 0.1) and not renderer.significant(0.001, 0.1)


@pytest.mark.parametrize("path", [renderer.FONT_PATH, DEJAVU], ids=["default font", "DejaVu"])
def test_texts_fit_the_screen(path):
    text_font = ImageFont.truetype(path, 12)
    messages = ["Directions out of date: hold still", "Target outside field: follow arrows",
                "Not seen: check calibration, focus", "Not seen: center it, check focus", "Not seen: may be too faint", "Approximate: calibrate on a star", "Nothing visible to calibrate on",
                "Finder: blocked or cap on?", "Finder: out of focus", "Finder: over-exposed", "Moved, or focal length 2400mm?", "Calibration failed: camera lost", "Calibrating: hold still (15s)"]
    for text in messages:
        assert renderer.fit_text(text, renderer.WIDTH - 6, text_font) == text


def test_main_menu_routes_to_imaging():
    ui = FakeUIState()
    menu = MainMenu(ui, Input())
    menu.selected_y = menu.options.index("Imaging")
    menu.select()
    assert ui.state == ScreenState.IMAGING
