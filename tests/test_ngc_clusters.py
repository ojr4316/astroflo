""" NGC clusters as targets: catalog, device, web UI, star map and imaging """
import numpy as np
import pytest

from astronomy.catalog import MESSIER_KINDS
from astronomy.ngc_clusters import NGC_CLUSTERS, ngc_targets
from hardware import renderer
from hardware.state import ScreenState
from tests import test_pleiades
from utils import sky_offset

OWL = ("NGC 457 Owl Cluster", 19.886, 58.291, 6.4)
DOUBLE = (("NGC 869 Double Cluster", 34.744, 57.117, 3.7), ("NGC 884 Double Cluster", 35.634, 57.144, 3.8))


@pytest.fixture
def all_up(catalog):
    catalog.env.min_visible_altitude = -91
    return catalog


def names(targets):
    return [t["Name"] for t in targets]


def test_cluster_list(star_table):
    targets = ngc_targets()
    assert len({t["Name"] for t in targets}) == len({n for n, *_ in NGC_CLUSTERS}) == len(targets) == 28
    messier = star_table[np.char.startswith(star_table["TYC"].astype(str), "M")]
    for t in targets:
        assert 0 <= t["RAdeg"] < 360 and -30 < t["DEdeg"] < 90 and 2 < t["Vmag"] < 8
        assert renderer.font.getlength(t["Name"]) <= 200, t["Name"]
        off = np.hypot((messier["RAdeg"] - t["RAdeg"]) * np.cos(np.radians(t["DEdeg"])), messier["DEdeg"] - t["DEdeg"])
        assert off.min() > 0.2, t["Name"]


def test_deep_sky_list(all_up, star_table):
    listed = all_up.get_dsos(15)
    messier = [t for t in listed if not t["Name"].startswith("NGC")]
    assert len(messier) == len(MESSIER_KINDS) == 110 and len(listed) == 138
    rows = star_table[np.char.startswith(star_table["TYC"].astype(str), "M")]
    assert sorted((float(t["RAdeg"]), float(t["Vmag"])) for t in messier) == \
        sorted((float(r["RAdeg"]), float(r["Vmag"])) for r in rows)
    bright = names(all_up.get_dsos(4))
    assert bright.index(DOUBLE[1][0]) == bright.index(DOUBLE[0][0]) + 1 and OWL[0] not in bright
    assert OWL[0] in names(all_up.get_dsos(6.5))
    assert all_up.find_kind(OWL[0]) == ("cluster", False)
    assert not any("NGC" in n for n in names(all_up.get_bright_stars(5)))


def test_only_clusters_above_the_horizon(catalog):
    from utils import radec_to_altaz
    env = catalog.env
    up = {t["Name"] for t in ngc_targets()
          if radec_to_altaz([t["RAdeg"]], [t["DEdeg"]], env.astropy_time(), env.astropy_location)[0][0] > env.min_visible_altitude}
    assert {n for n in names(catalog.get_dsos(15)) if n.startswith("NGC")} == up
    env.min_visible_altitude = 91
    assert catalog.get_dsos(15) == []


def test_without_star_catalog(monkeypatch):
    from astronomy import catalog as catalog_mod
    from observation_context import Environment
    monkeypatch.setattr(catalog_mod, "load_stars", lambda: [])
    cat = catalog_mod.Catalog(Environment())
    cat.env.min_visible_altitude = -91
    assert len(cat.get_dsos(15)) == 28


# ---------- selecting ----------
def press(ui, keys):
    for key in keys:
        ui.current_screen().screen_input.controls[key]["press"]()


def test_choose_on_the_device(sim_ui, all_up):
    target = sim_ui.context.target_state
    for name, ra, dec, mag in (*DOUBLE, OWL):
        sim_ui.set_screen(ScreenState.TARGET_LIST)
        screen = sim_ui.current_screen()
        screen.selected_y = 0
        press(sim_ui, "L")
        assert screen.options[screen.selected_y] == "Deep Sky"
        press(sim_ui, "A")
        assert sim_ui.state_manager.state == ScreenState.TARGET_SELECT
        screen = sim_ui.current_screen()
        while screen.mag_limit < mag:
            assert name not in screen.names
            press(sim_ui, "D")
        for _ in range(len(screen.names)):
            if screen.names[screen.selected_y] == name:
                break
            press(sim_ui, "L")
        press(sim_ui, "A")
        assert (target.name, target.ra, target.dec, target.mag, target.kind) == (name, ra, dec, mag, "cluster")


def test_choose_in_the_web(sim_ui, all_up, tmp_path):
    from fastapi.testclient import TestClient
    from capture.capture_store import CaptureStore
    from capture.remote_imaging import ImagingController
    from config import SettingsStore
    from web.server import Services, create_app
    client = TestClient(create_app(Services(
        ctx=sim_ui.context, settings=SettingsStore(str(tmp_path / "s.json"), legacy_path=None), catalog=all_up,
        store=CaptureStore(str(tmp_path / "c")), imaging=ImagingController(lambda *a: None))))
    target = sim_ui.context.target_state
    for query, expected in (("owl", [OWL]), ("ngc 457", [OWL]), ("double", list(DOUBLE))):
        items = client.get("/api/targets", params={"type": "dsos", "mag": 15, "q": query}).json()["items"]
        found = [(i["name"], i["ra"], i["dec"], i["mag"]) for i in items if i["name"].startswith("NGC")]
        assert found == expected
        for name, ra, dec, mag in expected:
            for body in ({"name": name, "ra": ra, "dec": dec}, {"name": name}):
                target.set_target(None, None, "")
                assert client.post("/api/target", json=body).status_code == 200
                assert (target.name, target.ra, target.dec, target.mag, target.kind) == (name, ra, dec, mag, "cluster")


# ---------- star map ----------
def test_clusters_on_the_star_map(all_up):
    seen = {t["Name"]: t for t in all_up.search_by_coordinate(35.2, 57.13, radius=0.42, mag_limit=12)}
    assert {d[0] for d in DOUBLE} <= set(seen)
    assert [seen[d[0]]["map_label"] for d in DOUBLE] == ["NGC 869", "NGC 884"]
    assert not any("NGC" in n for n in names(all_up.search_by_coordinate(35.2, 57.13, radius=0.42, mag_limit=3)))
    assert OWL[0] in names(all_up.search_by_coordinate(19.9, 58.3, radius=0.42, mag_limit=12))
    assert "NGC 7789 Rose" in names(all_up.search_by_coordinate(0.1, 56.7, radius=0.6, mag_limit=12))   # across RA 0


# ---------- imaging, with the real stars around the cluster ----------
@pytest.fixture
def imaging(monkeypatch, tmp_path, star_table):
    def make(cluster, **kw):
        name, ra, dec, mag = cluster
        ras, decs = (np.ma.filled(star_table[c].astype(float), np.nan) for c in ("RAdeg", "DEdeg"))
        mags = np.ma.filled(star_table["Vmag"].astype(float), 99.0)
        near = (np.hypot((ras - ra) * np.cos(np.radians(dec)), decs - dec) < 0.4) & (mags < 11)
        stars = sorted(zip(ras[near], decs[near], mags[near]), key=lambda s: s[2])
        assert len(stars) > 10
        monkeypatch.setattr(test_pleiades, "STARS", tuple(stars))
        return test_pleiades.Session(monkeypatch, tmp_path, target=(ra, dec, name, "cluster"), **kw)
    return make


@pytest.mark.parametrize("cluster", [OWL, *DOUBLE], ids=lambda c: c[0][:7])
def test_cluster_is_stacked(imaging, cluster):
    r = imaging(cluster)
    r.place(0, 0)
    assert r.run(until=lambda: r.state.preview is not None and r.state.preview.stacked >= 5, limit=20)
    assert r.state.profile == "cluster"
    assert r.state.target_in_field and r.state.get_feedback().id == "ok"


@pytest.mark.parametrize("defocus", [0, 20])
@pytest.mark.parametrize("cluster", [OWL, DOUBLE[0]], ids=lambda c: c[0][:7])
def test_star_is_not_the_cluster_while_pushing(imaging, cluster, defocus):
    r = imaging(cluster, defocus=defocus)
    r.sweep((-60, 540), (120 / test_pleiades.ARCSEC, 0))
    marks = []
    r.run(6, until=lambda: marks.append(r.state.detection))
    assert len(marks) > 5 and not any(marks)
