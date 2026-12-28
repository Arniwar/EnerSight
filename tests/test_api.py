"""
Proves de l'API REST de prediccions (RF14).
Responsables: Ian Flores Fernández (app) i Ainoa Piudo Cabello (servei)

Es crea un directori de dades mínim i temporal amb el mateix format que deixa el
pipeline. Les proves del servei no necessiten FastAPI; les de l'aplicació HTTP
s'ometen si FastAPI no està instal·lat.

Execució:  pytest tests/test_api.py -q
"""

import json

import numpy as np
import pandas as pd
import pytest

from enersight.api.servei import ErrorPeticio, NoTrobat, SenseDades, Servei
from enersight.comu.config import Config
from enersight.comu.emmagatzematge import desar_sql, escriure_taula

CLAU = "clau-de-prova-123"


@pytest.fixture
def cfg(tmp_path):
    return Config(dades={
        "versio": "1.0.0",
        "rutes": {"dades_processades": "data/processed", "informes": "data/informes",
                  "sqlite": "data/enersight.db", "models": "data/models"},
        "api": {"max_files_resposta": 48},
        "deriva": {"finestra_dies": 30, "min_dies": 1},
    }, arrel=tmp_path)


@pytest.fixture
def cfg_amb_dades(cfg):
    proc, inf, db = cfg.ruta("dades_processades"), cfg.ruta("informes"), cfg.ruta("sqlite")
    ts = pd.date_range("2017-10-01", periods=72, freq="h")
    files = []
    for e in ("ED-001", "ED-002"):
        for model in ("ridge", "xgboost"):
            real = 100 + 10 * np.sin(np.arange(72) / 4)
            files.append(pd.DataFrame({"building_id": e, "timestamp": ts, "model": model, "conjunt": "prova",
                                       "prediccio": real * 0.95, "real": real, "residu": real * 0.05, "laborable": True}))
    escriure_taula(pd.concat(files), proc / "predictions.parquet")
    escriure_taula(pd.DataFrame({"building_id": ["ED-001"], "laborable": [True], "sigma": [1.0]}), proc / "sigma.parquet")
    (inf / "seleccio_model.json").write_text(json.dumps({"model_seleccionat": "ridge"}), encoding="utf-8")
    pd.DataFrame({"model": ["ridge", "xgboost"], "edificis": [2, 2], "cv_rmse_mediana": [17.2, 13.5],
                  "pct_compleix_ashrae": [80.0, 80.0]}).to_csv(inf / "resum_prova.csv", index=False)
    pd.DataFrame({"building_id": ["ED-001", "ED-002"], "model": "ridge", "conjunt": "validacio",
                  "mape": [5.0, 5.0]}).to_csv(inf / "metriques_per_edifici.csv", index=False)
    pd.DataFrame({"building_id": ["ED-001"], "completitud_final": [0.98]}).to_csv(inf / "informe_neteja.csv", index=False)
    desar_sql(pd.DataFrame({"building_id": ["ED-001", "ED-002"], "site_id": ["Rat", "Fox"],
                            "us_principal": ["Education", "Office"]}), "buildings", db)
    desar_sql(pd.DataFrame({"building_id": ["ED-001", "ED-002"], "id_original": ["Rat_education_Nom", "Fox_office_Nom"]}),
              "map_ids", db)
    desar_sql(pd.DataFrame({"building_id": ["ED-001", "ED-001"], "inici": ["2017-10-02 01:00:00", "2017-10-02 20:00:00"],
                            "fi": ["2017-10-02 06:00:00", "2017-10-02 23:00:00"], "hores": [6, 4],
                            "gravetat": ["critica", "atencio"], "signe": ["exces", "exces"],
                            "desviacio_max_sigma": [5.1, 3.4], "exces_kwh": [120.0, 40.0], "model": "ridge"}),
              "alerts", db)
    return cfg


# ----------------------------------------------------------------- servei
def test_salut_sense_dades(cfg):
    assert Servei(cfg).salut()["estat"] == "sense_dades"
    with pytest.raises(SenseDades):
        Servei(cfg).edificis()


def test_pipeline_incomplet_no_anuncia_dades_disponibles(cfg_amb_dades):
    (cfg_amb_dades.ruta("informes") / "resum_prova.csv").unlink()
    servei = Servei(cfg_amb_dades)
    assert not servei.salut()["dades_disponibles"]
    with pytest.raises(SenseDades):
        servei.resum_models()


def test_edificis_no_exposen_identificadors_originals(cfg_amb_dades):
    edificis = Servei(cfg_amb_dades).edificis()
    assert [e["building_id"] for e in edificis] == ["ED-001", "ED-002"]
    assert "Nom" not in json.dumps(edificis)          # RNF05: mai el nom original de BDG2


def test_prediccions_per_defecte_usen_el_model_seleccionat(cfg_amb_dades):
    r = Servei(cfg_amb_dades).prediccions("ED-001", "2017-10-01", "2017-10-01")
    assert r["model"] == "ridge" and r["files"] == 24 and not r["retallat"]
    assert set(r["dades"][0]) == {"timestamp", "real", "prediccio", "residu"}


def test_prediccions_es_retallen_al_limit(cfg_amb_dades):
    r = Servei(cfg_amb_dades).prediccions("ED-001")
    assert r["files"] == 48 and r["retallat"]


@pytest.mark.parametrize("edifici, error", [("ED-1", ErrorPeticio), ("'; DROP TABLE alerts;--", ErrorPeticio),
                                           ("ED-999", NoTrobat)])
def test_edifici_no_valid(cfg_amb_dades, edifici, error):
    with pytest.raises(error):
        Servei(cfg_amb_dades).prediccions(edifici)


def test_dates_i_model_no_valids(cfg_amb_dades):
    s = Servei(cfg_amb_dades)
    with pytest.raises(ErrorPeticio):
        s.prediccions("ED-001", inici="ahir")
    with pytest.raises(ErrorPeticio):
        s.prediccions("ED-001", inici="2017-10-03", fi="2017-10-01")
    with pytest.raises(ErrorPeticio):
        s.prediccions("ED-001", model="xarxa_neuronal")


def test_alertes_filtrades_per_gravetat(cfg_amb_dades):
    s = Servei(cfg_amb_dades)
    assert s.alertes("ED-001")["total"] == 2
    assert s.alertes("ED-001", "critica")["total"] == 1
    with pytest.raises(ErrorPeticio):
        s.alertes("ED-001", "urgent")


def test_resum_models(cfg_amb_dades):
    r = Servei(cfg_amb_dades).resum_models()
    assert r["model_seleccionat"] == "ridge"
    assert {m["model"] for m in r["models"]} == {"ridge", "xgboost"}
    assert r["edificis_a_reentrenar"] == []          # MAPE 5 % < llindar de 20 %


# ----------------------------------------------------------------- aplicació HTTP
@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client(cfg_amb_dades, monkeypatch):
    pytest.importorskip("fastapi")
    import httpx

    from enersight.api.app import crear_app
    monkeypatch.setenv("ENERSIGHT_API_KEY", CLAU)
    transport = httpx.ASGITransport(app=crear_app(Servei(cfg_amb_dades)))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as sessio:
        yield sessio


@pytest.mark.anyio
async def test_http_salut_es_publica(client):
    assert (await client.get("/salut")).json()["estat"] == "ok"


@pytest.mark.anyio
async def test_explicacio_protegida_i_font_sense_shap(client):
    ruta = "/edificis/ED-001/explicacio"
    h = {"X-API-Key": CLAU}
    params = {"hora": "2026-11-18T11:00"}
    assert (await client.get(ruta, params=params)).status_code == 401
    assert (await client.get(ruta, headers=h, params=params)).status_code == 404
    for hora in ("NaT", "2026-11-18T11:30", "2026-02-31T12:00", "2026-10-10"):
        assert (await client.get(ruta, headers=h, params={"hora": hora})).status_code == 422
    assert (await client.get("/edificis/ED-001/alertes?explicar=true", headers=h)).status_code == 404


@pytest.mark.anyio
async def test_explicacio_helsinki(client, cfg_amb_dades):
    cfg_amb_dades.dades["mode"] = "helsinki"
    proc = cfg_amb_dades.ruta("dades_processades")
    pred = pd.read_parquet(proc / "predictions.parquet").query("model == 'xgboost' and building_id == 'ED-001'")
    directori = proc / "shap"
    directori.mkdir()
    ruta = directori / "ED-001.parquet"
    shap = pd.DataFrame(dict(timestamp=pred.timestamp, prediccion=pred.prediccio, consum_kwh=pred.real,
                             base=90., ajuste_cero=0., respaldo=False, sin_respaldo=pred.prediccio,
                             lag7=np.nan, shap_lag7=pred.prediccio-90.))
    shap.to_parquet(ruta)
    h = {"X-API-Key": CLAU}
    url = "/edificis/ED-001/explicacio?hora="
    r = await client.get(url + "2017-10-01T00:00", headers=h)
    assert r.status_code == 200 and r.json()["contribucions"][0]["valor"] is None
    assert r.json()["base"] + r.json()["contribucions"][0]["kwh"] == pytest.approx(r.json()["prediccio"])
    assert (await client.get(url + "2017-10-05T00:00", headers=h)).status_code == 404
    shap.assign(prediccion=0.).to_parquet(ruta)
    assert (await client.get(url + "2017-10-01T00:00", headers=h)).status_code == 503


@pytest.mark.anyio
async def test_http_sense_clau_o_amb_clau_incorrecta_retorna_401(client):
    assert (await client.get("/edificis")).status_code == 401
    assert (await client.get("/edificis", headers={"X-API-Key": "dolenta"})).status_code == 401


@pytest.mark.anyio
async def test_http_sense_clau_configurada_falla_tancat(client, monkeypatch):
    monkeypatch.delenv("ENERSIGHT_API_KEY")
    assert (await client.get("/edificis", headers={"X-API-Key": CLAU})).status_code == 503


@pytest.mark.anyio
async def test_http_amb_clau_correcta(client):
    h = {"X-API-Key": CLAU}
    assert (await client.get("/edificis", headers=h)).status_code == 200
    assert (await client.get("/edificis/ED-001/prediccions?inici=2017-10-01&fi=2017-10-01", headers=h)).json()["files"] == 24
    assert (await client.get("/edificis/ED-999/alertes", headers=h)).status_code == 404
    assert (await client.get("/edificis/ED-001/alertes?gravetat=urgent", headers=h)).status_code == 422
    assert (await client.get("/models/resum", headers=h)).json()["model_seleccionat"] == "ridge"
