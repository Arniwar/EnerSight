"""Simplificación y diagnóstico de Helsinki sobre las particiones del bloque 3.2."""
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
from experimentos_32 import SEMILLAS, variantes

SALIDA = Path("reports/fase3/bloque33")


def candidatos(escuela, diagnostico):
    v = variantes(escuela)
    completo = v["conjunto"]
    corta = [c for c in completo if c not in ("actividad", "preapertura")]
    casos = {"sin_horario": corta,
             "sin_tendencia": [c for c in corta if c != "tendencia"],
             "solo_lag7": [c for c in corta if c not in ("lag14", "tendencia")]}
    if diagnostico:
        casos.update(base=v["base"], conjunto=completo,
                     con_media=completo + ["consum_mitja_28d"],
                     sin_historia_nueva=[c for c in completo if c not in ("lag7", "lag14", "tendencia")])
        for col in ("lag7", "lag14", "tendencia"):
            casos["quitar_" + col] = [c for c in completo if c != col]
    return casos


def medir(df, ref, cfg, anio):
    edificio = df.building_id.iloc[0]
    df = files_valides(candidatas(df), VARIABLES_MODEL)
    diagnostico = anio == 2026 and ref.query("variante == 'conjunto'").delta_cv.median() > 0
    casos = candidatos(df.us_principal.iloc[0] == "Education", diagnostico)
    filas = []
    for (inicio, semilla), grupo in ref.groupby(["inicio", "semilla"]):
        fecha = pd.Timestamp(inicio)
        fin = fecha + pd.DateOffset(months=3 if anio == 2025 else 11)
        tr = df[df.timestamp < fecha]
        ev = df[(df.timestamp >= fecha) & (df.timestamp < fin)]
        y = ev.consum_kwh.to_numpy()
        if not grupo.n.eq(len(y)).all():
            raise ValueError(f"Horas incompatibles en {edificio}")
        hora = ev[["timestamp", "consum_kwh", "vacaciones", "actividad", "lag7", "lag14",
                   "tendencia", "consum_mitja_28d", "temperatura"]].copy()
        for nombre, cols in casos.items():
            m = crear_model("xgboost", cfg["models"], int(semilla)).estimador
            m.fit(tr[cols], tr.consum_kwh)
            pred = m.predict(ev[cols]).clip(min=0)
            cv, wa = cv_rmse(y, pred), wape(y, pred)
            if nombre in ("base", "conjunto"):
                guardado = grupo.loc[grupo.variante == nombre, ["cv", "wape"]].iloc[0]
                np.testing.assert_allclose([cv, wa], guardado, rtol=0, atol=1e-8)
            else:
                filas.append((inicio, edificio, semilla, nombre, len(cols), len(y), cv, wa))
            if diagnostico:
                hora[nombre] = pred
        if diagnostico:
            hora.to_parquet(SALIDA / f"{edificio}_{semilla}.parquet", index=False)
    return filas


def ejecutar(datos, jobs):
    cfg = carregar_config(mode="helsinki", crear_directoris=False)
    # Reproducir la referencia de v1.2 antes del ajuste de 3.4.
    cfg["models"].pop("perfil_helsinki", None)
    cfg["models"]["xgboost"] = dict(n_estimators=400, max_depth=6, learning_rate=0.05)
    SALIDA.mkdir(parents=True, exist_ok=True)
    df = pd.read_parquet(datos / "helsinki/processed/features.parquet")
    for anio in (2026, 2025):
        ref = pd.read_csv(SALIDA.parent / f"bloque32/detalle_{anio}.csv")
        ref = ref[(ref.tramo == "total") & ref.variante.isin(["base", "conjunto"])].copy()
        ref["variables"] = np.where(ref.variante == "base", 21, 25 + (ref.uso == "Education"))
        claves = ["inicio", "edificio", "semilla", "variante"]
        if (set(df.building_id) != set(ref.edificio) or ref.duplicated(claves).any()
                or set(ref.semilla) != (set(SEMILLAS) if anio == 2026 else {42})
                or len(ref) != (400 if anio == 2026 else 320)):
            raise ValueError("Referencia incompleta")
        orden = ref[ref.variante == "conjunto"].groupby("edificio").delta_cv.median().sort_values(ascending=False)
        lotes = Parallel(n_jobs=jobs, verbose=10, batch_size=1)(
            delayed(medir)(df[df.building_id == e], ref[ref.edificio == e], cfg, anio) for e in orden.index)
        cols = claves + ["variables", "n", "cv", "wape"]
        nuevos = pd.DataFrame([f for lote in lotes for f in lote], columns=cols)
        tabla = pd.concat([ref[cols], nuevos], ignore_index=True)
        tabla.to_csv(SALIDA / f"detalle_{anio}.csv", index=False)
        globales = tabla[tabla.groupby("variante").edificio.transform("nunique") == 40]
        print(globales.groupby(["inicio", "variante", "edificio"]).cv.median().groupby(
            level=[0, 1]).median().unstack().round(4).to_string(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datos", type=Path, default=Path("data"))
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()
    ejecutar(args.datos, args.jobs)
