"""Read-only anomaly review, TreeSHAP explanations and threshold simulations."""

from functools import lru_cache

import numpy as np
import pandas as pd

from ..alertes.deteccio import afegir_z, detectar_alertes
from ..alertes.registre_alertes import carregar_alertes
from ..models.explicacions import ETIQUETAS, GRUPOS, carregar_shap, explicar_alertes, explicar_hora
from .consultes import alertes_en_periode


def inputs(path, model, building=None):
    filters = [("model", "=", model), ("conjunt", "=", "prova")]
    if building:
        filters.append(("building_id", "=", building))
    pred = pd.read_parquet(path, filters=filters)
    sigma = pd.read_parquet(path.parent / "sigma.parquet")
    if "model" in sigma:
        sigma = sigma[sigma.model == model]
    if pred.empty or sigma.empty or not set(pred.building_id).issubset(sigma.building_id):
        raise ValueError("Missing calibration")
    return pred, sigma


def defaults(cfg):
    raw = cfg["alertes"]
    return dict(attention=raw["k_atencio"], critical=raw["k_critica"],
                min_hours=raw["durada_atencio"], critical_hours=raw["durada_critica"])


@lru_cache(maxsize=6)
def review_flags(db, path, revision, model, threshold, duration):
    """Match the +0.25 sigma rule of enriquecer without loading SHAP for the whole city."""
    alerts = carregar_alertes(db)
    if alerts.empty:
        return {}
    if not alerts.model.eq(model).all():
        raise ValueError("Model mismatch")
    counts = alerts.groupby([alerts.inici.dt.normalize(), "signe"]).building_id.nunique()
    annotated = afegir_z(*inputs(path, model))
    series = {key: group.set_index("timestamp").z.sort_index() for key, group in annotated.groupby("building_id")}
    flags = {}
    for row in alerts.itertuples():
        z = series[row.building_id].loc[row.inici:row.fi]
        if len(z) != row.hores or not z.index.equals(pd.date_range(row.inici, row.fi, freq="h")):
            raise ValueError("Incomplete episode")
        values = z.to_numpy() * (1 if row.signe == "exces" else -1)
        if not (values > threshold).all():
            raise ValueError("Inconsistent threshold")
        robust = len(values) >= duration and np.lib.stride_tricks.sliding_window_view(
            values > threshold + .25, duration).all(axis=1).any()
        flags[row.id] = dict(sensitive=not robust, coincident=int(counts.loc[row.inici.normalize(), row.signe]))
    return flags


def simulate(repo, model, period, building, thresholds):
    pred, sigma = inputs(repo.predictions, model, building)
    # Detect first, then filter. The time window must not truncate an episode.
    result = detectar_alertes(pred, sigma, thresholds.attention, thresholds.min_hours,
                              thresholds.critical, thresholds.critical_hours)
    return alertes_en_periode(result, period["start"], period["end"])


def explanation(repo, building, episode_id, threshold, duration):
    all_alerts = carregar_alertes(repo.db)
    episode = all_alerts[(all_alerts.id == episode_id) & (all_alerts.building_id == building)]
    if episode.empty or not episode.model.eq("xgboost").all():
        return None
    data = carregar_shap(repo.cfg, building, *inputs(repo.predictions, "xgboost", building))
    if data.empty:
        return None
    summary = explicar_alertes(episode, all_alerts, data, threshold, duration).iloc[0]
    hours = data[data.timestamp.between(summary.inici, summary.fi)]
    variables = [col[5:] for col in hours if col.startswith("shap_")]
    contributions = [{"label": ETIQUETAS[key], "kwh": float(hours["shap_" + key].astype(float).sum())}
                     for key in variables]
    contributions.sort(key=lambda c: -abs(c["kwh"]))
    peak = explicar_hora(hours.loc[hours.timestamp == summary.pic].iloc[0])
    peak_terms = [{"label": ETIQUETAS[c["variable"]], "kwh": c["kwh"]} for c in peak["contribucions"]]
    if not np.isclose(peak["base"] + peak["ajust_zero"] + sum(c["kwh"] for c in peak_terms),
                      peak["prediccio"], atol=.002, rtol=0):
        raise ValueError("Inconsistent peak")
    return dict(building_id=building, episode_id=episode_id, peak_time=summary.pic,
                interpolated=int(summary.hores_interpolades), holidays=int(summary.hores_vacances),
                fallback=int(summary.hores_suport),
                episode=dict(actual=summary.real, forecast=summary.previst, base=summary.base,
                             adjustment=summary.ajust_zero, contributions=contributions),
                peak=dict(actual=peak["real"], forecast=peak["prediccio"], base=peak["base"],
                          adjustment=peak["ajust_zero"], contributions=peak_terms),
                groups=[dict(label=name, kwh=summary[key])
                        for name, key in zip(GRUPOS, ("historial", "meteo", "calendari"), strict=True)])
