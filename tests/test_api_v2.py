"""Contract tests with identical building codes in separate local data sets."""

import json

import httpx
import pandas as pd
import pytest

from enersight.api.app import crear_app
from enersight.api.servei import Servei
from enersight.comu.config import Config
from enersight.comu.emmagatzematge import desar_sql
from enersight.comu.portfolio import Portfolio

pytestmark = pytest.mark.anyio
ROOT = "/v2/sources"
BASE = ROOT + "/helsinki"
SERIES = BASE + "/buildings/ED-001/series"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def sources(tmp_path):
    result = {}
    for value, name in enumerate(("helsinki", "bdg2", "demo"), 1):
        cfg = Config(dades={"mode": name, "models": {"inici_prova": "2026-01-01"},
                            "rutes": {"sqlite": "db.sqlite", "informes": "reports",
                                      "dades_processades": "data"}}, arrel=tmp_path / name)
        db, proc, reports = (cfg.ruta(k) for k in ("sqlite", "dades_processades", "informes"))
        desar_sql(pd.DataFrame([dict(building_id="ED-001", us_principal="Office",
                                     timezone="Europe/Helsinki", superficie_m2=12, site_id="private")]),
                  "buildings", db)
        desar_sql(pd.DataFrame([dict(id=1, building_id="ED-001", inici="2026-01-01 23:00:00",
                                     fi="2026-01-02 02:00:00", hores=4, gravetat="critica",
                                     signe="exces", model="ridge", desviacio_max_sigma=5, exces_kwh=6)]), "alerts", db)
        stamps = pd.date_range("2026-01-01", periods=48, freq="h")
        pd.DataFrame(dict(timestamp=stamps, building_id="ED-001", consum_kwh=value)).to_parquet(
            proc / "readings.parquet")
        pd.DataFrame(dict(timestamp=stamps.delete(2), building_id="ED-001", real=value,
                          prediccio=0.5, model="ridge", conjunt="prova")).to_parquet(proc / "predictions.parquet")
        (reports / "seleccio_model.json").write_text(json.dumps({"model_seleccionat": "ridge"}))
        (reports / "metriques_per_edifici.csv").write_text("building_id,model,conjunt\nED-001,ridge,prova\n")
        result[name] = cfg
    return result


@pytest.fixture
async def client(sources, monkeypatch):
    monkeypatch.setenv("ENERSIGHT_API_KEY", "fixture-key")
    app = crear_app(Servei(sources["demo"]), sources=sources)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test",
                                 headers={"X-API-Key": "fixture-key"}) as session:
        yield session


async def test_catalog_access(client, sources):
    assert (await client.get(ROOT, headers={"X-API-Key": "wrong"})).status_code == 401
    assert (await client.get(ROOT + "/unknown/buildings")).status_code == 422
    catalog = (await client.get(ROOT)).json()
    assert len({s["run_id"] for s in catalog["sources"]}) == 3
    assert "fixture-key" not in str(catalog)
    Portfolio(sources["demo"]).selection.unlink()
    assert (await client.get(ROOT)).json()["unavailable"] == ["demo"]
    assert (await client.get(ROOT + "/demo/buildings")).status_code == 503
    assert (await client.get("/openapi.json")).status_code == 200


async def test_inventory_without_reading_predictions(client, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Inventory must not materialize a table")

    monkeypatch.setattr(pd, "read_parquet", forbidden)
    response = await client.get(BASE + "/buildings")
    assert response.json()["items"][0]["models"] == ["ridge"]
    assert "private" not in response.text


async def test_source_isolation_and_gaps(client):
    for value, source in enumerate(("helsinki", "bdg2", "demo"), 1):
        summary = (await client.get(f"{ROOT}/{source}/overview")).json()
        assert summary["actual_kwh"] == 47 * value
        assert summary["expected_hours"] == 48 and summary["hours"] == 47
        assert summary["alerts"] == summary["critical"] == 1
    daily = (await client.get(SERIES)).json()
    assert [row["hours"] for row in daily["items"]] == [23, 24]
    history = (await client.get(SERIES, params={"kind": "history", "resolution": "month"})).json()
    assert history["items"][0]["actual_kwh"] == 48
    assert history["items"][0]["predicted_kwh"] is None


async def test_revision_and_cursor(client, sources):
    params = {"resolution": "hour", "limit": 24}
    first = (await client.get(SERIES, params=params)).json()
    params["cursor"] = first["next_cursor"]
    last = (await client.get(SERIES, params=params)).json()
    assert len(last["items"]) == 23 and last["next_cursor"] is None
    assert last["items"][0]["timestamp"] > first["items"][-1]["timestamp"]
    assert (await client.get(SERIES, params=params | {"resolution": "day"})).status_code == 409
    assert (await client.get(SERIES.replace("helsinki", "demo"), params=params)).status_code == 409
    selection = Portfolio(sources["helsinki"]).selection
    selection.write_text(selection.read_text() + " ")
    assert (await client.get(SERIES, params=params)).status_code == 409
    assert (await client.get(BASE + "/overview", params={"run_id": first["run_id"]})).status_code == 409


async def test_episode_overlap(client):
    path = BASE + "/alerts"
    params = {"start": "2026-01-02", "building_id": "ED-001", "direction": "excess"}
    result = (await client.get(path, params=params)).json()
    assert result["total"] == 1 and result["items"][0]["start"] == "2026-01-01T23:00:00"
    assert (await client.get(path, params={"severity": "attention"})).json()["total"] == 0


async def test_filters(client):
    for query in ("model=no", "kind=history&model=ridge", "limit=5001", "resolution=no",
                  "start=2026-01-02&end=2026-01-01", "start=2025-01-01"):
        assert (await client.get(SERIES + "?" + query)).status_code == 422
    assert (await client.get(SERIES.replace("001", "999"))).status_code == 404


async def test_mid_query_change(client, monkeypatch):
    revisions = iter(["initial", "replacement"])
    monkeypatch.setattr(Portfolio, "revision", lambda _: next(revisions))
    assert (await client.get(BASE + "/overview")).status_code == 409


async def test_no_paired_hours(client, sources):
    path = Portfolio(sources["helsinki"]).predictions
    data = pd.read_parquet(path)
    data.loc[data.timestamp.dt.day == 2, "prediccio"] = float("nan")
    data.to_parquet(path)
    summary = (await client.get(BASE + "/overview?start=2026-01-02")).json()
    assert summary["actual_kwh"] is None and summary["wape_pct"] is None
    assert summary["hours"] == 0 and summary["expected_hours"] == 24


async def test_simulation_is_read_only(client, sources):
    repo = Portfolio(sources["helsinki"])
    repo.cfg.dades["alertes"] = dict(k_atencio=3, durada_atencio=3, k_critica=4, durada_critica=6)
    pred = pd.read_parquet(repo.predictions)
    pred["laborable"] = True
    pred["residu"] = 0.
    pred.loc[pred.timestamp.between("2026-01-01 23:00", "2026-01-02 02:00"), "residu"] = 3.2
    pred.to_parquet(repo.predictions)
    pd.DataFrame([dict(building_id="ED-001", model="ridge", laborable=True, sigma=1.)]).to_parquet(
        repo.predictions.parent / "sigma.parquet")
    snapshot = repo.db.read_bytes()
    params = {"run_id": repo.revision(), "start": "2026-01-02", "building_id": "ED-001"}
    thresholds = dict(attention=3, critical=4, min_hours=3, critical_hours=6)
    path = BASE + "/alert-simulations"
    original = await client.get(BASE + "/alerts?review=true")
    assert original.json()["items"][0]["sensitive"]
    response = await client.post(path, params=params, json=thresholds)
    assert response.json()["items"][0]["hours"] == 4
    strict = await client.post(path, params=params, json=thresholds | {"attention": 3.25})
    assert strict.json()["items"] == []
    assert snapshot == repo.db.read_bytes()
    assert original.json() == (await client.get(BASE + "/alerts?review=true")).json()


async def test_invalid_simulation_and_unsupported_source(client, sources):
    params = {"run_id": Portfolio(sources["helsinki"]).revision()}
    path = BASE + "/alert-simulations"
    thresholds = dict(attention=3, critical=4, min_hours=3, critical_hours=6)
    for bad in [{"critical": 3}, {"attention": 0}, {"critical_hours": 2}, {"min_hours": 1.5}]:
        assert (await client.post(path, params=params, json=thresholds | bad)).status_code == 422
    assert (await client.post(path, params=params, json=thresholds, headers={"X-API-Key": "x"})).status_code == 401
    assert (await client.post(path, params={"run_id": "old"}, json=thresholds)).status_code == 409
    assert (await client.post(path, params=params, json=thresholds)).status_code == 404
    assert (await client.get(BASE + "/buildings/ED-001/explanations",
                             params=params | {"episode_id": 1})).status_code == 404


async def test_monitoring_contract(client, sources):
    repo = Portfolio(sources["helsinki"])
    repo.cfg.dades["deriva"] = {"finestra_dies": 2, "min_dies": 2}
    repo.metrics.write_text("building_id,model,conjunt,n,wape,cv_rmse,mae,rmse,nmbe\n"
                            "ED-001,ridge,prova,47,50,51,0.5,0.5,50\n"
                            "ED-001,ridge,validacio,24,17,18,0.17,0.17,17\n")
    models = (await client.get(BASE + "/models")).json()
    assert models["selected"] == "ridge" and not models["weights"]
    assert {s["split"]: s["median"]["wape"] for s in models["scores"]} == {"test": 50, "validation": 17}
    drift = (await client.get(BASE + "/drift")).json()
    assert drift["hours"] == 47 and drift["actual_mean"] == 1 and drift["forecast_mean"] == .5
    assert drift["history"][0]["rolling"] is None
    assert drift["history"][1]["rolling"] == 50
    assert drift["buildings"][0]["threshold"] == 25.5 and drift["buildings"][0]["review"]
    assert (await client.get(BASE + "/drift?model=unknown")).status_code == 422
    for path in ("quality", "drift", "models", "runs"):
        assert (await client.get(BASE + "/" + path, headers={"X-API-Key": "wrong"})).status_code == 401
    assert (await client.get(BASE + "/models?building_id=ED-999")).status_code == 404
    assert (await client.get(BASE + "/quality?run_id=stale")).status_code == 409


async def test_quality_and_latest_attempt(client, sources):
    cfg = sources["helsinki"]
    cfg.dades["rutes"]["logs"] = "logs"
    assert (await client.get(BASE + "/runs")).json()["status"] == "unknown"
    path = cfg.ruta("logs") / "darrera_execucio.json"
    log = dict(data="2026-01-03T10:00:00", segons_totals=2,
               etapes=[dict(etapa="ingesta", segons=2, estat="ok")])
    path.write_text(json.dumps(log))
    assert (await client.get(BASE + "/runs")).json()["status"] == "partial"
    log["etapes"][0]["estat"] = "error: private file"
    path.write_text(json.dumps(log))
    res = await client.get(BASE + "/runs")
    assert res.json()["status"] == "failed" and "private" not in res.text
    repo = Portfolio(cfg)
    df = pd.read_parquet(repo.readings)
    df["qualitat"] = "ok"
    df.loc[0, "qualitat"] = "interpolat"
    df["consum_kwh"] = df.consum_kwh.astype(float)
    df.loc[1, "consum_kwh"] = float("nan")
    df.to_parquet(repo.readings)
    report = repo.metrics.parent
    (report / "informe_neteja.csv").write_text("building_id,files,R4_interpolats,R5_buits_finals\nED-001,48,1,1\n")
    (report / "validacio_variables.json").write_text(json.dumps([
        dict(comprovacio="Consum objectiu", estat="AVIS", detall="private")]))
    res = await client.get(BASE + "/quality")
    assert "private" not in res.text
    b = res.json()["buildings"][0]
    assert b["consistent"] and b["missing"] == b["interpolated"] == 1
    assert res.json()["checks"][0]["status"] == "warning"
