""" Finder frames -> solver -> telescope position, with the fake solver (everywhere) and tetra3 (optional) """
import os
import threading
import time
from queue import Queue

import pytest

import backends
from capture.camera import Frame
from capture.fake_camera import ImageFolderCamera
from config import Settings
from observation_context import ObservationContext
from solve.fake_solver import FakeSolver, pleiades
from utils import haversine_dist, sky_offset

import numpy as np

TEST_DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "test_data")

# Recorded finder images with the field center they were solved to (tetra3, default database)
RECORDED_FIELDS = {
    "vega_focus.jpg": (280.935, 41.231),  # Lyra, Vega in field
    "test.jpg": (202.731, 52.258),        # Big Dipper handle (Mizar/Alkaid)
    "bright_sky.jpg": (279.636, 8.032),   # Aquila/Serpens
}


def deg_between(a, b):
    return np.degrees(haversine_dist(a[0], a[1], b[0], b[1]))


def test_fake_solver_default_target():
    ctx = ObservationContext()
    solver = FakeSolver(ctx.solver_state, ctx.telescope_state, delay_s=0)
    assert solver.process(np.zeros((4, 4, 3), np.uint8)) == (pleiades, 0.0)
    assert ctx.telescope_state.position == pleiades


def test_fake_solver_target_from_settings():
    ctx = ObservationContext()
    settings = Settings.model_validate({"runtime": {"profile": "sim", "fake_solve_ra": 279.23, "fake_solve_dec": 38.78}})
    solver = backends.build("solver", "fake", ctx, settings)
    solver.delay_s = 0
    solver.process(np.zeros((4, 4, 3), np.uint8))
    assert ctx.telescope_state.position == (279.23, 38.78)


def test_frames_flow_from_camera_to_telescope_position():
    ctx = ObservationContext()
    camera = ImageFolderCamera(ctx.camera_state, TEST_DATA, simulate_exposure=False)
    solver = FakeSolver(ctx.solver_state, ctx.telescope_state, target=(10.0, 20.0), delay_s=0)
    stop = threading.Event()
    thread = threading.Thread(target=solver.solver, args=(camera.queue, stop), daemon=True)
    thread.start()
    camera.running = True
    camera.queue.put(camera.capture())
    for _ in range(100):
        if solver.solves:
            break
        stop.wait(0.02)
    stop.set()
    thread.join(timeout=2)
    assert not thread.is_alive()
    assert solver.solves == 1 and ctx.telescope_state.position == (10.0, 20.0)


def test_failed_solve_keeps_previous_position():
    class NoSolve(FakeSolver):
        def solve(self, image):
            return None
    ctx = ObservationContext()
    ctx.telescope_state.position = (1.0, 2.0)
    ctx.solver_state.last_solved = 123.0
    NoSolve(ctx.solver_state, ctx.telescope_state).process(np.zeros((2, 2, 3), np.uint8))
    assert ctx.telescope_state.position == (1.0, 2.0)
    assert ctx.solver_state.last_solved == 123.0  # a failed attempt doesn't make the position fresh


def test_slow_solver_uses_newest_frame():
    """ Three frames arrive during each solve; in lockstep, so that a slow machine doesn't matter """
    ctx = ObservationContext()
    stop, queue, solved = threading.Event(), Queue(), []
    solving, finish = threading.Semaphore(0), threading.Semaphore(0)

    class Slow(FakeSolver):
        def solve(self, image):
            solved.append((int(image[0, 0, 0]), queue.qsize()))
            solving.release()
            assert finish.acquire(timeout=10)
            return super().solve(image)

    solver = Slow(ctx.solver_state, ctx.telescope_state, delay_s=0)
    thread = threading.Thread(target=solver.solver, args=(queue, stop), daemon=True)
    thread.start()
    for i in range(31):
        queue.put(Frame(np.full((2, 2, 3), i, np.uint8), 1000.0 + i))
        if i % 3 == 0:
            if i > 0:
                finish.release()
            assert solving.acquire(timeout=10)
    stop.set()
    finish.release()
    thread.join(timeout=10)
    assert not thread.is_alive()
    assert solved == [(i, 0) for i in range(0, 31, 3)]  # always the newest, with nothing newer waiting
    assert ctx.solver_state.last_solved == 1030.0  # exposure time, not solve time


def test_capturer_stamps_middle_of_exposure():
    ctx = ObservationContext()
    ctx.camera_state.exposure = 400_000
    camera = ImageFolderCamera(ctx.camera_state, TEST_DATA, simulate_exposure=False)
    thread = threading.Thread(target=camera.capturer, daemon=True)
    thread.start()
    frame = camera.queue.get(timeout=5)
    age = time.time() - frame.time
    camera.running = False
    thread.join(timeout=2)
    assert 0.2 <= age < 0.4


@pytest.mark.requires_tetra3
@pytest.mark.parametrize("name", sorted(RECORDED_FIELDS))
def test_tetra3_solves_recorded_field(name):
    from solve.tetra3_solver import Tetra3Solver
    ctx = ObservationContext()
    solver = Tetra3Solver(ctx.solver_state, ctx.telescope_state)
    camera = ImageFolderCamera(ctx.camera_state, os.path.join(TEST_DATA, name), simulate_exposure=False)
    camera.running = True
    result = solver.process(camera.capture())
    assert result is not None, f"{name} did not solve"
    assert deg_between(result[0], RECORDED_FIELDS[name]) < 1.0


@pytest.mark.requires_tetra3
def test_tetra3_vega_field_contains_vega():
    from solve.tetra3_solver import Tetra3Solver
    ctx = ObservationContext()
    camera = ImageFolderCamera(ctx.camera_state, os.path.join(TEST_DATA, "vega_focus.jpg"), simulate_exposure=False)
    camera.running = True
    coords, _ = Tetra3Solver(ctx.solver_state, ctx.telescope_state).solve(camera.capture())
    assert deg_between(coords, (279.234, 38.784)) < 8  # inside the ~17 deg field


@pytest.mark.requires_tetra3
@pytest.mark.parametrize("name", ["vega_focus.jpg", "test.jpg"])  # finder rolls of about 64 and 298 degrees
def test_directions_match_the_solved_image(name):
    """ Web and Navigation directions point to where the stars are in the recorded image """
    from PIL import Image
    from tetra3 import Tetra3
    from astronomy.starfield import project_to_view
    image = Image.open(os.path.join(TEST_DATA, name)).convert("L")
    r = Tetra3().solve_from_image(image, fov_estimate=21, fov_max_error=10, return_matches=True)
    w, h = image.size
    px_per_deg = w / 2 / np.degrees(np.tan(np.radians(r["FOV"] / 2)))
    for (row, col), star in zip(r["matched_centroids"], r["matched_stars"]):
        seen = np.array([col - w / 2, h / 2 - row]) / px_per_deg
        assert np.hypot(*(sky_offset(r["RA"], r["Dec"], star[0], star[1], r["Roll"]) - seen)) < 0.15
        nav = project_to_view([{"RAdeg": star[0], "DEdeg": star[1]}], r["RA"], r["Dec"], 1, r["Roll"], False)[0]
        assert np.hypot(nav["x"] - seen[0], nav["y"] - seen[1]) < 0.15


@pytest.mark.requires_tetra3
def test_tetra3_noise_does_not_solve():
    from solve.tetra3_solver import Tetra3Solver
    ctx = ObservationContext()
    noise = np.random.randint(0, 30, (256, 256, 3), dtype=np.uint8)
    assert Tetra3Solver(ctx.solver_state, ctx.telescope_state).solve(noise) is None


@pytest.fixture
def fresh_analyzer(monkeypatch):
    import solve.solver
    from analyzer import Analyzer
    a = Analyzer()
    monkeypatch.setattr(solve.solver, "analyzer", a)
    return a


def drain(a):
    while not a.queue.empty():
        a.handle(a.queue.get())
    return a.get_feedback()


def test_fake_solve_does_not_hide_warnings(fresh_analyzer):
    ctx = ObservationContext()
    FakeSolver(ctx.solver_state, ctx.telescope_state, delay_s=0).process(np.zeros((100, 100, 3), np.uint8))
    assert drain(fresh_analyzer).id == "blocked"


def test_measured_before_and_judged_after_the_solve(fresh_analyzer):
    from solve.solver import Solver
    measured = []

    class SlowSolver(Solver):
        result = None

        def solve(self, image):
            drain(fresh_analyzer)
            measured.append((len(fresh_analyzer.background_levels), fresh_analyzer.get_feedback_with_age()[1]))
            return self.result
    ctx = ObservationContext()
    solver = SlowSolver(ctx.solver_state, ctx.telescope_state)
    black = np.zeros((100, 100, 3), np.uint8)
    solver.process(black)
    assert measured == [(1, None)] and drain(fresh_analyzer).id == "blocked"
    solver.result = ((1.0, 2.0), 0.0)
    solver.process(black)
    assert drain(fresh_analyzer).ok


@pytest.mark.requires_tetra3
@pytest.mark.parametrize("darker,factor", [(1, 1), (2, 1), (4, 1), (0, 0.5)])
def test_solved_dark_frame_gives_no_warning(fresh_analyzer, darker, factor):
    """ These solve, but used to show "Out of focus" """
    from PIL import Image
    from solve.tetra3_solver import Tetra3Solver
    image = np.array(Image.open(os.path.join(TEST_DATA, "vega_focus.jpg")).convert("RGB")).astype(float)
    image = (np.clip(image - darker, 0, 255) * factor).astype(np.uint8)
    ctx = ObservationContext()
    assert Tetra3Solver(ctx.solver_state, ctx.telescope_state).process(image) is not None
    assert drain(fresh_analyzer).ok
