"""Comprobación local de dos ejecuciones aisladas. Requiere PYTHONPATH=src."""
import argparse
import json
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd


def comprobar(ruta, fuente):
    n, horas, inicio = {"demo": (6, 17544, "2017-10-01"), "bdg2": (30, 17544, "2017-10-01"),
                        "helsinki": (40, 25560, "2026-01-01")}[fuente]
    proc, inf = ruta / "processed", ruta / "informes"
    with sqlite3.connect((ruta / "enersight.db").resolve().as_uri() + "?mode=ro", uri=True) as db:
        edificios = pd.read_sql("select building_id from buildings", db)
        alertas = pd.read_sql("select * from alerts", db)
    if len(edificios) != n or not edificios.building_id.is_unique:
        raise ValueError(f"{ruta}: inventario incorrecto")
    lecturas = pd.read_parquet(proc / "readings.parquet")
    if len(lecturas) != n * horas or lecturas.duplicated(["building_id", "timestamp"]).any():
        raise ValueError(f"{ruta}: rejilla incompleta o duplicada")
    if fuente == "helsinki" and lecturas.loc[lecturas.estat_diari != "conforme", "consum_kwh"].notna().any():
        raise ValueError("Se han utilizado días sin verificar")
    modelo = json.loads((inf / "seleccio_model.json").read_text(encoding="utf8"))["model_seleccionat"]
    pred = pd.read_parquet(proc / "predictions.parquet")
    if not pred.timestamp.ge(inicio).eq(pred.conjunt.eq("prova")).all():
        raise ValueError(f"{ruta}: partición temporal incorrecta")
    if not np.isfinite(pred[["real", "prediccio", "residu"]]).all().all():
        raise ValueError(f"{ruta}: predicciones no finitas")
    if set(pred.loc[(pred.model == modelo) & (pred.conjunt == "prova"), "building_id"]) != set(edificios.building_id):
        raise ValueError(f"{ruta}: cobertura insuficiente del ganador")
    csv = pd.read_csv(inf / "alertes.csv")
    if not alertas.model.eq(modelo).all():
        raise ValueError(f"{ruta}: alertas de otro modelo")
    pd.testing.assert_frame_equal(alertas[csv.columns], csv, check_dtype=False, atol=0.005001, rtol=0)
    print(ruta, modelo, len(pred), len(alertas), int(alertas.gravetat.eq("critica").sum()))
    pred = pred.set_index(["model", "building_id", "timestamp"]).sort_index()
    if not pred.index.is_unique:
        raise ValueError(f"{ruta}: predicciones duplicadas")
    return modelo, pred, csv


def comparar(primera, segunda, fuente, multiplataforma=False):
    m1, a, x = comprobar(primera, fuente)
    m2, b, y = comprobar(segunda, fuente)
    if m1 != m2:
        raise ValueError("Cambió el modelo seleccionado")
    pd.testing.assert_index_equal(a.index, b.index)
    np.testing.assert_allclose(a.real, b.real, atol=1e-8, rtol=1e-10)
    print("Máxima diferencia absoluta por modelo (kWh)")
    print((a.prediccio - b.prediccio).abs().groupby(level="model").max())
    claves = ["building_id", "inici", "fi", "gravetat", "signe"]
    print("Episodios idénticos:", len(x.merge(y, on=claves, validate="one_to_one")), "/", len(x), len(y))
    if not multiplataforma:
        np.testing.assert_array_equal(a.prediccio, b.prediccio)
        pd.testing.assert_frame_equal(x, y, check_exact=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fuente", choices=["demo", "bdg2", "helsinki"])
    parser.add_argument("primera", type=Path)
    parser.add_argument("segunda", type=Path)
    parser.add_argument("--multiplataforma", action="store_true",
                        help="Exigir mismas claves, consumos y ganador. Informar de diferencias en predicciones y alertas.")
    args = parser.parse_args()
    comparar(args.primera, args.segunda, args.fuente, args.multiplataforma)
