""" Web control API tests — run with: pytest tests/test_web.py """
import os
import sys
import threading
import time
import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastapi.testclient import TestClient

from capture.capture_store import CaptureStore
from capture.remote_imaging import ImagingController
from config import SettingsStore
from hardware.state import ScreenState
from observation_context import ObservationContext
from web.server import Services, create_app


class StubCatalog:
    def __init__(self):
        self.setup_calls = 0

    def setup(self):
        self.setup_calls += 1

    def get_bright_stars(self, mag):
        return [{"Name": "Vega", "RAdeg": 279.23, "DEdeg": 38.78, "Vmag": 0.03, "is_planet": False},
                {"Name": "Arcturus", "RAdeg": 213.92, "DEdeg": 19.18, "Vmag": -0.05, "is_planet": False}]

    def get_dsos(self, mag):
        return [{"Name": "M31", "RAdeg": 10.68, "DEdeg": 41.27, "Vmag": 3.4, "is_planet": False}]

    def get_solar_system(self):
        return [{"Name": "JUPITER", "RAdeg": 100.0, "DEdeg": 22.0, "Vmag": -2.5, "is_planet": True}]

    def find_kind(self, name):
        return {"m31": ("galaxy", False), "jupiter": ("planet", True)}.get(name.lower(), ("star", False))


class StubUI:
    def __init__(self):
        class SM: state = ScreenState.MAIN_MENU
        self.state_manager = SM()
        self.display_enabled = True
        self.brightness = 0.5

    def set_display(self, enabled=None, brightness=None):
        if enabled is not None:
            self.display_enabled = enabled
        if brightness is not None:
            self.brightness = brightness

    def set_screen(self, state):
        self.state_manager.state = state


@pytest.fixture
def env(tmp_path):
    settings = SettingsStore(str(tmp_path / "settings.json"), legacy_path=None)
    store = CaptureStore(str(tmp_path / "captures"), max_kept=3)
    ctx = ObservationContext()
    ctx.solver_state.save_offset = lambda off: setattr(ctx.solver_state, "target_pixel", off)  # don't touch offset.npy
    imaging = ImagingController(lambda img, meta: store.save(img, "imaging", meta, save_fits=True))
    svc = Services(ctx=ctx, settings=settings, store=store, imaging=imaging, catalog=StubCatalog(), ui=StubUI())
    client = TestClient(create_app(svc))
    yield client, svc
    imaging.disconnect()


def test_index_and_state(env):
    client, svc = env
    assert "ASTROFLO" in client.get("/").text
    s = client.get("/api/state").json()
    assert s["solved"] is False and s["position"] is None
    svc.ctx.telescope_state.position = (279.0, 38.0)
    s = client.get("/api/state").json()
    assert s["position"]["ra"] == 279.0 and "alt" in s["position"]


def test_state_feedback(env):
    from analyzer import Analyzer
    from feedback.image_feedback import FeedbackResult
    client, svc = env
    assert client.get("/api/state").json()["feedback"] == {"id": "ok", "message": "OK", "severity": None,
                                                           "age_s": None, "metrics": {}}
    svc.analyzer = Analyzer()
    fb = client.get("/api/state").json()["feedback"]
    assert fb["id"] == "ok" and fb["metrics"] == {}
    svc.analyzer.set_feedback(FeedbackResult("over_exposed", "Over-exposed", "warning", {"Saturated": 0.2}))
    fb = client.get("/api/state").json()["feedback"]
    assert fb["id"] == "over_exposed" and fb["severity"] == "warning"
    assert fb["metrics"]["Saturated"] == 0.2 and fb["age_s"] >= 0


def test_targets_and_guidance(env):
    client, svc = env
    r = client.get("/api/targets", params={"type": "stars", "q": "veg"}).json()
    assert [t["name"] for t in r["items"]] == ["Vega"]
    assert client.post("/api/target", json={"name": "m31"}).json()["name"] == "M31"
    assert svc.ctx.target_state.kind == "galaxy" and not svc.ctx.target_state.moving
    assert client.post("/api/target", json={"name": "nope"}).status_code == 404
    client.post("/api/target", json={"name": "JUPITER", "ra": 100.0, "dec": 22.0})  # as sent by the target list
    assert svc.ctx.target_state.kind == "planet" and svc.ctx.target_state.moving
    svc.ctx.telescope_state.position = (10.0, 40.0)
    t = client.post("/api/target", json={"ra": 10.68, "dec": 41.27}).json()
    assert t["distance_deg"] > 0 and t["up_deg"] > 0 and t["right_deg"] < 0  # east is left of north
    assert client.post("/api/target", json={"ra": 400, "dec": 0}).status_code == 422
    client.delete("/api/target")
    assert client.get("/api/state").json()["target"] is None


def test_finder_capture_ring_buffer(env):
    client, svc = env
    assert client.post("/api/finder/capture").status_code == 409
    svc.ctx.camera_state.latest_image = np.random.randint(0, 255, (64, 64, 3), dtype=np.uint8)
    assert client.get("/api/finder/frame.jpg").headers["content-type"] == "image/jpeg"
    ids = []
    for _ in range(5):
        ids.append(client.post("/api/finder/capture").json()["id"])
        time.sleep(0.002)
    items = client.get("/api/captures").json()["items"]
    assert len(items) == 3 and items[0]["id"] == ids[-1]  # newest kept only
    assert client.get(f"/api/captures/{ids[0]}").status_code == 404
    assert client.get(f"/api/captures/{ids[-1]}/image.jpg").status_code == 200
    assert client.get("/api/captures/..%2Fsettings/image.jpg").status_code == 404
    assert client.delete(f"/api/captures/{ids[-1]}").status_code == 200


def test_imaging_camera(env):
    client, svc = env
    assert client.post("/api/imaging/connect").status_code == 502  # backend 'none'
    client.put("/api/settings", json={"imaging_camera": {"backend": "fake"}})
    assert client.post("/api/imaging/connect").json()["connected"] is True
    st = client.post("/api/imaging/expose", json={"exposure_s": 0.1, "count": 2}).json()
    assert st["exposing"] is True
    assert client.post("/api/imaging/expose", json={"exposure_s": 0.1}).status_code == 409
    for _ in range(100):
        if not client.get("/api/imaging").json()["status"]["exposing"]:
            break
        time.sleep(0.05)
    items = client.get("/api/captures", params={"source": "imaging"}).json()["items"]
    assert len(items) == 2 and items[0]["fits"] is True and items[0]["exposure_s"] == 0.1
    assert client.get(f"/api/captures/{items[0]['id']}/image.fits").status_code == 200
    assert client.get("/api/imaging/frame.jpg").status_code == 200
    # loop + abort
    client.post("/api/imaging/expose", json={"exposure_s": 0.1, "loop": True, "save": False})
    client.post("/api/imaging/abort")
    svc.imaging.thread.join(2)
    assert client.get("/api/imaging").json()["status"]["exposing"] is False


def test_settings_apply_and_persist(env):
    client, svc = env
    r = client.put("/api/settings", json={"optics": {"eyepiece": 10}, "location": {"latitude": 51.5}, "captures": {"max_kept": 2}})
    assert r.status_code == 200 and r.json()["optics"]["eyepiece"] == 10
    assert svc.ctx.telescope_optics.eyepiece == 10
    assert abs(svc.ctx.environment.astropy_location.lat.deg - 51.5) < 1e-6
    assert svc.catalog.setup_calls == 1 and svc.store.max_kept == 2
    assert client.put("/api/settings", json={"optics": {"eyepiece": -1}}).status_code == 422
    assert SettingsStore(svc.settings.path, None).settings.optics.eyepiece == 10
    assert "properties" in client.get("/api/settings/schema").json()


def test_runtime_settings_round_trip(env):
    client, svc = env
    r = client.put("/api/settings", json={"runtime": {"profile": "sim", "solver": "tetra3"},
                                          "finder_camera": {"source": "my_images"}})
    assert r.status_code == 200
    reloaded = SettingsStore(svc.settings.path, None).settings
    assert reloaded.runtime.profile == "sim" and reloaded.runtime.solver == "tetra3"
    assert reloaded.finder_camera.source == "my_images" and reloaded.runtime.display == "auto"
    assert client.put("/api/settings", json={"runtime": {"profile": "laptop"}}).status_code == 422


def test_old_settings_file_without_runtime_loads(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"optics": {"eyepiece": 12}}')
    s = SettingsStore(str(path), None).settings
    assert s.optics.eyepiece == 12 and s.runtime.profile == "auto" and s.finder_camera.source == "test_data"


def test_display_and_alignment(env):
    client, svc = env
    d = client.put("/api/display", json={"enabled": False, "brightness": 0.2}).json()
    assert d["enabled"] is False and svc.ui.brightness == 0.2
    assert svc.settings.settings.display.enabled is False
    assert client.put("/api/display", json={"screen": "BOGUS"}).status_code == 422
    assert client.post("/api/alignment", json={"row": 100, "col": 200}).status_code == 200
    assert list(svc.ctx.solver_state.target_pixel) == [100, 200]


@pytest.fixture
def sim_env(sim_ui, tmp_path):
    """ Web app wired to a real UIManager on the virtual display with simulated buttons """
    settings = SettingsStore(str(tmp_path / "settings.json"), legacy_path=None)
    store = CaptureStore(str(tmp_path / "captures"), max_kept=3)
    imaging = ImagingController(lambda img, meta: store.save(img, "imaging", meta))
    svc = Services(ctx=sim_ui.context, settings=settings, store=store, imaging=imaging, catalog=StubCatalog(), ui=sim_ui)
    yield TestClient(create_app(svc)), sim_ui


def test_sim_input_endpoint_drives_ui(sim_env):
    client, ui = sim_env
    assert client.get("/api/display").json()["simulated_input"] is True
    r = client.post("/api/sim/input", json={"button": "B"})
    assert r.status_code == 200
    ui.buttons.drain(ui.screen_input)
    assert ui.state_manager.state == ScreenState.INFO
    assert client.post("/api/sim/input", json={"button": "X"}).status_code == 422
    assert client.post("/api/sim/input", json={"button": "A", "action": "hold", "seconds": 0.1}).status_code == 200


def test_sim_input_rejected_with_real_buttons(sim_env):
    from hardware.sim_input import DisplayButtons
    client, ui = sim_env
    ui.buttons = DisplayButtons(ui.screen)
    assert client.get("/api/display").json()["simulated_input"] is False
    assert client.post("/api/sim/input", json={"button": "A"}).status_code == 409


def test_display_frame_png(sim_env):
    client, ui = sim_env
    r = client.get("/api/display/frame.png")  # nothing drawn yet: fresh render
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    ui.draw_once()
    from PIL import Image
    import io
    assert Image.open(io.BytesIO(client.get("/api/display/frame.png").content)).size == (240, 240)


def test_system_actions_rejected_off_linux(env, monkeypatch):
    import platform_info
    from web import server
    client, _ = env
    calls = []
    monkeypatch.setattr(server.subprocess, "Popen", lambda *a, **k: calls.append(a))
    monkeypatch.setattr(platform_info.sys, "platform", "darwin")
    for action in ("restart", "reboot", "shutdown"):
        r = client.post(f"/api/system/{action}")
        assert r.status_code == 501 and "macOS" in r.json()["detail"]
    assert calls == []


def test_system_action_runs_on_linux(env, monkeypatch):
    import platform_info
    from web import server
    client, _ = env
    calls = []
    monkeypatch.setattr(server.subprocess, "Popen", lambda cmd: calls.append(cmd))
    monkeypatch.setattr(platform_info.sys, "platform", "linux")
    assert client.post("/api/system/restart").status_code == 200
    assert calls == [["sudo", "systemctl", "restart", "astroflo"]]


def test_legacy_settings_migration(tmp_path):
    legacy = tmp_path / "settings.txt"
    legacy.write_text("aperture: 150\nfocal_length: 750\nx_offset: 1.5\n")
    s = SettingsStore(str(tmp_path / "settings.json"), str(legacy)).settings
    assert s.optics.aperture == 150 and s.optics.focal_length == 750 and s.alignment.x_offset == 1.5


def test_network_mode_change_requests_switch(env):
    client, svc = env
    net = svc.ctx.network_state
    assert client.put("/api/settings", json={"network": {"mode": "local"}}).json()["network"]["mode"] == "local"
    assert net.saved_mode == "local" and net.wait_request(0) == "local"

    client.put("/api/settings", json={"network": {"mode": "local"}})  # unchanged
    client.put("/api/settings", json={"optics": {"eyepiece": 10}})    # unrelated
    assert net.wait_request(0) is None

    client.put("/api/settings", json={"network": {"mode": "unmanaged"}})
    assert net.wait_request(0) == "unmanaged"
    assert client.put("/api/settings", json={"network": {"mode": "mesh"}}).status_code == 422


def app_threads():
    """ Running threads without the web framework's own workers """
    return {t for t in threading.enumerate() if not t.name.lower().startswith(("anyio", "asyncio"))}


def test_finder_exposure_is_saved_and_requested(env):
    client, svc = env
    threads = app_threads()
    cam = svc.ctx.camera_state
    assert client.post("/api/finder/camera", json={"exposure_us": 750_000}).json() == {"exposure_us": 750_000, "gain": 16.0}
    assert cam.requested == (750_000, 16.0) and cam.applying and cam.exposure == 600_000
    assert client.put("/api/settings", json={"finder_camera": {"gain": 4}}).status_code == 200
    assert cam.requested == (750_000, 4.0) and svc.settings.settings.finder_camera.exposure_us == 750_000
    assert client.get("/api/state").json()["finder_camera"]["gain"] == 4.0
    cam.request(300_000, 2)  # changed on the device
    assert client.get("/api/state").json()["finder_camera"]["exposure_us"] == 300_000
    assert app_threads() <= threads


def test_target_magnitude(env):
    client, svc = env
    target = svc.ctx.target_state
    client.post("/api/target", json={"name": "Vega"})
    assert target.mag == 0.03
    client.get("/api/targets", params={"type": "solar"})
    client.post("/api/target", json={"name": "JUPITER", "ra": 100.01, "dec": 22.0})    # as the page does
    assert (target.kind, target.mag) == ("planet", -2.5)
    client.post("/api/target", json={"name": "Vega", "ra": 10.0, "dec": 5.0})          # some other place
    assert target.mag is None
    client.post("/api/target", json={"ra": 10.0, "dec": 5.0})
    assert target.mag is None
