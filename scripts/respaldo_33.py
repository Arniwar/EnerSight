"""Intervención en predicción para aislar el efecto de lag7 ausente."""
from argparse import ArgumentParser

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
from experimentos_33 import SALIDA, candidatos


def respaldo(ev):
    return ev.lag7.fillna(ev.consum_hora_setmana_4s)


def simular(df, ref, cfg, contraste=False):
    edificio = df.building_id.iloc[0]
    df = files_valides(candidatas(df), VARIABLES_MODEL)
    diagnostico = ref.query("inicio == '2026-01-01'").delta_cv.median() > 0
    opciones = candidatos(df.us_principal.iloc[0] == "Education", diagnostico or contraste)
    filas = []
    for r in ref.itertuples():
        inicio = pd.Timestamp(r.inicio)
        anual = inicio.year == 2026
        fin = inicio + pd.DateOffset(months=11 if anual else 3)
        tr = df[df.timestamp < inicio]
        ev = df[(df.timestamp >= inicio) & (df.timestamp < fin)]
        y = ev.consum_kwh.to_numpy()
        falta = ev.lag7.isna().to_numpy()
        if len(y) != r.n:
            raise ValueError("Horas distintas de 3.2")
        casos = ["sin_horario", "conjunto"] if diagnostico and anual else ["sin_horario"]
        if contraste:
            casos = ["conjunto", "quitar_lag14"]
        for caso in casos:
            cols = opciones[caso]
            m = crear_model("xgboost", cfg["models"], r.semilla).estimador
            m.fit(tr[cols], tr.consum_kwh)
            pred = m.predict(ev[cols]).clip(min=0)
            mod = ev[cols].copy()
            mod["lag7"] = respaldo(ev)
            nueva = m.predict(mod).clip(min=0)
            np.testing.assert_array_equal(pred[~falta], nueva[~falta])
            if caso == "conjunto":
                np.testing.assert_allclose(cv_rmse(y, pred), r.cv, atol=1e-8, rtol=0)
                if diagnostico and anual and not contraste:
                    pd.DataFrame(dict(timestamp=ev.timestamp, original=pred, respaldo=nueva,
                                      sustituto=mod.lag7)).to_parquet(
                        SALIDA / f"respaldo_{edificio}_{r.semilla}.parquet", index=False)
            filas.append(dict(inicio=r.inicio, edificio=edificio, semilla=r.semilla, variante=caso,
                              n=r.n, faltan=falta.sum(), original=cv_rmse(y, pred),
                              cv=cv_rmse(y, nueva), wape=wape(y, nueva)))
    return filas


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--datos", type=Path, default=Path("data"))
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--contraste", action="store_true")
    args = parser.parse_args()
    cfg = carregar_config(mode="helsinki", crear_directoris=False)
    # Reproducir la referencia de v1.2 antes del ajuste de 3.4.
    cfg["models"].pop("perfil_helsinki", None)
    cfg["models"]["xgboost"] = dict(n_estimators=400, max_depth=6, learning_rate=0.05)
    SALIDA.mkdir(parents=True, exist_ok=True)
    df = pd.read_parquet(args.datos / "helsinki/processed/features.parquet")
    ref = pd.concat([pd.read_csv(SALIDA.parent / f"bloque32/detalle_{a}.csv")
                     for a in (2026, 2025)]).query("tramo == 'total' and variante == 'conjunto'")
    orden = ref[ref.inicio == "2026-01-01"].groupby("edificio").delta_cv.median().sort_values(ascending=False)
    lotes = Parallel(n_jobs=args.jobs, verbose=10)(
        delayed(simular)(df[df.building_id == e], ref[ref.edificio == e], cfg, args.contraste) for e in orden.index)
    nombre = "contraste.csv" if args.contraste else "respaldo.csv"
    pd.DataFrame([f for lote in lotes for f in lote]).to_csv(SALIDA / nombre, index=False)
