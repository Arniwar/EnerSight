"""Experimentos pareados en Helsinki. Ejecutar con PYTHONPATH=src."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from enersight.comu.config import carregar_config
from enersight.models.candidats import crear_model
from enersight.models.metriques import cv_rmse, wape
from enersight.models.preparacio import files_valides
from enersight.variables.experimentals import candidatas
from enersight.variables.features import VARIABLES_MODEL

SEMILLAS = (42, 17, 73, 101, 2026)


def variantes(escuela):
    base = VARIABLES_MODEL
    corta = [c for c in base if c != "consum_mitja_28d"]
    vacaciones = ["vacaciones"] if escuela else []
    actividad = ["actividad", "preapertura"]
    historia = ["lag7", "lag14", "tendencia"]
    return {"base": base, "sin_media": corta, "vacaciones": base + vacaciones,
            "actividad": base + actividad, "retardos": base + historia,
            "conjunto": corta + vacaciones + actividad + historia}


def medir(df, ref, cfg, periodo):
    df = candidatas(df)
    # Se conservan las mismas filas. XGBoost admite huecos en los nuevos retardos.
    df = files_valides(df, VARIABLES_MODEL)
    escuela = df.us_principal.iloc[0] == "Education"
    variantes_modelo = variantes(escuela)
    cortes = (pd.date_range("2025-01-01", "2026-01-01", freq="QS") if periodo == 2025
              else pd.to_datetime(["2026-01-01", "2026-12-01"]))
    filas = []
    for inicio, fin in zip(cortes, cortes[1:]):
        tr = df[df.timestamp < inicio]
        ev = df[(df.timestamp >= inicio) & (df.timestamp < fin)]
        guardado = ref[(ref.timestamp >= inicio) & (ref.timestamp < fin)].sort_values("timestamp")
        np.testing.assert_array_equal(ev.timestamp.to_numpy(), guardado.timestamp.to_numpy())
        y = ev.consum_kwh.to_numpy()
        np.testing.assert_allclose(y, guardado.prediccio + guardado.residu, atol=1e-8, rtol=0)
        for semilla in (SEMILLAS if periodo == 2026 else [42]):
            for caso, cols in variantes_modelo.items():
                if caso == "vacaciones" and not escuela:
                    pred = original
                else:
                    m = crear_model("xgboost", cfg["models"], semilla).estimador
                    m.fit(tr[cols], tr.consum_kwh)
                    pred = m.predict(ev[cols]).clip(min=0)
                if caso == "base":
                    original = pred
                    if semilla == 42:
                        np.testing.assert_allclose(pred, guardado.prediccio, atol=1e-8, rtol=0)
                grupos = {"total": np.ones(len(y), dtype=bool)}
                if escuela:
                    grupos["receso"] = ev.vacaciones.eq(1).to_numpy()
                    grupos["ordinario"] = ~grupos["receso"]
                for tramo, mask in grupos.items():
                    if not mask.any() or y[mask].sum() == 0:
                        continue
                    cv = cv_rmse(y[mask], pred[mask])
                    wa = wape(y[mask], pred[mask])
                    filas.append(dict(edificio=df.building_id.iloc[0], uso=df.us_principal.iloc[0],
                                      inicio=inicio.date(), semilla=semilla, tramo=tramo, variante=caso,
                                      n=int(mask.sum()), cv=cv, wape=wa,
                                      delta_cv=cv-cv_rmse(y[mask], original[mask]),
                                      delta_wape=wa-wape(y[mask], original[mask])))
    return filas


def resumir(tabla):
    # Una sola contribución por edificio independientemente del número de semillas.
    centros = tabla.groupby(["inicio", "tramo", "variante", "edificio"], sort=False).agg(
        n=("n", "first"), cv=("cv", "median"), wape=("wape", "median"),
        delta_cv=("delta_cv", "median"), delta_wape=("delta_wape", "median")).reset_index()
    return centros.groupby(["inicio", "tramo", "variante"], sort=False).agg(
        edificios=("edificio", "size"), horas=("n", "sum"), cv=("cv", "median"),
        wape=("wape", "median"), delta_cv=("delta_cv", "median"), delta_wape=("delta_wape", "median"),
        mejoran=("delta_cv", lambda x: (x < -1e-8).sum())).reset_index()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datos", type=Path, default=Path("data"))
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()
    ruta = args.datos / "helsinki/processed"
    salida = Path("reports/fase3/bloque32")
    salida.mkdir(parents=True, exist_ok=True)
    cfg = carregar_config(mode="helsinki", crear_directoris=False)
    # Reproducir la referencia de v1.2 antes del ajuste de 3.4.
    cfg["models"].pop("perfil_helsinki", None)
    cfg["models"]["xgboost"] = dict(n_estimators=400, max_depth=6, learning_rate=0.05)
    base = pd.read_parquet(ruta / "features.parquet", columns=["timestamp", "building_id", "us_principal",
                                                              "consum_kwh", *VARIABLES_MODEL])
    for periodo, fichero in [(2025, "residus_calibracio"), (2026, "predictions")]:
        ref = pd.read_parquet(ruta / f"{fichero}.parquet", filters=[("model", "=", "xgboost")])
        resultados = Parallel(n_jobs=args.jobs, verbose=10)(
            delayed(medir)(g, ref[ref.building_id == e], cfg, periodo) for e, g in base.groupby("building_id"))
        tabla = pd.DataFrame([fila for lote in resultados for fila in lote])
        tabla.to_csv(salida / f"detalle_{periodo}.csv", index=False)
        resumen = resumir(tabla)
        resumen.to_csv(salida / f"resumen_{periodo}.csv", index=False, float_format="%.6f")
        print(resumen[resumen.tramo == "total"].to_string(index=False), flush=True)
