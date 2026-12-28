"""
EnerSight · M4 — Seguiment de la deriva del model (WAPE mòbil)
==============================================================
Responsable: Ian Flores Fernández (TEA4 · apartat 3.8 de la memòria)

El WAPE mòbil divideix els errors absoluts acumulats pel consum absolut
de tota la finestra. El llindar usa el WAPE de validació del mateix model.
Les funcions de MAPE es conserven per reproduir la versió acadèmica.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

PER_DEFECTE = {"finestra_dies": 30, "llindar_absolut_pct": 20.0, "factor_relatiu": 1.5, "min_dies": 7}


def _mape_dia(grup: pd.DataFrame) -> float:
    real, pred = grup["real"].to_numpy(float), grup["prediccio"].to_numpy(float)
    mascara = np.abs(real) > 1e-9
    if not mascara.any():
        return np.nan
    return float(100 * np.mean(np.abs((real[mascara] - pred[mascara]) / real[mascara])))


def mape_diari(prediccions: pd.DataFrame) -> pd.DataFrame:
    """MAPE de cada edifici i dia (columnes: building_id, dia, mape)."""
    if prediccions.empty:
        return pd.DataFrame(columns=["building_id", "dia", "mape"])
    df = prediccions.assign(dia=pd.to_datetime(prediccions["timestamp"]).dt.normalize())
    files = [
        {"building_id": e, "dia": d, "mape": _mape_dia(g)}
        for (e, d), g in df.groupby(["building_id", "dia"], sort=True)
    ]
    return pd.DataFrame(files)


def mape_mobil(prediccions: pd.DataFrame, finestra_dies: int = 30, min_dies: int = 7) -> pd.DataFrame:
    """MAPE mòbil per edifici: mitjana dels MAPE diaris dels últims `finestra_dies` dies.

    Els primers dies (menys de `min_dies` de dades) queden buits per no avisar
    amb massa poca informació.
    """
    diari = mape_diari(prediccions)
    if diari.empty:
        return diari.assign(mape_mobil=pd.Series(dtype=float))
    diari = diari.sort_values(["building_id", "dia"])
    diari["mape_mobil"] = (
        diari.groupby("building_id")["mape"]
        .transform(lambda s: s.rolling(finestra_dies, min_periods=min_dies).mean())
    )
    return diari.reset_index(drop=True)


def wape_mobil(prediccions: pd.DataFrame, finestra_dies: int = 30, min_dies: int = 7) -> pd.DataFrame:
    """WAPE i MAE de la finestra de calendari, amb un mínim de dies observats."""
    if not 1 <= min_dies <= finestra_dies:
        raise ValueError("Cal que 1 <= min_dies <= finestra_dies")
    df = prediccions.dropna(subset=["timestamp", "real", "prediccio"])
    if df.empty:
        return pd.DataFrame(columns=["building_id", "dia", "wape", "wape_mobil", "mae_mobil"])
    diari = df.assign(
        dia=pd.to_datetime(df["timestamp"]).dt.normalize(),
        error=(df["real"] - df["prediccio"]).abs(),
        consum=df["real"].abs(),
    ).groupby(["building_id", "dia"]).agg(
        error=("error", "sum"), consum=("consum", "sum"), hores=("real", "size")
    )
    totals = (diari.reset_index().set_index("dia").groupby("building_id")
              .rolling(f"{finestra_dies}D", min_periods=min_dies).sum())
    diari["wape"] = 100 * diari.error / diari.consum.replace(0, np.nan)
    diari["wape_mobil"] = 100 * totals.error / totals.consum.replace(0, np.nan)
    diari["mae_mobil"] = totals.error / totals.hores
    return diari[["wape", "wape_mobil", "mae_mobil"]].reset_index()


def llindar_reentrenament(wape_referencia: float, cfg: dict | None = None) -> float:
    c = {**PER_DEFECTE, **(cfg or {})}
    ref = 0.0 if wape_referencia is None or np.isnan(wape_referencia) else float(wape_referencia)
    return max(float(c["llindar_absolut_pct"]), float(c["factor_relatiu"]) * ref)


def estat_deriva(prediccions: pd.DataFrame, metriques: pd.DataFrame, model: str, cfg: dict | None = None) -> pd.DataFrame:
    """Estat de deriva de cada edifici per a un model.

    `prediccions`: taula del contracte (building_id, timestamp, model, conjunt, real, prediccio...).
    `metriques`:   metriques_per_edifici.csv (per obtenir el WAPE de validació de referència).

    Retorna una fila per edifici: building_id, wape_referencia, wape_mobil_actual,
    llindar, cal_reentrenar, dia.
    """
    c = {**PER_DEFECTE, **(cfg or {})}
    pred = prediccions[(prediccions["model"] == model) & (prediccions["conjunt"] == "prova")]
    mobil = wape_mobil(pred, c["finestra_dies"], c["min_dies"])
    if mobil.empty:
        return pd.DataFrame(columns=["building_id", "dia", "mae_mobil", "wape_referencia", "wape_mobil_actual", "llindar", "cal_reentrenar"])
    ultim = mobil.sort_values("dia").groupby("building_id").tail(1)
    ref = (metriques[(metriques["model"] == model) & (metriques["conjunt"] == "validacio")]
           .set_index("building_id")["wape"])
    out = pd.DataFrame({
        "building_id": ultim["building_id"].to_numpy(),
        "dia": ultim["dia"].to_numpy(),
        "wape_referencia": ultim["building_id"].map(ref).to_numpy(dtype=float),
        "mae_mobil": ultim["mae_mobil"].to_numpy(dtype=float),
        "wape_mobil_actual": ultim["wape_mobil"].to_numpy(dtype=float),
    })
    # La taula mostra l'estat a una mateixa data, encara que les sèries acabin abans.
    tall = pd.to_datetime(prediccions.loc[prediccions["conjunt"] == "prova", "timestamp"]).max().normalize()
    out.loc[out["dia"] < tall, ["mae_mobil", "wape_mobil_actual"]] = np.nan
    out["llindar"] = [llindar_reentrenament(r, c) for r in out["wape_referencia"]]
    out["cal_reentrenar"] = out["wape_mobil_actual"] > out["llindar"]
    return out.sort_values(["cal_reentrenar", "wape_mobil_actual"], ascending=[False, False]).reset_index(drop=True)
