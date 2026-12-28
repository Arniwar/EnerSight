"""Compara umbrales con ventanas de 2025 y perturbaciones controladas."""
from pathlib import Path

import numpy as np
import pandas as pd

from enersight.alertes.deteccio import afegir_z, detectar_alertes, estimar_sigma
from enersight.alertes.calibracio import combinar_sigma

OUT = Path("reports/fase2/alertas")


def tirada(z, k, n):
    return np.lib.stride_tricks.sliding_window_view(z > k, n, axis=1).all(axis=2).any(axis=1)


def ensayar(datos, sigma, k, kc):
    """Bloques de 12 h sin huecos. Inyecciones solo en la copia del consumo."""
    df = afegir_z(datos, sigma).sort_values(["building_id", "timestamp"])
    bloques = df.groupby(["building_id", df.timestamp.dt.floor("12h")])
    df = df[bloques.timestamp.transform("size").eq(12)]
    z = df.z.to_numpy().reshape(-1, 12)
    real = (df.residu + df.prediccio).clip(lower=0)
    escala = (real / df.sigma).to_numpy().reshape(-1, 12)
    resultado = {"bloques": len(z)}
    for cambio in (0.50, 0.75):
        for nivel, limite, horas in [("aviso", k, 3), ("critica", kc, 6)]:
            aciertos = 0
            posibles = 0
            for signo in (1, -1):
                ya = tirada(signo*z, limite, horas)
                detectada = tirada(signo*z + cambio*escala, limite, horas)
                aciertos += (detectada & ~ya).sum()
                posibles += (~ya).sum()
            resultado[f"{nivel}_{int(100*cambio)}"] = 100 * aciertos / posibles
    return resultado


def comparar(r):
    r = r[(r.model == "xgboost") & (r.timestamp < "2026-01-01")]
    filas = []
    for inicio in pd.to_datetime(["2025-07-01", "2025-10-01"]):
        pasado = r[r.timestamp < inicio]
        prueba = r[(r.timestamp >= inicio) & (r.timestamp < inicio + pd.DateOffset(months=3))]
        for ventana in ("8s", "acumulada", "mixta"):
            ref = pasado if ventana == "acumulada" else pasado[pasado.timestamp >= inicio - pd.Timedelta(weeks=8)]
            sigma = estimar_sigma(ref)
            if ventana == "mixta":
                sigma = combinar_sigma(sigma, pasado)
            for k, kc in [(3, 4), (3.5, 4.5), (4, 5)]:
                a = detectar_alertes(prueba, sigma, k, 3, kc, 6)
                filas.append(dict(inicio=inicio, ventana=ventana, k=k, kc=kc, alertas=len(a),
                                  criticas=a.gravetat.eq("critica").sum(), **ensayar(prueba, sigma, k, kc)))
    return pd.DataFrame(filas)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    tabla = comparar(pd.read_parquet("data/helsinki/processed/residus_calibracio.parquet"))
    tabla.to_csv(OUT / "sensibilidad.csv", index=False)
    print(tabla.to_string(index=False, float_format="%.2f"))
