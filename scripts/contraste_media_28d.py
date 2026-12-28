"""Comprobación retrospectiva de la media de 28 días en los pliegues de 2025."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from enersight.comu.config import carregar_config
from enersight.models.candidats import crear_model
from enersight.models.metriques import cv_rmse, wape
from enersight.models.preparacio import files_valides
from enersight.variables.features import VARIABLES_MODEL


def contraste(edificio, df, referencia, cfg):
    variables = [c for c in VARIABLES_MODEL if c != "consum_mitja_28d"]
    df = files_valides(df.sort_values("timestamp"), VARIABLES_MODEL)
    trimestres = pd.date_range("2025-01-01", "2026-01-01", freq="QS")
    resultados = []
    for inicio, fin in zip(trimestres, trimestres[1:]):
        tr = df[df.timestamp < inicio]
        ev = df[(df.timestamp >= inicio) & (df.timestamp < fin)]
        ref = referencia[(referencia.timestamp >= inicio) & (referencia.timestamp < fin)].sort_values("timestamp")
        np.testing.assert_array_equal(ev.timestamp.to_numpy(), ref.timestamp.to_numpy())
        y = ev.consum_kwh.to_numpy()
        np.testing.assert_allclose(y, ref.prediccio + ref.residu, atol=1e-8, rtol=0)
        m = crear_model("xgboost", cfg["models"], cfg.llavor).estimador
        m.fit(tr[variables], tr.consum_kwh)
        pred = m.predict(ev[variables]).clip(min=0)
        resultados.append(dict(edificio=edificio, trimestre=inicio.quarter, n=len(y),
                                delta_cv=cv_rmse(y, pred) - cv_rmse(y, ref.prediccio),
                                delta_wape=wape(y, pred) - wape(y, ref.prediccio)))
    return resultados


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datos", type=Path, default=Path("data"))
    ruta = parser.parse_args().datos / "helsinki/processed"
    cfg = carregar_config(mode="helsinki", crear_directoris=False)
    # Reproducir la referencia de v1.2 antes del ajuste de 3.4.
    cfg["models"].pop("perfil_helsinki", None)
    cfg["models"]["xgboost"] = dict(n_estimators=400, max_depth=6, learning_rate=0.05)
    base = pd.read_parquet(ruta / "features.parquet", columns=["timestamp", "building_id", "consum_kwh", *VARIABLES_MODEL])
    ref = pd.read_parquet(ruta / "residus_calibracio.parquet", filters=[("model", "=", "xgboost")])
    lotes = Parallel(n_jobs=8)(delayed(contraste)(e, g, ref[ref.building_id == e], cfg)
                              for e, g in base[base.timestamp < "2026-01-01"].groupby("building_id"))
    tabla = pd.DataFrame([fila for lote in lotes for fila in lote])
    Path("reports/fase3").mkdir(parents=True, exist_ok=True)
    tabla.to_csv("reports/fase3/contraste_28d.csv", index=False)
    print(tabla.groupby("trimestre").agg(horas=("n", "sum"), cv=("delta_cv", "median"),
          wape=("delta_wape", "median"), mejoran=("delta_cv", lambda x: (x < 0).sum())))
