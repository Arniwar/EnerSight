"""Ablación temporal de las variables de EnerSight. Ejecutar con PYTHONPATH=src."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from enersight.comu.config import carregar_config
from enersight.models.candidats import crear_model
from enersight.models.metriques import cv_rmse, wape
from enersight.models.preparacio import files_valides, particio_temporal
from enersight.variables.features import VARIABLES_HISTORIC, VARIABLES_MODEL

GRUPOS = {
    "calendario": ["hora", "dia_setmana", "cap_setmana", "festiu", "laborable", "mes",
                   "hora_sin", "hora_cos", "dow_sin", "dow_cos", "doy_sin", "doy_cos"],
    "meteorologia": ["temperatura", "humitat", "radiacio", "precipitacio", "cdh", "hdh", "temp_mitjana_24h"],
    "historial": VARIABLES_HISTORIC,
}


def variantes(individuales):
    grupos = [c for cols in GRUPOS.values() for c in cols]
    if sorted(grupos) != sorted(VARIABLES_MODEL) or len(set(grupos)) != len(grupos):
        raise ValueError("Revisar grupos de variables")
    yield "completo", VARIABLES_MODEL
    retirar = dict(GRUPOS)
    if individuales:
        retirar.update({c: [c] for c in VARIABLES_MODEL})
    for nombre, quitar in retirar.items():
        yield nombre, [c for c in VARIABLES_MODEL if c not in quitar]


def evaluar(edificio, datos, referencia, modelo, cfg, semilla):
    # Filtrar una sola vez. Una ablación no puede recuperar horas sin historial.
    datos = files_valides(datos.sort_values("timestamp"), VARIABLES_MODEL)
    p = particio_temporal(datos, cfg["inici_prova"], cfg["setmanes_validacio"])
    filas = []
    for periodo, tr, ev in [("validacio", p.entrenament_curt, p.validacio), ("prova", p.entrenament, p.prova)]:
        ref = referencia[referencia.conjunt == periodo].sort_values("timestamp")
        if tr.empty or ev.empty or tr.timestamp.max() >= ev.timestamp.min():
            raise ValueError(f"{edificio}: partición inválida")
        np.testing.assert_array_equal(ev.timestamp.to_numpy(), ref.timestamp.to_numpy())
        y = ev.consum_kwh.to_numpy()
        np.testing.assert_array_equal(y, ref.real.to_numpy())
        for sin, cols in variantes(periodo == "prova"):
            estimador = crear_model(modelo, cfg, semilla).estimador
            estimador.fit(tr[cols], tr.consum_kwh)
            pred = np.clip(estimador.predict(ev[cols]), 0, None)
            if sin == "completo":
                np.testing.assert_allclose(pred, ref.prediccio, atol=1e-8, rtol=0)
                cv0, w0 = cv_rmse(y, pred), wape(y, pred)
            cv, w = cv_rmse(y, pred), wape(y, pred)
            if not np.isfinite([cv, w]).all():
                raise ValueError(f"{edificio}: métrica inválida")
            filas.append(dict(edificio=edificio, modelo=modelo, periodo=periodo, sin=sin,
                              n_train=len(tr), n=len(ev), cv=cv, wape=w,
                              delta_cv=cv-cv0, delta_wape=w-w0))
    return filas


def resumen(detalle):
    return detalle.groupby(["modelo", "periodo", "sin"], sort=False).agg(
        edificios=("edificio", "nunique"), horas=("n", "sum"), cv=("cv", "median"),
        wape=("wape", "median"), delta_cv=("delta_cv", "median"),
        delta_wape=("delta_wape", "median"), empeoran=("delta_cv", lambda x: (x > 1e-8).sum()),
        mejoran=("delta_cv", lambda x: (x < -1e-8).sum())).reset_index()


def ejecutar(base, fuente, destino, jobs):
    cfg = carregar_config(mode=fuente, crear_directoris=False)
    # Reproducir la referencia de v1.2 antes del ajuste de 3.4.
    cfg["models"].pop("perfil_helsinki", None)
    cfg["models"]["xgboost"] = dict(n_estimators=400, max_depth=6, learning_rate=0.05)
    ruta = base / fuente
    modelo = json.loads((ruta / "informes/seleccio_model.json").read_text(encoding="utf8"))["model_seleccionat"]
    if modelo not in {"ridge", "xgboost"}:
        raise ValueError(f"Modelo no compatible: {modelo}")
    datos = pd.read_parquet(ruta / "processed/features.parquet",
                            columns=["building_id", "timestamp", "consum_kwh", *VARIABLES_MODEL])
    ref = pd.read_parquet(ruta / "processed/predictions.parquet", filters=[("model", "=", modelo)])
    if set(datos.building_id) != set(ref.building_id) or datos.duplicated(["building_id", "timestamp"]).any():
        raise ValueError("Inventario o claves no válidas")
    filas = Parallel(n_jobs=jobs, verbose=5)(
        delayed(evaluar)(e, g, ref[ref.building_id == e], modelo, cfg["models"], cfg.llavor)
        for e, g in datos.groupby("building_id"))
    detalle = pd.DataFrame([fila for lote in filas for fila in lote])
    tabla = resumen(detalle)
    destino.mkdir(parents=True, exist_ok=True)
    detalle.to_csv(destino / f"{fuente}_edificios.csv", index=False)
    tabla.to_csv(destino / f"{fuente}_resumen.csv", index=False, float_format="%.6f")
    print(tabla.iloc[:8].round(3).to_string(index=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datos", type=Path, default=Path("data"))
    parser.add_argument("--salida", type=Path, default=Path("reports/fase3"))
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    for fuente in ("bdg2", "helsinki"):
        ejecutar(args.datos, fuente, args.salida, args.jobs)
