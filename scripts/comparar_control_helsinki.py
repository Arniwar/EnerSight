"""Compara dos ejecuciones de Helsinki sobre idénticos objetivos y horas."""
from pathlib import Path

import pandas as pd

from enersight.models.metriques import cv_rmse, wape

BASE = Path("reports/fase2")
CLAVES = ["building_id", "timestamp", "conjunt", "model"]


def comparar(antes, despues):
    pares = antes.merge(despues, on=CLAVES, suffixes=("_antes", "_despues"), validate="one_to_one")
    iguales = pares[pares.real_antes.eq(pares.real_despues)]
    filas = []
    for (periodo, modelo, edificio), g in iguales.groupby(["conjunt", "model", "building_id"]):
        fila = dict(periodo=periodo, modelo=modelo, edificio=edificio, horas=len(g))
        for fase in ("antes", "despues"):
            pred = g["prediccio_" + fase]
            fila["cv_" + fase] = cv_rmse(g.real_antes, pred)
            fila["wape_" + fase] = wape(g.real_antes, pred)
        filas.append(fila)
    tabla = pd.DataFrame(filas)
    tabla["mejora"] = tabla.cv_despues < tabla.cv_antes
    return tabla


if __name__ == "__main__":
    rutas = [BASE / "antes_control", Path("data/helsinki")]
    pred = [pd.read_parquet(r / "processed/predictions.parquet") for r in rutas]
    tabla = comparar(*pred)
    tabla.to_csv(BASE / "comparacion_control.csv", index=False)
    grupos = tabla.groupby(["periodo", "modelo"])
    print(grupos.agg({"horas": "sum", "edificio": "count", "cv_antes": "median", "cv_despues": "median",
                      "wape_antes": "median", "wape_despues": "median", "mejora": "sum"}).round(4).to_string())
    for df in pred:
        print(df.groupby(["conjunt", "model"]).size())
