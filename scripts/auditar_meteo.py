"""Compara temperaturas a distintas horas sin alterar los datos de entrenamiento."""

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd
import requests


def comparar(directorio: Path) -> pd.DataFrame:
    clima = pd.read_parquet(directorio / "weather.parquet")
    bdg = pd.read_parquet(directorio / "weather_bdg2.parquet")
    filas = []
    for sitio, grupo in clima[clima["font"] == "nasa_power"].groupby("site_id"):
        nasa = grupo[grupo["timestamp"] < "2017-10-01"].set_index("timestamp")["temperatura"]
        local = bdg[bdg["site_id"] == sitio].groupby("timestamp")["airTemperature"].mean()
        # Para cada hora t de BDG2 se consulta NASA en t+h. Mismas filas para todos los h.
        diferencias = pd.DataFrame({
            h: (nasa.shift(-h, freq="h") - local).abs() for h in range(-4, 5)
        }).dropna()
        for periodo, datos in diferencias.groupby(diferencias.index.to_period("Q")):
            if periodo >= pd.Period("2017Q4"):
                continue
            mae = datos.mean()
            filas.append({"sitio": sitio, "trimestre": str(periodo), "horas": len(datos),
                          "mae_0": mae[0], "mejor_h": mae.idxmin(), "mae_min": mae.min(),
                          "diferencia_c": mae[0] - mae.min()})
    return pd.DataFrame(filas)


def temperatura_utc(sede) -> pd.Series:
    params = {"start": "20151231", "end": "20171001", "latitude": round(sede.lat, 4),
              "longitude": round(sede.lng, 4), "parameters": "T2M", "community": "RE",
              "format": "JSON", "time-standard": "UTC"}
    respuesta = requests.get("https://power.larc.nasa.gov/api/temporal/hourly/point", params=params, timeout=60)
    respuesta.raise_for_status()
    datos = respuesta.json()
    if datos["header"]["time_standard"] != "UTC":
        raise ValueError("NASA no devolvió datos UTC")
    serie = pd.Series(datos["properties"]["parameter"]["T2M"])
    serie.index = pd.to_datetime(serie.index, format="%Y%m%d%H")
    return serie.replace(datos["header"]["fill_value"], float("nan"))


def comparar_utc(directorio: Path) -> pd.DataFrame:
    """Contrasta LST y hora civil en las mismas horas previas a la prueba."""
    with closing(sqlite3.connect((directorio.parent / "enersight.db").as_uri() + "?mode=ro", uri=True)) as db:
        sedes = pd.read_sql("SELECT DISTINCT site_id, lat, lng, timezone FROM buildings", db)
    clima = pd.read_parquet(directorio / "weather.parquet")
    bdg = pd.read_parquet(directorio / "weather_bdg2.parquet")
    filas = []
    for sede in sedes.dropna().itertuples():
        sitio = sede.site_id
        lst = clima[(clima.site_id == sitio) & (clima.font == "nasa_power")].set_index("timestamp").temperatura
        if lst.empty:
            continue
        utc = temperatura_utc(sede)
        civil = utc.copy()
        civil.index = utc.index.tz_localize("UTC").tz_convert(sede.timezone).tz_localize(None)
        # Excluir ambas horas repetidas en otoño. La hora inexistente de primavera queda fuera al cruzar.
        civil = civil[~civil.index.duplicated(keep=False)]
        local = bdg[bdg.site_id == sitio].groupby("timestamp").airTemperature.mean()
        conjunto = pd.concat({"bdg": local, "lst": lst, "civil": civil}, axis=1, sort=True).dropna()
        conjunto = conjunto[conjunto.index < "2017-10-01"]
        for periodo, g in conjunto.groupby(conjunto.index.to_period("Q")):
            filas.append({"sitio": sitio, "zona": sede.timezone, "trimestre": str(periodo),
                          "horas": len(g), "mae_lst": (g.lst - g.bdg).abs().mean(),
                          "mae_civil": (g.civil - g.bdg).abs().mean()})
    return pd.DataFrame(filas)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directorio", type=Path, help="Carpeta de datos procesados de BDG2")
    parser.add_argument("--utc", action="store_true", help="Consultar NASA en UTC y comparar con hora civil")
    args = parser.parse_args()
    analizar = comparar_utc if args.utc else comparar
    print(analizar(args.directorio.resolve()).round(4).to_csv(index=False), end="")
