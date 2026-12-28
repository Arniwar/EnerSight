"""Typed, source-scoped read API. Nginx strips the external /api prefix."""

from contextlib import contextmanager
from datetime import date, datetime
from typing import Annotated, Literal

import pandas as pd
from fastapi import APIRouter, HTTPException, Path, Query
from pydantic import BaseModel, Field

from ..comu.anomalies import defaults, explanation, review_flags, simulate

from ..comu.portfolio import Portfolio, fingerprint
from ..comu import monitoring

Source = Literal["helsinki", "bdg2", "demo"]
BuildingId = Annotated[str, Path(pattern=r"^ED-[0-9]{3}$")]
Limit = Annotated[int, Query(ge=1, le=5000)]
Cursor = Annotated[str | None, Query(pattern=r"^[0-9]{1,8}-[a-f0-9]{24}$")]


class Period(BaseModel):
    start: date
    end: date


class Context(BaseModel):
    source: Source
    run_id: str
    time_basis: str


class Metrics(BaseModel):
    cv_rmse: float | None
    wape: float | None
    mae: float | None
    rmse: float | None
    nmbe: float | None


class BuildingScore(Metrics):
    id: str
    hours: int | None


class Score(BaseModel):
    model: str
    split: Literal["validation", "test"]
    median: Metrics
    buildings: list[BuildingScore]


class Importance(BaseModel):
    label: str
    percent: float


class Comparison(Context):
    selected: str
    scores: list[Score]
    weights: list[Importance]


class DriftState(BaseModel):
    id: str
    last_day: date
    reference: float | None
    threshold: float
    current: float | None
    mae: float | None
    review: bool | None


class DriftDay(BaseModel):
    day: date
    rolling: float | None
    daily: float | None


class Drift(Context):
    model: str
    building_id: str
    hours: int
    actual_mean: float | None
    forecast_mean: float | None
    window_days: int
    min_days: int
    absolute: float
    factor: float
    buildings: list[DriftState]
    history: list[DriftDay]


class Check(BaseModel):
    name: str
    status: Literal["ok", "warning", "error"]


class Cleaning(BaseModel):
    id: str
    hours: int
    initial: int | None
    missing: int
    interpolated: int
    discrepant_days: int | None
    consistent: bool | None


class Quality(Context):
    buildings: list[Cleaning]
    checks: list[Check]


class Stage(BaseModel):
    name: str
    seconds: float | None
    success: bool


class Latest(BaseModel):
    source: Source
    status: Literal["unknown", "partial", "failed", "complete"]
    recorded: datetime | None
    seconds: float | None
    stages: list[Stage]


class Description(Context):
    history: Period
    evaluation: Period
    model: str
    capabilities: list[str]
    attribution: str


class Catalog(BaseModel):
    sources: list[Description]
    unavailable: list[Source]


class Building(BaseModel):
    id: str
    use: str
    timezone: str | None
    area_m2: float | None
    models: list[str]


class Inventory(Context):
    items: list[Building]


class Values(BaseModel):
    actual_kwh: float
    predicted_kwh: float | None


class Profile(Values):
    hour: int


class Deviation(BaseModel):
    id: str
    hours: int
    actual_kwh: float
    delta_kwh: float


class Coverage(Context):
    period: Period
    hours: int
    expected_hours: int


class Overview(Coverage):
    model: str
    actual_kwh: float | None
    predicted_kwh: float | None
    wape_pct: float | None
    median_wape_pct: float | None
    alerts: int
    critical: int
    buildings: list[Deviation]
    profile: list[Profile]


class Point(Values):
    timestamp: datetime
    hours: int


class Page(BaseModel):
    total: int
    next_cursor: str | None


class Series(Coverage, Page):
    building_id: str
    model: str | None
    resolution: str
    items: list[Point]


class Detection(BaseModel):
    building_id: str
    start: datetime
    end: datetime
    hours: int
    severity: str
    direction: str
    delta_kwh: float
    peak_sigma: float


class Episode(Detection):
    id: int
    sensitive: bool | None = None
    coincident: int | None = None


class Thresholds(BaseModel):
    attention: float = Field(ge=1.5, le=6)
    critical: float = Field(ge=2, le=8)
    min_hours: int = Field(ge=1, le=24, strict=True)
    critical_hours: int = Field(ge=1, le=48, strict=True)


class Alerts(Context, Page):
    period: Period
    items: list[Episode]
    thresholds: Thresholds | None = None


class Simulation(Context):
    period: Period
    thresholds: Thresholds
    model: str
    items: list[Detection]


class Contribution(BaseModel):
    label: str
    kwh: float


class Decomposition(BaseModel):
    base: float
    adjustment: float
    actual: float
    forecast: float
    contributions: list[Contribution]


class Explanation(Context):
    building_id: str
    episode_id: int
    interpolated: int
    holidays: int
    fallback: int
    peak_time: datetime
    episode: Decomposition
    peak: Decomposition
    groups: list[Contribution]


def detection(row):
    return dict(building_id=row.building_id, start=row.inici, end=row.fi,
                hours=row.hores, delta_kwh=row.exces_kwh, peak_sigma=row.desviacio_max_sigma,
                severity={"atencio": "attention", "critica": "critical"}[row.gravetat],
                direction={"exces": "excess", "defecte": "deficit"}[row.signe])


def paginate(items, limit, cursor, *filters):
    token = fingerprint(*filters)
    offset = 0
    if cursor:
        number, signature = cursor.split("-")
        offset = int(number)
        if signature != fingerprint(token, offset) or offset >= len(items):
            raise HTTPException(409, "Cursor expired or filters changed")
    end = offset + limit
    following = f"{end}-{fingerprint(token, end)}" if end < len(items) else None
    return dict(items=items[offset:end], total=len(items), next_cursor=following)


def window(description, start, end, kind="evaluation"):
    period = description[kind]
    first = start or period["start"]
    last = end or period["end"]
    if not period["start"] <= first <= last <= period["end"]:
        raise HTTPException(422, "Dates outside the selected period or reversed")
    return dict(start=first, end=last)


def find_building(repo, building_id):
    for entry in repo.inventory():
        if entry["id"] == building_id:
            return entry
    raise HTTPException(404, "Building not found in this source")


def router(configs):
    api = APIRouter(prefix="/v2/sources", tags=["v2"])

    @contextmanager
    def open_source(source, run_id):
        if source not in configs:
            raise HTTPException(404, "Source unavailable")
        try:
            repo = Portfolio(configs[source])
            revision = repo.revision()
            if run_id is not None and run_id != revision:
                raise HTTPException(409, "Refresh the source catalog")
            info = repo.describe()
            context = dict(source=source, run_id=revision, time_basis=info["time_basis"])
            yield repo, info, context
            if revision != repo.revision():
                raise HTTPException(409, "Source changed during query")
        except (OSError, ValueError, KeyError, AssertionError, pd.errors.DatabaseError) as exc:
            raise HTTPException(503, "Source incomplete or unavailable") from exc

    @api.get("")
    def sources() -> Catalog:
        available, unavailable = [], []
        for source in configs:
            try:
                with open_source(source, None) as (_, info, context):
                    entry = Description(**(info | context))
                available.append(entry)
            except HTTPException:
                unavailable.append(source)
        return Catalog(sources=available, unavailable=unavailable)

    @api.get("/{source}/buildings")
    def buildings(source: Source, run_id: str | None = None) -> Inventory:
        """Public building attributes and models with evaluation metrics."""
        with open_source(source, run_id) as (repo, _, context):
            return Inventory(**context, items=repo.inventory())

    @api.get("/{source}/overview")
    def overview(source: Source, start: date | None = None, end: date | None = None,
                 run_id: str | None = None) -> Overview:
        """Paired hours only. Buildings sorted by absolute net difference in kWh."""
        with open_source(source, run_id) as (repo, info, context):
            period = window(info, start, end)
            return Overview(**context, period=period, **repo.overview(**period, model=info["model"]))

    @api.get("/{source}/buildings/{building_id}/series")
    def series(source: Source, building_id: BuildingId, run_id: str | None = None,
               kind: Literal["evaluation", "history"] = "evaluation",
               resolution: Literal["hour", "day", "month"] = "day", model: str | None = None,
               start: date | None = None, end: date | None = None,
               limit: Limit = 500, cursor: Cursor = None) -> Series:
        """Inclusive local dates. Sums include available hours only, never imputed zeros."""
        with open_source(source, run_id) as (repo, info, context):
            building = find_building(repo, building_id)
            if kind == "evaluation":
                model = info["model"] if model is None else model
                if model not in building["models"]:
                    raise HTTPException(422, "Model unavailable for this building")
            elif model is not None:
                raise HTTPException(422, "Historical readings have no model")
            period = window(info, start, end, kind)
            data = repo.series(**period, model=model, building=building_id, resolution=resolution)
            page = paginate(data.pop("items"), limit, cursor, context, building_id, kind,
                            model, resolution, str(period))
            return Series(**context, period=period, **data, **page)

    @api.get("/{source}/alerts")
    def alerts(source: Source, run_id: str | None = None, start: date | None = None,
               end: date | None = None, building_id: str | None = Query(None, pattern=r"^ED-[0-9]{3}$"),
               severity: Literal["critical", "attention"] | None = None,
               direction: Literal["excess", "deficit"] | None = None,
               review: bool = False,
               limit: Limit = 100, cursor: Cursor = None) -> Alerts:
        """Return persisted episodes in full if any hour overlaps the local date window."""
        with open_source(source, run_id) as (repo, info, context):
            if building_id:
                find_building(repo, building_id)
            period = window(info, start, end)
            frame = repo.alerts(**period, building=building_id).sort_values(["inici", "id"])
            flags = {}
            settings = None
            if "simulations" in info["capabilities"]:
                settings = defaults(repo.cfg)
                if review:
                    flags = review_flags(repo.db, repo.predictions, context["run_id"], info["model"],
                                         settings["attention"], settings["min_hours"])
            items = [dict(id=r.id, **detection(r), **flags.get(r.id, {})) for r in frame.itertuples()]
            items = [item for item in items if (not severity or item["severity"] == severity)
                     and (not direction or item["direction"] == direction)]
            page = paginate(items, limit, cursor, context, "alerts", building_id, severity,
                            direction, str(period))
            return Alerts(**context, period=period, thresholds=settings, **page)

    @api.post("/{source}/alert-simulations")
    def simulations(source: Source, thresholds: Thresholds, run_id: str,
                    start: date | None = None, end: date | None = None,
                    building_id: str | None = Query(None, pattern=r"^ED-[0-9]{3}$")) -> Simulation:
        if thresholds.critical <= thresholds.attention or thresholds.critical_hours < thresholds.min_hours:
            raise HTTPException(422, "Critical threshold must be higher and duration at least as long")
        with open_source(source, run_id) as (repo, info, context):
            if "simulations" not in info["capabilities"]:
                raise HTTPException(404, "Calibration unavailable")
            if building_id:
                find_building(repo, building_id)
            period = window(info, start, end)
            frame = simulate(repo, info["model"], period, building_id, thresholds)
            return Simulation(**context, period=period, thresholds=thresholds, model=info["model"],
                              items=[detection(row) for row in frame.itertuples()])

    @api.get("/{source}/buildings/{building_id}/explanations")
    def explanations(source: Source, building_id: BuildingId, episode_id: int,
                     run_id: str) -> Explanation:
        with open_source(source, run_id) as (repo, info, context):
            if "shap" not in info["capabilities"]:
                raise HTTPException(404, "SHAP unavailable")
            settings = defaults(repo.cfg)
            data = explanation(repo, building_id, episode_id, settings["attention"], settings["min_hours"])
            if not data:
                raise HTTPException(404, "Explanation unavailable")
            return Explanation(**context, **data)

    @api.get("/{source}/models")
    def models(source: Source, run_id: str | None = None,
               building_id: str | None = Query(None, pattern=r"^ED-[0-9]{3}$")) -> Comparison:
        with open_source(source, run_id) as (repo, info, context):
            weights = []
            if building_id:
                find_building(repo, building_id)
                if "shap" in info["capabilities"]:
                    weights = monitoring.feature_weights(repo, building_id)
            return Comparison(**context, selected=info["model"], scores=monitoring.scores(repo), weights=weights)

    @api.get("/{source}/drift")
    def drift(source: Source, run_id: str | None = None, model: str | None = None,
              building_id: str | None = Query(None, pattern=r"^ED-[0-9]{3}$")) -> Drift:
        with open_source(source, run_id) as (repo, info, context):
            model = model or info["model"]
            if not any(model in b["models"] and (not building_id or b["id"] == building_id)
                       for b in repo.inventory()):
                raise HTTPException(422, "Model unavailable for this building")
            return Drift(**context, **monitoring.drift(repo, model, info["evaluation"]["end"], building_id))

    @api.get("/{source}/quality")
    def quality(source: Source, run_id: str | None = None) -> Quality:
        with open_source(source, run_id) as (repo, _, context):
            return Quality(**context, **monitoring.quality(repo))

    @api.get("/{source}/runs")
    def runs(source: Source) -> Latest:
        """Latest recorded attempt, even if a failure prevented producing a data revision."""
        if source not in configs:
            raise HTTPException(404, "Source unavailable")
        return Latest(source=source, **monitoring.latest(configs[source]))

    return api
