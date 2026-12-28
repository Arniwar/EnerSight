"""Comparación temporal de Helsinki. Escribe métricas sin decidir con los datos de prueba."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.impute import SimpleImputer

from enersight.comu.config import carregar_config
from enersight.models.candidats import crear_model
from enersight.models.metriques import cv_rmse, wape
from enersight.models.preparacio import files_valides
from enersight.variables.experimentals import candidatas
from enersight.variables.features import VARIABLES_MODEL
from experimentos_32 import variantes
from respaldo_33 import respaldo

RUTA = Path("reports/fase3/bloque34")
CORTES = ("2025-01-01", "2025-04-01", "2025-07-01", "2025-10-01", "2026-01-01")
# árboles, profundidad, tasa de aprendizaje, peso mínimo del hijo, penalización L2
REJILLA = {
    "xgb_33": (400, 6, 0.05, 1, 1),
    "xgb_corto": (200, 6, 0.05, 1, 1),
    "xgb_suave": (400, 4, 0.05, 1, 1),
    "xgb_regular": (400, 6, 0.05, 10, 5),
    "xgb_profundo": (300, 8, 0.05, 10, 5),
    "xgb_lento": (600, 5, 0.03, 5, 3),
}


def particion(df, corte):
    inicio = pd.Timestamp(corte)
    fin = inicio + pd.DateOffset(months=11 if inicio.year == 2026 else 3)
    tr = df[df.timestamp < inicio]
    ev = df[(df.timestamp >= inicio) & (df.timestamp < fin)]
    if tr.empty or ev.empty:
        raise ValueError("Partición temporal sin datos")
    return tr, ev


def crear_xgb(nombre, cfg, semilla):
    n, profundidad, tasa, minimo, l2 = REJILLA[nombre]
    modelo = crear_model("xgboost", cfg, semilla).estimador
    return modelo.set_params(n_estimators=n, max_depth=profundidad, learning_rate=tasa,
                             min_child_weight=minimo, reg_lambda=l2)


def predecir(tr, ev, cols, cfg, semilla, nombres):
    y = tr.consum_kwh
    validacion = ev[cols].copy()
    validacion["lag7"] = respaldo(ev)
    if "baseline" in nombres:
        yield "baseline", crear_model("baseline", cfg, semilla).ajustar(tr).predir(ev)
    if "ridge" in nombres or "random_forest" in nombres:
        imp = SimpleImputer(strategy="median")
        x = imp.fit_transform(tr[cols])
        z = imp.transform(validacion)
        for nombre in ("ridge", "random_forest"):
            if nombre in nombres:
                modelo = crear_model(nombre, cfg, semilla).estimador
                if nombre == "random_forest":
                    modelo.set_params(n_estimators=64, max_depth=12, max_features=0.5)
                yield nombre, modelo.fit(x, y).predict(z).clip(min=0)
    for nombre in nombres:
        if nombre not in REJILLA:
            continue
        modelo = crear_xgb(nombre, cfg, semilla)
        yield nombre, modelo.fit(tr[cols], y).predict(validacion).clip(min=0)


def medir(df, cfg, ref, semilla, cortes, nombres):
    edificio = df.building_id.iloc[0]
    cols = variantes(df.us_principal.iloc[0] == "Education")["conjunto"]
    df = files_valides(candidatas(df), VARIABLES_MODEL)
    filas = []
    for corte in cortes:
        tr, ev = particion(df, corte)
        y = ev.consum_kwh.to_numpy()
        for nombre, pred in predecir(tr, ev, cols, cfg, semilla, nombres):
            if len(pred) != len(y) or not np.isfinite(pred).all():
                raise ValueError(f"Predicción incompleta en {edificio} {nombre}")
            cv, wa = cv_rmse(y, pred), wape(y, pred)
            if nombre == "xgb_33":
                anterior = ref.loc[(edificio, corte, semilla)]
                np.testing.assert_allclose([len(y), cv, wa], anterior[["n", "cv", "wape"]].to_numpy(float),
                                           rtol=0, atol=1e-8)
            filas.append(dict(edificio=edificio, inicio=corte, semilla=semilla, modelo=nombre,
                              n=len(y), cv=cv, wape=wa))
    return filas


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datos", type=Path, default=Path("data"))
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--confirmar", action="store_true")
    args = parser.parse_args()
    RUTA.mkdir(parents=True, exist_ok=True)
    cfg = carregar_config(mode="helsinki", crear_directoris=False)["models"]
    df = pd.read_parquet(args.datos / "helsinki/processed/features.parquet")
    ref = pd.read_csv(RUTA.parent / "bloque33/contraste.csv").query("variante == 'conjunto'")
    ref = ref.set_index(["edificio", "inicio", "semilla"]).sort_index()
    opciones = {e: ["baseline", "ridge", "random_forest", *REJILLA] for e in df.building_id.unique()}
    if args.confirmar:
        decisiones = pd.read_csv(RUTA / "decisiones.csv")
        for fila in decisiones[decisiones.inicio == CORTES[-1]].itertuples():
            opciones[fila.edificio] = sorted({fila.comun, fila.familia, fila.libre, fila.prudente,
                                              fila.xgb_ajustado})
    for periodo, cortes in [("validacion", CORTES[:-1]), ("prueba", CORTES[-1:])]:
        semillas = [42]
        if args.confirmar:
            if periodo == "validacion":
                continue
            periodo, semillas = "confirmacion", [17, 73, 101, 2026]
        lotes = Parallel(n_jobs=args.jobs, verbose=10)(
            delayed(medir)(g, cfg, ref, s, cortes, opciones[e])
            for s in semillas for e, g in df.groupby("building_id"))
        tabla = pd.DataFrame([fila for lote in lotes for fila in lote])
        tabla.to_csv(RUTA / f"{periodo}.csv", index=False)
        if periodo == "validacion":
            print(tabla.groupby(["modelo", "inicio"]).cv.median().unstack().mean(axis=1).sort_values(), flush=True)
