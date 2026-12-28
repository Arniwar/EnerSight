"""Read the latest batch reports. No training or writes during HTTP requests."""

from datetime import datetime
import json
import math
import re

import pandas as pd

from ..models.deriva import PER_DEFECTE, estat_deriva, wape_mobil
from ..models.explicacions import ETIQUETAS, carregar_shap, importancia
from .anomalies import inputs


def number(value):
    return float(value) if pd.notna(value) and math.isfinite(value) else None


def scores(repo):
    frame = pd.read_csv(repo.metrics)
    if frame.duplicated(["building_id", "model", "conjunt"]).any():
        raise ValueError("Duplicate score")
    if not frame.building_id.str.fullmatch(r"ED-[0-9]{3}").all():
        raise ValueError("Unexpected building identifier")
    result = []
    for (model, split), rows in frame.groupby(["model", "conjunt"]):
        def metrics(row):
            return {key: number(row.get(key)) for key in ("cv_rmse", "wape", "mae", "rmse", "nmbe")}

        result.append(dict(model=model, split={"prova": "test", "validacio": "validation"}[split],
                           median=metrics(rows.median(numeric_only=True)),
                           buildings=[dict(id=r["building_id"], hours=r.get("n"), **metrics(r))
                                      for r in rows.to_dict("records")]))
    return result


def feature_weights(repo, building):
    data = carregar_shap(repo.cfg, building, *inputs(repo.predictions, "xgboost", building))
    if data.empty:
        return []
    weights = importancia(data).sort_values(ascending=False)
    return [dict(label=ETIQUETAS[key], percent=value) for key, value in weights.items()]


def drift(repo, model, end, building):
    config = {**PER_DEFECTE, **repo.cfg.get("deriva", {})}
    period = config["finestra_dies"]
    minimum = config["min_dies"]
    data = pd.read_parquet(repo.predictions, filters=[("model", "=", model), ("conjunt", "=", "prova")],
                           columns=["building_id", "model", "conjunt", "timestamp", "real", "prediccio"])
    metrics = pd.read_csv(repo.metrics)
    state = estat_deriva(data, metrics, model, config)
    summary = []
    for r in state.itertuples():
        current = number(r.wape_mobil_actual) if r.dia.date() == end else None
        summary.append(dict(id=r.building_id, last_day=r.dia.date(), reference=number(r.wape_referencia),
                            current=current, threshold=r.llindar, mae=number(r.mae_mobil) if current is not None else None,
                            review=None if current is None else bool(r.cal_reentrenar)))
    selected = building or (summary[0]["id"] if summary else None)
    if not selected or selected not in {r["id"] for r in summary}:
        raise ValueError("Building unavailable for this model")
    series = wape_mobil(data[data.building_id == selected], period, minimum)
    stop = pd.Timestamp(end) + pd.Timedelta(days=1)
    window = data[(data.building_id == selected) & (data.timestamp >= stop - pd.Timedelta(days=period))
                  & (data.timestamp < stop)].dropna(subset=["real", "prediccio"])
    return dict(model=model, building_id=selected, window_days=period, min_days=minimum,
                hours=len(window), actual_mean=number(window.real.mean()), forecast_mean=number(window.prediccio.mean()),
                absolute=config["llindar_absolut_pct"], factor=config["factor_relatiu"], buildings=summary,
                history=[dict(day=r.dia.date(), rolling=number(r.wape_mobil), daily=number(r.wape))
                         for r in series.itertuples()])


CHECK_NAMES = {
    "Estructura de la taula": "Estructura de la tabla", "Claus absents": "Claves ausentes",
    "Duplicats (edifici, hora)": "Duplicados por edificio y hora", "Marques temporals": "Fechas válidas",
    "Continuïtat horària": "Continuidad horaria", "Registres a hora exacta": "Registros a la hora exacta",
    "Buits a les variables del model": "Huecos en variables del modelo",
    "Buits a les variables de nivell recent": "Huecos en el histórico de consumo reciente",
    "Consum objectiu": "Disponibilidad del consumo objetivo",
    "Coherència laborable/festiu": "Coherencia de días laborables y festivos",
    "Calendari respecte de timestamp": "Calendario y fecha",
    "Suposicions meteorològiques": "Supuestos meteorológicos",
}


def check_name(name):
    if name.startswith("Codificació cíclica ") and name.split()[-1] in ("hora", "dow", "doy"):
        return "Codificación cíclica · " + name.split()[-1]
    variable = re.match(r"Rang de '([a-z_]+)'", name)
    if variable and variable[1] in ETIQUETAS:
        return "Rango · " + ETIQUETAS[variable[1]]
    return CHECK_NAMES.get(name, "Otro control de variables")


def quality(repo):
    history = pd.read_parquet(repo.readings, columns=["building_id", "qualitat", "consum_kwh"])
    history["missing"] = history.consum_kwh.isna()
    history["interpolated"] = history.qualitat.eq("interpolat")
    grouped = history.groupby("building_id").agg(hours=("qualitat", "size"), missing=("missing", "sum"),
                                                  interpolated=("interpolated", "sum"))
    if not grouped.index.str.fullmatch(r"ED-[0-9]{3}").all():
        raise ValueError("Unexpected building identifier")
    report = repo.metrics.parent / "informe_neteja.csv"
    validation = report.with_name("validacio_variables.json")
    cleaning = pd.read_csv(report).set_index("building_id") if report.is_file() else pd.DataFrame()
    items = []
    for key, row in grouped.iterrows():
        record = cleaning.loc[key] if key in cleaning.index else {}
        items.append(dict(id=key, hours=row.hours, missing=row.missing, interpolated=row.interpolated,
                          initial=record.get("buits_inicials"), discrepant_days=record.get("dies_discrepant"),
                          consistent=bool(row.hours == record["files"] and row.missing == record["R5_buits_finals"]
                                          and row.interpolated == record["R4_interpolats"]) if len(record) else None))
    checks = json.loads(validation.read_text(encoding="utf8")) if validation.is_file() else []
    return dict(buildings=items, checks=[dict(name=check_name(c["comprovacio"]),
                status={"OK": "ok", "AVIS": "warning", "ERROR": "error"}[c["estat"]]) for c in checks])


def latest(cfg):
    """Report only allowlisted fields, never log lines or exception messages."""
    empty = dict(status="unknown", recorded=None, seconds=None, stages=[])
    if "logs" not in cfg["rutes"]:
        return empty
    path = cfg.ruta("logs") / "darrera_execucio.json"
    try:
        log = json.loads(path.read_text(encoding="utf8"))
        stages = []
        names = {"ingesta": "Ingesta y limpieza", "variables": "Variables y validación",
                 "models": "Modelos", "alertes": "Alertas"}
        for row in log["etapes"]:
            stages.append(dict(name=names[row["etapa"]], seconds=number(row["segons"]),
                               success=row["estat"] == "ok"))
        complete = [s["name"] for s in stages] == list(names.values())
        status = "complete" if complete else "partial"
        if any(not s["success"] for s in stages):
            status = "failed"
        return dict(status=status, recorded=datetime.fromisoformat(log["data"]),
                    seconds=number(log["segons_totals"]), stages=stages)
    except (OSError, KeyError, TypeError, ValueError):
        return empty
