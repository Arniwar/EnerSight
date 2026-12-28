"""Read-only portfolio queries for the v2 web client and offline validation."""

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

from ..alertes.registre_alertes import carregar_alertes
from ..models.metriques import wape
from .config import Config
from .consultes import alertes_en_periode, indicadors
from .emmagatzematge import llegir_sql

ATTRIBUTION = {
    "helsinki": "City of Helsinki / Nuuka · Open-Meteo",
    "bdg2": "Building Data Genome Project 2 · NASA POWER / BDG2",
    "demo": "EnerSight · Synthetic data",
}


def fingerprint(*values):
    return hashlib.sha256(json.dumps(values).encode()).hexdigest()[:24]


def bounds(path: Path):
    with pq.ParquetFile(path) as table:
        index = table.schema.names.index("timestamp")
        stats = [table.metadata.row_group(i).column(index).statistics
                 for i in range(table.num_row_groups)]
        if stats and all(s and s.has_min_max for s in stats):
            return min(s.min for s in stats).date(), max(s.max for s in stats).date()
    dates = pd.read_parquet(path, columns=["timestamp"]).timestamp
    return dates.min().date(), dates.max().date()


class Portfolio:
    """One configured source. Only file metadata is needed to check the revision."""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.source = cfg.mode
        proc = cfg.ruta("dades_processades")
        self.db = cfg.ruta("sqlite")
        self.predictions = proc / "predictions.parquet"
        self.readings = proc / "readings.parquet"
        self.metrics = cfg.ruta("informes") / "metriques_per_edifici.csv"
        self.selection = cfg.ruta("informes") / "seleccio_model.json"
        self.start = str(cfg["models"]["inici_prova"])

    def revision(self):
        files = [self.db, self.predictions, self.readings, self.metrics, self.selection]
        for name in ("informe_neteja.csv", "validacio_variables.json"):
            path = self.metrics.parent / name
            if path.is_file():
                files.append(path)
        sigma = self.predictions.parent / "sigma.parquet"
        if sigma.is_file():
            files.append(sigma)
        if self.source == "helsinki":
            files.extend(sorted((sigma.parent / "shap").glob("ED-*.parquet")))
        wal = Path(str(self.db) + "-wal")
        if wal.exists():
            files.append(wal)
        stats = [p.stat() for p in files]
        return fingerprint(self.source, self.start, self.cfg.get("alertes"), self.cfg.get("deriva"),
                           [(p.name, s.st_size, s.st_mtime_ns) for p, s in zip(files, stats)])

    def describe(self):
        model = json.loads(self.selection.read_text(encoding="utf8"))["model_seleccionat"]
        start, end = bounds(self.readings)
        first_prediction, last_prediction = bounds(self.predictions)
        test = max(date.fromisoformat(self.start), first_prediction)
        last = min(end, last_prediction)
        if test > last:
            raise ValueError("Invalid evaluation period")
        capabilities = ["overview", "buildings", "series", "alerts", "models", "drift", "quality", "runs"]
        if self.cfg.get("alertes") and (self.predictions.parent / "sigma.parquet").is_file():
            capabilities.append("simulations")
            if self.source == "helsinki" and model == "xgboost" and (self.predictions.parent / "shap").is_dir():
                capabilities.append("shap")
        return dict(source=self.source, model=model, attribution=ATTRIBUTION[self.source],
                    time_basis="Europe/Helsinki" if self.source == "helsinki" else "building_local",
                    history=dict(start=start, end=end), evaluation=dict(start=test, end=last),
                    capabilities=capabilities)

    def inventory(self):
        buildings = llegir_sql(
            "SELECT building_id, us_principal, timezone, superficie_m2 FROM buildings ORDER BY building_id",
            self.db,
        )
        metrics = pd.read_csv(self.metrics, usecols=["building_id", "model", "conjunt"])
        models = metrics[metrics.conjunt == "prova"].groupby("building_id").model.agg(set)
        return [dict(id=b.building_id, use=b.us_principal, timezone=b.timezone,
                     area_m2=None if pd.isna(b.superficie_m2) else b.superficie_m2,
                     models=sorted(models.get(b.building_id, ())))
                for b in buildings.itertuples()]

    def rows(self, start, end, model=None, building=None):
        filters = [("timestamp", ">=", pd.Timestamp(start)),
                   ("timestamp", "<", pd.Timestamp(end + timedelta(days=1)))]
        if building:
            filters.append(("building_id", "=", building))
        columns = ["building_id", "timestamp"]
        if model:
            filters.extend([("model", "=", model), ("conjunt", "=", "prova")])
            frame = pd.read_parquet(self.predictions, columns=columns + ["real", "prediccio"],
                                    filters=filters).dropna(subset=["real", "prediccio"])
        else:
            frame = pd.read_parquet(self.readings, columns=columns + ["consum_kwh"], filters=filters)
            frame = frame.rename(columns={"consum_kwh": "real"}).dropna(subset=["real"])
        if frame.duplicated(columns).any():
            raise ValueError("Duplicate local hour")
        return frame.sort_values("timestamp")

    def alerts(self, start, end, building=None):
        return alertes_en_periode(carregar_alertes(self.db, building), start, end)

    def overview(self, start, end, model):
        rows = self.rows(start, end, model)
        alerts = self.alerts(start, end)
        totals = indicadors(rows, alerts)
        expected = len(self.inventory()) * 24 * ((end - start).days + 1)
        ranking = []
        errors = []
        for building, part in rows.groupby("building_id"):
            error = wape(part.real, part.prediccio)
            if pd.notna(error):
                errors.append(error)
            ranking.append(dict(id=building, delta_kwh=float((part.real - part.prediccio).sum()),
                                actual_kwh=float(part.real.sum()), hours=len(part)))
        ranking.sort(key=lambda item: -abs(item["delta_kwh"]))
        global_error = wape(rows.real, rows.prediccio)
        profile = rows.groupby(rows.timestamp.dt.hour)[["real", "prediccio"]].mean()
        return dict(model=model, hours=len(rows), expected_hours=expected,
                    actual_kwh=totals["consum_real_kwh"] if len(rows) else None,
                    predicted_kwh=totals["consum_predit_kwh"] if len(rows) else None,
                    wape_pct=None if pd.isna(global_error) else global_error,
                    median_wape_pct=float(pd.Series(errors).median()) if errors else None,
                    alerts=len(alerts), critical=totals["alertes_critiques"], buildings=ranking,
                    profile=[dict(hour=h, actual_kwh=r.real, predicted_kwh=r.prediccio)
                             for h, r in profile.iterrows()])

    def series(self, start, end, model, building, resolution):
        rows = self.rows(start, end, model, building)
        if resolution == "hour":
            points = [dict(timestamp=r.timestamp, actual_kwh=r.real, hours=1,
                           predicted_kwh=getattr(r, "prediccio", None)) for r in rows.itertuples()]
        else:
            period = rows.timestamp.dt.to_period("D" if resolution == "day" else "M")
            points = [dict(timestamp=key.start_time, hours=len(group), actual_kwh=group.real.sum(),
                           predicted_kwh=group.prediccio.sum() if model else None)
                      for key, group in rows.groupby(period)]
        return dict(model=model, building_id=building, resolution=resolution, hours=len(rows),
                    expected_hours=24 * ((end - start).days + 1), items=points)
