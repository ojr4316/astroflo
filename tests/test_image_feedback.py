""" Image feedback classification and analyzer feedback state """
import os

import cv2
import numpy as np
import pytest
from PIL import Image

import analyzer as analyzer_mod
from analyzer import Analyzer
from feedback.image_feedback import ImagingFeedback, FeedbackResult, OK

TEST_DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "test_data")
H, W = 600, 800
Y, X = np.mgrid[0:H, 0:W]


def blob(cx, cy, sigma, amp):
    return amp * np.exp(-((X - cx) ** 2 + (Y - cy) ** 2) / (2 * sigma ** 2))


def star_field(sigma=1.5, sky=50.0, noise=3, stars=40):
    rng = np.random.default_rng(0)
    img = np.full((H, W), sky) + rng.normal(0, noise, (H, W))
    for sx, sy in rng.integers(20, 580, (stars, 2)):
        img += blob(sx, sy, sigma, 200)
    return np.clip(img, 0, 255)


def cloud():  # broad, smooth glow with one hot pixel
    img = blob(400, 300, 400, 100) + 20
    img[10, 10] = 255
    return img


def dark_sky():
    """ Few sharp stars on a black sky """
    return star_field(sky=0, noise=0, stars=6)


def recorded(name, sky=0, factor=1.0, sigma=0):
    """ Test image as the analyzer gets it, with a darker sky, shorter exposure or blur """
    img = np.array(Image.open(os.path.join(TEST_DATA, name)).convert("L"))
    if max(img.shape) > 512:
        img = cv2.resize(img, (512, 512), interpolation=cv2.INTER_AREA)
    if sigma:
        img = cv2.GaussianBlur(img, (0, 0), sigma)
    return (np.clip(img.astype(float) - sky, 0, 255) * factor).astype(np.uint8)


SHARP = ["vega_focus.jpg", "test.jpg", "bright_sky.jpg", "output_0.jpg", "output_30s.jpg", "out_of_focus.jpg"]


@pytest.fixture(scope="module")
def fb():
    return ImagingFeedback()


@pytest.mark.parametrize("image, expected", [
    (np.zeros((H, W)), "blocked"),
    (np.full((H, W), 255.0), "over_exposed"),
    (star_field(sigma=6), "blurred"),
    (cloud(), "ok"),
    (star_field(), "ok"),
])
def test_classification(fb, image, expected):
    result = fb.classify(image.astype(np.float32))
    assert result.id == expected


def test_higher_priority_wins(fb):
    img = star_field(sigma=6)
    assert fb.classify(img).id == "blurred"
    img[:100, :100] = 255
    r = fb.classify(img)
    assert r.id == "over_exposed" and r.metrics["StarWidth"] > 7


def test_solving_disproves_warnings(fb):
    black = np.zeros((H, W))
    assert fb.classify(black).id == fb.classify(black, solved=False).id == "blocked"
    assert fb.classify(black, solved=True).ok
    blurred = star_field(sigma=6)
    assert fb.classify(blurred, solved=False).id == "blurred" and fb.classify(blurred, solved=True).ok
    assert fb.classify(np.full((H, W), 255.0), solved=True).id == "over_exposed"


@pytest.mark.parametrize("name", SHARP)
def test_sharp_stars_are_not_blurred(fb, name):
    """ out_of_focus.jpg is sharp despite its name, and contains the Moon """
    rng = np.random.default_rng(1)
    for kw in ({}, {"sky": 1}, {"sky": 4}, {"sky": 12}, {"factor": 0.5}, {"factor": 0.3}):
        r = fb.classify(recorded(name, **kw), solved=False)
        assert r.id != "blurred" and r.metrics["StarWidth"] < 6, kw
    image = recorded(name)
    for noise in (2, 6):
        r = fb.classify(np.clip(image + rng.normal(0, noise, image.shape), 0, 255).astype(np.uint8), solved=False)
        assert r.metrics["StarWidth"] < 6


@pytest.mark.parametrize("name", ["vega_focus.jpg", "test.jpg", "output_0.jpg", "out_of_focus.jpg"])
def test_defocused_stars_are_blurred(fb, name):
    assert fb.classify(recorded(name, sigma=4), solved=False).id == "blurred"


@pytest.mark.parametrize("level,noise", [(0, 0), (0, 1), (2, 1), (4, 2)])
@pytest.mark.parametrize("shape", [(512, 512), (1080, 1440)])
def test_black_with_noise_is_blocked(fb, level, noise, shape):
    image = np.clip(np.random.default_rng(1).normal(level, noise, shape), 0, 255).astype(np.uint8)
    assert fb.classify(image, solved=False).id == "blocked"


def test_recorded_black_frame_is_blocked(fb):
    assert fb.classify(recorded("image.jpg")).id == "blocked"


@pytest.mark.parametrize("name", SHARP)
def test_dark_sky_with_stars_is_not_blocked(fb, name):
    for kw in ({}, {"sky": 2}, {"sky": 6}, {"factor": 0.5}):
        assert fb.classify(recorded(name, **kw), solved=False).id != "blocked", kw
    assert fb.classify(dark_sky(), solved=False).ok


def test_partly_dark_frame_is_not_blocked(fb):
    image = star_field()
    image[:, : W * 3 // 4] = 2
    assert fb.classify(image).id != "blocked"


def test_too_few_stars_to_judge(fb):
    assert fb.classify(star_field(sigma=6, stars=2)).metrics["StarWidth"] == 0


def test_blocked_message_and_severity(fb):
    r = fb.classify(np.zeros((H, W), np.float32))
    assert (r.message, r.severity) == ("Blocked or cap on?", "error")


def test_ok_result_has_named_metrics(fb):
    r = fb.classify(star_field().astype(np.float32))
    assert r.ok and r.severity is None
    assert set(r.metrics) == {"Mean", "StdDev", "Saturated", "StarWidth", "PeakLevel", "SNR"}
    assert all(isinstance(v, float) for v in r.metrics.values())


def test_rules_have_unique_ids_and_priorities(fb):
    assert len({r.id for r in fb.rules}) == len(fb.rules)
    assert len({r.priority for r in fb.rules}) == len(fb.rules)


WARN = FeedbackResult("blurred", "Out of focus", "warning", {"StarWidth": 0.001})


def test_feedback_before_first_frame():
    a = Analyzer()
    assert a.get_feedback() is OK
    assert a.get_feedback_with_age() == (OK, None)


def test_ok_frame_clears_warning():
    a = Analyzer()
    a.set_feedback(WARN)
    assert a.get_feedback() is WARN
    a.set_feedback(FeedbackResult("ok", "OK", None, {"StarWidth": 0.1}))
    assert a.get_feedback().ok


def test_warning_expires(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(analyzer_mod.time, "time", lambda: now[0])
    a = Analyzer()
    a.set_feedback(WARN)
    now[0] += 4.9
    assert a.get_feedback() is WARN
    now[0] += 0.2
    assert a.get_feedback().ok
