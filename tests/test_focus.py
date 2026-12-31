""" Star width (FWHM) used to focus the finder camera """
import numpy as np
import pytest

import hardware.screens.focus as focus_mod
import hardware.screens.info as info_mod
from analyzer import Analyzer
from hardware.input import Input
from observation_context import ObservationContext
from tests.test_image_feedback import recorded

Y, X = np.mgrid[:512, :512]


def star(fwhm, amp=200.0, sky=10.0):
    s = fwhm / 2.355
    return (sky + amp * np.exp(-((X - 200) ** 2 + (Y - 300) ** 2) / (2 * s * s))).astype(np.uint8)


def width(image):
    return Analyzer().measure_fwhm(image.astype(np.float32))


@pytest.mark.parametrize("fwhm", [4, 8, 20, 50])
def test_known_width(fwhm):
    assert width(star(fwhm)) == pytest.approx(fwhm, abs=1.2)


def test_very_wide_star_on_a_sky_gradient():
    assert width(star(100) + (X / 20).astype(np.uint8)) == pytest.approx(100, rel=0.12)


@pytest.mark.parametrize("name", ["vega_focus.jpg", "test.jpg", "output_0.jpg"])
def test_grows_with_defocus(name):
    widths = [width(recorded(name, sigma=s)) for s in (0, 1.5, 3, 4.5)]
    assert widths[0] > 1 and all(b > a for a, b in zip(widths, widths[1:])), widths


def no_star():
    return [np.zeros((512, 512)), np.full((512, 512), 200.0), np.random.default_rng(3).normal(20, 3, (512, 512)).clip(0).astype(np.uint8)]


def test_follows_focus_in_a_long_session_and_keeps_the_best():
    a = Analyzer()
    for _ in range(120):
        a.add_image(star(5))
    best = a.lowest_fwhm
    a.add_image(star(12))
    assert a.fwhm == a.fwhm_values[-1] == pytest.approx(12, abs=1) and len(a.fwhm_values) == 100
    assert a.lowest_fwhm == best == pytest.approx(5, abs=1.2)
    for image in no_star():
        a.add_image(image.astype(np.uint8))
        assert a.fwhm is None and a.fwhm_text() == "no star" and a.lowest_fwhm == best


def test_screens_and_web(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from capture.capture_store import CaptureStore
    from capture.remote_imaging import ImagingController as RemoteImaging
    from config import SettingsStore
    from web.server import Services, create_app
    a, ctx, shown = Analyzer(), ObservationContext(), []
    monkeypatch.setattr(focus_mod, "analyzer", a)
    monkeypatch.setattr(info_mod, "analyzer", a)
    monkeypatch.setattr(focus_mod, "render_image_with_caption", lambda image, *text: shown.append(text))
    monkeypatch.setattr(info_mod, "render_many_text", lambda text: shown.append(text))
    client = TestClient(create_app(Services(ctx=ctx, settings=SettingsStore(str(tmp_path / "s.json"), legacy_path=None),
                                            store=CaptureStore(str(tmp_path / "c")), imaging=RemoteImaging(lambda *a: None), analyzer=a)))
    ctx.camera_state.latest_image = np.stack([star(6)] * 3, axis=-1)
    focus = focus_mod.FocusScreen(None, Input(), ctx.camera_state)
    info = info_mod.InfoScreen(None, Input(), ctx.environment, ctx.telescope_state, ctx.telescope_optics, ctx.target_state, ctx.solver_state)
    a.add_image(np.zeros((512, 512), np.uint8))
    focus.render(), info.render()
    assert shown[0] == ("FWHM: no star", "Min FWHM found: -") and "FWHM: no star" in shown[1]
    a.add_image(star(6))
    focus.render(), info.render()
    assert shown[2] == (f"FWHM: {a.fwhm:.1f}", f"Min FWHM found: {a.fwhm:.1f}") and f"FWHM: {a.fwhm:.1f}" in shown[3]
    a.add_image(np.zeros((512, 512), np.uint8))
    f = client.get("/api/state").json()["focus"]
    assert f["fwhm"] is None and f["min_fwhm"] == pytest.approx(a.lowest_fwhm) and len(f["history"]) == 1
