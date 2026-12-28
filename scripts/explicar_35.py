"""TreeSHAP nativo de XGBoost para todas las horas evaluadas en Helsinki."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from joblib import Parallel, delayed

from enersight.models.explicacions import descomponer
from ajuste_34 import crear_xgb, particion
from enersight.comu.config import carregar_config
from enersight.models.metriques import cv_rmse, wape
from enersight.models.preparacio import files_valides
from enersight.variables.experimentals import candidatas
from enersight.variables.features import VARIABLES_MODEL
from experimentos_32 import variantes
from respaldo_33 import respaldo

RUTA = Path("reports/fase3/bloque35")


def explicar(df, cfg, ref):
    cols = variantes(df.us_principal.iloc[0] == "Education")["conjunto"]
    tr, ev = particion(files_valides(candidatas(df), VARIABLES_MODEL), ref.inicio)
    modelo = crear_xgb(ref.modelo, cfg, ref.semilla).fit(tr[cols], tr.consum_kwh)
    x = ev[cols].copy()
    sin = modelo.predict(x).clip(min=0)
    x["lag7"] = respaldo(ev)
    contrib = descomponer(modelo, x)
    y = ev.consum_kwh.to_numpy()
    pred = contrib.prediccion.to_numpy()
    np.testing.assert_allclose([len(y), cv_rmse(y, pred), wape(y, pred)],
                               [ref.n, ref.cv, ref.wape], rtol=0, atol=1e-8)
    np.testing.assert_array_equal(pred[ev.lag7.notna()], sin[ev.lag7.notna()])
    salida = pd.concat([ev[["timestamp", "consum_kwh", "us_principal"]], x, contrib], axis=1)
    salida["respaldo"] = ev.lag7.isna()
    salida["sin_respaldo"] = sin
    salida.to_parquet(RUTA / f"{ref.edificio}.parquet", index=False)
    return dict(edificio=ref.edificio, horas=len(x), cv=ref.cv, wape=ref.wape,
                error_max=contrib.error_suma.max(), recortes=int((contrib.bruto < 0).sum()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datos", type=Path, default=Path("data"))
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()
    RUTA.mkdir(parents=True, exist_ok=True)
    cfg = carregar_config(mode="helsinki", crear_directoris=False)["models"]
    df = pd.read_parquet(args.datos / "helsinki/processed/features.parquet")
    ref = pd.read_csv(RUTA.parent / "bloque34/prueba.csv").query("modelo=='xgb_lento' and semilla==42")
    if (len(ref) != 40 or ref.edificio.nunique() != 40 or set(ref.edificio) != set(df.building_id)
            or not ref.inicio.eq("2026-01-01").all() or ref.n.sum() != 284392):
        raise ValueError("Referencia de Helsinki incompatible")
    filas = Parallel(n_jobs=args.jobs, verbose=10)(
        delayed(explicar)(df[df.building_id == r.edificio], cfg, r)
        for r in ref.sort_values("edificio", key=lambda s: s.ne("ED-018")).itertuples())
    pd.DataFrame(filas).sort_values("edificio").to_csv(RUTA / "control.csv", index=False)
