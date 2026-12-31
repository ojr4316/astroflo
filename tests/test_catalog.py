""" Star catalog with and without the (optional) ephemeris data files """
import os
from types import SimpleNamespace

import numpy as np
import pytest

from astronomy import catalog as catalog_mod
from observation_context import Environment

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture
def stars(star_table):
    return star_table


def make_catalog(monkeypatch, stars, ephemeris, asteroids=None):
    monkeypatch.setattr(catalog_mod, "load_stars", lambda: stars)
    monkeypatch.setattr(catalog_mod, "ephemeris_file", ephemeris)
    monkeypatch.setattr(catalog_mod, "asteroids_file", asteroids or ephemeris + ".missing")
    return catalog_mod.Catalog(Environment())


def test_missing_ephemeris_disables_planets(monkeypatch, stars, tmp_path, capsys):
    missing = str(tmp_path / "de440s.bsp")
    cat = make_catalog(monkeypatch, stars, missing)
    out = capsys.readouterr().out
    assert "de440s.bsp" in out and "not found" in out
    assert not cat.has_ephemeris
    assert cat.get_solar_system() == []
    assert cat.get_current_position("JUPITER") is None
    assert not os.path.exists(missing)  # never downloaded


def test_stars_work_without_ephemeris(monkeypatch, stars, tmp_path):
    cat = make_catalog(monkeypatch, stars, str(tmp_path / "none.bsp"))
    vega = (279.23, 38.78)
    nearby = cat.search_by_coordinate(*vega, radius=1.0, mag_limit=6)
    assert any("Vega" in str(t["Name"]) or t["Vmag"] < 0.5 for t in nearby)
    assert len(cat.get_bright_stars(3)) > 0


def test_corrupt_ephemeris_disables_planets(monkeypatch, stars, tmp_path, capsys):
    bad = tmp_path / "de440s.bsp"
    bad.write_bytes(b"garbage")
    cat = make_catalog(monkeypatch, stars, str(bad))
    assert not cat.has_ephemeris and "Could not load" in capsys.readouterr().out


@pytest.mark.requires_ephemeris
def test_planets_with_real_ephemeris(monkeypatch, stars):
    cat = make_catalog(monkeypatch, stars, os.path.join(ROOT, "data", "de440s.bsp"),
                       os.path.join(ROOT, "data", "sb441-n16.bsp"))
    assert cat.has_ephemeris
    jupiter = cat.get_current_position("JUPITER")
    assert 0 <= jupiter["RAdeg"] < 360 and -30 < jupiter["DEdeg"] < 30
    assert {"MOON", "SUN", "MARS"} <= set(cat.get_current_positions())  # all positions, visible or not
    for target in cat.get_solar_system():  # only what is above the horizon now
        assert target["is_planet"] and 0 <= target["RAdeg"] < 360


def test_all_messier_objects_have_a_kind(stars):
    assert set(catalog_mod.MESSIER_KINDS) == {f"M{n}" for n in range(1, 111)}
    assert sum(len(v) for v in catalog_mod._MESSIER.values()) == 110  # none listed twice
    rows = [r for r in stars["TYC"].astype(str) if r.startswith("M")]
    assert {r.strip() for r in rows} == set(catalog_mod.MESSIER_KINDS)


def test_target_kinds(monkeypatch, stars, tmp_path):
    cat = make_catalog(monkeypatch, stars, str(tmp_path / "none.bsp"))
    assert cat.find_kind("SATURN") == ("planet", True)
    assert cat.find_kind("Moon") == ("moon", True)
    assert cat.find_kind("Andromeda Galaxy") == cat.find_kind("m31") == ("galaxy", False)
    assert cat.find_kind("M13") == ("cluster", False)
    assert cat.find_kind("M42") == ("nebula", False)
    assert cat.find_kind("Vega") == cat.find_kind("RA 1 Dec 2") == cat.find_kind("--") == ("star", False)


def test_target_lists_carry_the_kind(monkeypatch, stars, tmp_path):
    cat = make_catalog(monkeypatch, stars, str(tmp_path / "none.bsp"))
    cat.env.min_visible_altitude = -91
    dsos = {t["Name"]: t["kind"] for t in cat.get_dsos(15)}
    assert dsos["Andromeda Galaxy"] == "galaxy" and dsos["Hercules Cluster"] == "cluster"
    assert {t["kind"] for t in cat.get_bright_stars(2)} == {"star"}
    monkeypatch.setattr(cat, "get_current_positions", lambda: {
        "SATURN": {"RAdeg": 1.0, "DEdeg": 2.0, "kind": "planet"}, "MOON": {"RAdeg": 1.0, "DEdeg": 2.0, "kind": "moon"}})
    assert {t["Name"]: (t["kind"], t["moving"]) for t in cat.get_solar_system()} == {
        "SATURN": ("planet", True), "MOON": ("moon", True)}


def test_every_messier_object_has_a_position(star_table):
    names = np.char.strip(star_table["TYC"].astype(str))
    for i in range(1, 111):
        row, = np.flatnonzero(names == f"M{i}")
        ra, dec = star_table["RAdeg"][row], star_table["DEdeg"][row]
        assert not np.ma.is_masked(ra) and 0 <= ra < 360 and not np.ma.is_masked(dec) and abs(dec) <= 90, f"M{i}"
    for name, position in (("M45", (56.75, 24.117)), ("M40", (185.55, 58.083)), ("M102", (226.623, 55.763))):
        row, = np.flatnonzero(names == name)
        assert (star_table["RAdeg"][row], star_table["DEdeg"][row]) == position


def test_pleiades_on_the_device_and_in_the_web(sim_ui, catalog, tmp_path):
    from fastapi.testclient import TestClient
    from capture.capture_store import CaptureStore
    from capture.remote_imaging import ImagingController
    from config import SettingsStore
    from hardware.state import ScreenState
    from observation_context import CatalogType
    from web.server import Services, create_app
    catalog.env.min_visible_altitude = -91     # as if all of it were up
    target = sim_ui.context.target_state
    target.catalog_filter = CatalogType.DSOS
    sim_ui.set_screen(ScreenState.TARGET_SELECT)
    screen = sim_ui.current_screen()
    screen.build_options()
    screen.selected_y = [o["Name"] for o in screen.options].index("Pleiades")
    screen.select()
    assert (target.name, target.kind, target.mag) == ("Pleiades", "cluster", 1.0)
    assert (target.ra, target.dec) == pytest.approx((56.75, 24.12), abs=0.01)

    target.set_target(None, None, "")
    client = TestClient(create_app(Services(
        ctx=sim_ui.context, settings=SettingsStore(str(tmp_path / "s.json"), legacy_path=None), catalog=catalog,
        store=CaptureStore(str(tmp_path / "c")), imaging=ImagingController(lambda *a: None))))
    item, = client.get("/api/targets", params={"type": "dsos", "mag": 15, "q": "pleiades"}).json()["items"]
    assert client.post("/api/target", json={k: item[k] for k in ("name", "ra", "dec")}).status_code == 200
    assert (target.name, target.kind, target.mag) == ("Pleiades", "cluster", 1.0)


def test_target_set_at_start(star_table):
    import main
    from observation_context import TargetState
    target = TargetState()
    rows = star_table[np.char.strip(star_table["TYC"].astype(str)) == "M45"]
    main.try_set_target(SimpleNamespace(search_by_name=lambda *a: rows), target, "Pleiades")
    assert (target.kind, target.mag) == ("cluster", 1.0)
    jupiter = {"Name": "JUPITER", "RAdeg": 1.0, "DEdeg": 2.0, "Vmag": -2.5, "kind": "planet"}
    main.try_set_planet(SimpleNamespace(get_current_position=lambda name: jupiter), target, "JUPITER")
    assert (target.kind, target.mag, target.moving) == ("planet", -2.5, True)
    for unknown in (None, np.ma.masked, float("nan")):
        target.set_target(1.0, 2.0, "x", mag=unknown)
        assert target.mag is None
