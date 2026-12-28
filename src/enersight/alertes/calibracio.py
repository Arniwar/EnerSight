"""Calibració retrospectiva de Helsinki amb prediccions fora de mostra."""
import pandas as pd
from joblib import Parallel, delayed

from ..models.candidats import crear_model
from ..models.preparacio import files_valides
from ..variables.features import VARIABLES_MODEL
from .deteccio import estimar_sigma


def combinar_sigma(recent, anual):
    """Mitjana geomètrica de les dues escales. Limita la variació al 25 %."""
    claus = ["model", "building_id", "laborable"]
    out = recent.merge(estimar_sigma(anual).rename(columns={"sigma": "sigma_anual"}),
                       on=claus, how="left", validate="one_to_one")
    out["sigma_recent"] = out.sigma
    factor = (out.sigma_anual / out.sigma).pow(0.5).clip(0.75, 1.25).fillna(1.)
    out["sigma"] = out.sigma * factor
    return out


def _plecs(df, limits, models, cfg, llavor):
    parts = []
    for inici, fi in zip(limits, limits[1:]):
        tr = df[df.timestamp < inici]
        va = df[(df.timestamp >= inici) & (df.timestamp < fi)]
        if tr.empty or va.empty:
            raise ValueError("Historial insuficient per calibrar les alertes")
        for nom in models:
            model = crear_model(nom, cfg, llavor).ajustar(tr)
            pred = model.predir(va)
            parts.append(va[["building_id", "timestamp", "laborable"]].assign(
                model=nom, prediccio=pred, residu=va.consum_kwh.to_numpy() - pred))
    return pd.concat(parts, ignore_index=True)


def residus_anuals(features, cfg, llavor):
    """Quatre trimestres anteriors a prova, ajustant amb el passat de cada edifici."""
    fi = pd.Timestamp(cfg["inici_prova"])
    limits = [fi - pd.DateOffset(months=n) for n in (12, 9, 6, 3, 0)]
    df = files_valides(features[features.timestamp < fi], VARIABLES_MODEL)
    models = [m for m in cfg["candidats"] if m in {"baseline", "ridge", "xgboost"}]
    parts = Parallel(n_jobs=cfg.get("n_jobs", -1))(
        delayed(_plecs)(g, limits, models, cfg, llavor) for _, g in df.groupby("building_id"))
    return pd.concat(parts, ignore_index=True)
