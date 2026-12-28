"""Experimento retrospectivo, sin modificar los resultados del panel. Ejecutar con PYTHONPATH=src."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from enersight.comu.config import carregar_config
from enersight.ingesta.helsinki import HORAS
from enersight.models.candidats import crear_model
from enersight.models.metriques import cv_rmse, wape
from enersight.models.preparacio import files_valides, particio_temporal
from enersight.variables.features import VARIABLES_MODEL, BASE_CALEFACCIO, BASE_REFRIGERACIO

SALIDA = Path("reports/fase2/horario")
CORTE = pd.Timestamp("2026-05-01 03:00")


def escenarios(raw):
    datos = json.loads((raw / "open_meteo_20231231_20261130.json").read_bytes())
    clima = pd.DataFrame(datos["hourly"])
    clima.index = pd.to_datetime(clima.pop("time"), utc=True)
    clima = clima.rename(columns={"temperature_2m": "temperatura", "relative_humidity_2m": "humitat",
                                  "shortwave_radiation": "radiacio", "precipitation": "precipitacio"})
    for nombre, salto, zona in [("actual", 0, "Europe/Helsinki"), ("intervalo", 0, "Europe/Helsinki"),
                                 ("anterior", -1, "Europe/Helsinki"), ("posterior", 1, "Europe/Helsinki"),
                                 ("fija", 0, "Etc/GMT-2")]:
        df = clima.shift(-salto)
        if nombre == "intervalo":
            cols = ["radiacio", "precipitacio"]
            df[cols] = df[cols].shift(-1)
        df.index = df.index.tz_convert(zona).tz_localize(None)
        df = df.groupby(level=0).mean().reindex(HORAS).interpolate(limit=1)
        assert not df.isna().any().any()
        df["hdh"] = (BASE_CALEFACCIO - df.temperatura).clip(lower=0)
        df["cdh"] = (df.temperatura - BASE_REFRIGERACIO).clip(lower=0)
        df["temp_mitjana_24h"] = df.temperatura.rolling(24, min_periods=1).mean()
        yield nombre, df


def comparar(edificio, base, climas, cfg, semilla):
    resultados = []
    assert pd.DatetimeIndex(base.timestamp).equals(HORAS)
    for escenario, clima in climas.items():
        if escenario == "actual":
            np.testing.assert_allclose(base[clima.columns].values, clima.values, atol=1e-8)
        datos = base.copy()
        datos[clima.columns] = clima.values
        p = particio_temporal(files_valides(datos, VARIABLES_MODEL), cfg["inici_prova"], cfg["setmanes_validacio"])
        for modelo in (["ridge", "xgboost"] if escenario in {"actual", "intervalo"} else ["ridge"]):
            for periodo, train, test in [("val", p.entrenament_curt, p.validacio), ("test", p.entrenament, p.prova)]:
                pred = crear_model(modelo, cfg, semilla).ajustar(train).predir(test)
                cortes = {periodo: np.ones(len(test), dtype=bool)}
                if periodo == "test":
                    cortes.update(antes=test.timestamp < CORTE, despues=test.timestamp >= CORTE)
                for tramo, mask in cortes.items():
                    y = test.consum_kwh.to_numpy()[mask]
                    resultados.append(dict(edificio=edificio, modelo=modelo, escenario=escenario,
                                           tramo=tramo, n=len(y), cv=cv_rmse(y, pred[mask]),
                                           wape=wape(y, pred[mask])))
    return resultados


if __name__ == "__main__":
    cfg = carregar_config(mode="helsinki", crear_directoris=False)
    base = pd.read_parquet(cfg.ruta("dades_processades") / "features.parquet")
    climas = dict(escenarios(cfg.ruta("dades_brutes")))
    grupos = Parallel(n_jobs=6)(delayed(comparar)(e, df, climas, cfg["models"], cfg.llavor)
                                for e, df in base.groupby("building_id"))
    tabla = pd.DataFrame([fila for grupo in grupos for fila in grupo])
    assert tabla.groupby(["edificio", "tramo"]).n.nunique().eq(1).all()
    SALIDA.mkdir(parents=True, exist_ok=True)
    tabla.to_csv(SALIDA / "horario.csv", index=False)
    print(tabla.groupby(["modelo", "escenario", "tramo"])[["cv", "wape"]].median().round(4))
