"""Repetición de las decisiones fijadas con 2025, sin reelección en prueba."""
import numpy as np
import pandas as pd

from seleccion_34 import CORTES, RUTA, evaluar, resumir, seleccionar


def repetir(decisiones, ensayos, anterior):
    politicas = ["comun", "familia", "libre", "prudente", "xgb_ajustado"]
    resultados = []
    for semilla in (42, 17, 73, 101, 2026):
        prueba = ensayos[ensayos.semilla == semilla].copy()
        ref = anterior[anterior.semilla == semilla].copy()
        if (len(ref) != len(decisiones) or ref.edificio.duplicated().any()
                or not prueba.n.eq(prueba.edificio.map(ref.set_index("edificio").n)).all()):
            raise ValueError("Horas o edificios incompatibles con 3.3")
        base = ref.assign(modelo="xgb_33")[prueba.columns]
        prueba = pd.concat([prueba[prueba.modelo != "xgb_33"], base], ignore_index=True)
        filas = evaluar(decisiones, prueba)
        filas = filas[filas.politica.isin([*politicas, "xgb_33"])].copy()
        if len(filas) != len(ref)*6 or not np.isfinite(filas[["cv", "wape"]]).all().all():
            raise ValueError("Comparación incompleta")
        resultados.append(filas)
    return pd.concat(resultados, ignore_index=True)


if __name__ == "__main__":
    decisiones = seleccionar(pd.read_csv(RUTA / "validacion.csv"))
    decisiones = decisiones[decisiones.inicio == CORTES[-1]]
    ensayos = pd.concat([pd.read_csv(RUTA / f"{nombre}.csv") for nombre in ("prueba", "confirmacion")])
    ref = pd.read_csv(RUTA.parent / "bloque33/contraste.csv")
    ref = ref[(ref.inicio == CORTES[-1]) & (ref.variante == "conjunto")]
    filas = repetir(decisiones, ensayos, ref)
    filas.to_csv(RUTA / "repeticiones.csv", index=False)
    edificios = filas.groupby(["inicio", "edificio", "politica", "modelo"], as_index=False).agg(
        n=("n", "first"), cv=("cv", "median"), wape=("wape", "median"),
        delta_cv=("delta_cv", "median"), delta_wape=("delta_wape", "median"))
    edificios.to_csv(RUTA / "edificios.csv", index=False, float_format="%.6f")
    resumen = resumir(edificios)
    resumen.to_csv(RUTA / "estabilidad.csv", index=False, float_format="%.6f")
    print(resumen.round(4).to_string(index=False))
    print(filas.groupby(["politica", "semilla"]).cv.median().unstack().round(4).to_string())
