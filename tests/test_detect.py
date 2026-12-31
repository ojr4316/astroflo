""" Finding the object in a frame, including the empty frames of the first trial """
import cv2
import numpy as np
import pytest

from capture.detect import Detection, FixedSpots, detect, frame_is_lit, reduce_frame

H, W = 1080, 1920
Y, X = np.mgrid[:H, :W].astype(np.float32)


def rgb(gray):
    return np.stack([np.clip(np.round(gray), 0, 255).astype(np.uint8)] * 3, axis=-1)


def noisy(level=30.0, noise=4.0, seed=1):
    return np.random.default_rng(seed).normal(level, noise, (H, W)).astype(np.float32)


def corner_glow():
    """ Distance-based glow like in the trial frames: flat center, bright corners """
    r = np.hypot((X - W / 2) / W, (Y - H / 2) / H)
    return np.clip(r - 0.42, 0, None) * 130


def find(gray, **kw):
    return detect(reduce_frame(rgb(gray)), **kw)


def test_planet():
    d = find(noisy() + 150 * (np.hypot(X - 1200, Y - 300) < 20))
    assert np.hypot(d.x - 1200, d.y - 300) < 2 and 170 < d.peak < 200 and not d.large


def test_defocused_disc():
    d = find(noisy() + 15 * (np.hypot(X - 500, Y - 700) < 90))
    assert np.hypot(d.x - 500, d.y - 700) < 5 and d.extended and not d.large


def test_extended_galaxy_with_corner_glow():
    d = find(noisy() + corner_glow() + 20 * np.exp(-np.hypot(X - 1000, Y - 600) / 70))
    assert np.hypot(d.x - 1000, d.y - 600) < 12 and d.extended


def hot_pixels(gray):
    for x, y in ((1758, 293), (399, 54), (1190, 481), (700, 700)):
        gray[y, x] = 255
    return gray


@pytest.mark.parametrize("gray", [hot_pixels(noisy()), noisy() + corner_glow(), np.full((H, W), 17.0), noisy(-5, 3)],
                         ids=["hot pixels", "corner glow", "flat", "clipped"])
def test_nothing_there(gray):
    assert find(gray) is None


@pytest.mark.parametrize("floor,step,glow", [(6, 2, 0.35), (17, 6, 1.0), (17, 6, 0.8)])
def test_trial_frames_have_no_object(floor, step, glow):
    """ The three trial frames: a noise-free floor on one level, corner glow in coarse steps, a few hot pixels """
    level = floor + corner_glow() * glow + np.random.default_rng(2).normal(0, 0.3, (H, W))
    assert find(hot_pixels(floor + np.round((level - floor) / step) * step)) is None


def test_object_in_a_frame_with_coarse_steps():
    star = 60 * np.exp(-((X - 700) ** 2 + (Y - 400) ** 2) / 32)
    d = find(17 + np.round((corner_glow() + star) / 6) * 6)
    assert np.hypot(d.x - 700, d.y - 400) < 8


def test_moon_fills_the_frame():
    moon = 60 + 40 * np.cos(X / 90) * np.cos(Y / 70)
    assert find(moon).large and frame_is_lit(rgb(moon)) and not frame_is_lit(rgb(noisy()))
    assert find(np.full((H, W), 255.0)).large


def test_bright_object_on_a_black_frame_without_noise():
    d = find(np.zeros((H, W)) + 255 * (np.hypot(X - 500, Y - 300) < 20))
    assert np.hypot(d.x - 500, d.y - 300) < 1


def test_detection_can_be_masked():
    gray = noisy() + 150 * (np.hypot(X - 1200, Y - 300) < 20)
    mask = np.zeros((H // 8, W // 8), bool)
    mask[30:46, 142:158] = True
    assert find(gray, ignore=mask) is None


def test_fixed_spot_is_recognized_only_while_the_sky_moves():
    def seen(t, x=800.0):
        return Detection(x, 400.0, 200, 3, time=t)
    spots = FixedSpots()
    assert [spots.check(seen(t), (135, 240), 30.0) for t in (0.0, 1.0, 1.4)] == [False, False, True]
    assert spots.mask[50, 100] and not spots.mask[50, 110]
    tracking = FixedSpots()
    assert not any(tracking.check(seen(t), (135, 240), 0.0) for t in range(10))
    star = FixedSpots()
    assert not any(star.check(seen(t, 800 + 30 * t), (135, 240), 30.0) for t in range(10))
