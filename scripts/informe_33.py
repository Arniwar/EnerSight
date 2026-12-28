"""Compara las variantes del bloque 3.3 con idénticos edificios, horas y semillas."""
from pathlib import Path

import numpy as np
import pandas as pd

RUTA = Path("reports/fase3/bloque33")
CLAVES = ["inicio", "edificio", "semilla"]
MODELOS = ["base", "conjunto", "sin_horario", "sin_tendencia", "solo_lag7"]


def comparar(tabla, respaldo, contraste=None):
    general = tabla[tabla.variante.isin(MODELOS)].copy()
    grupos = general.groupby(CLAVES)
    if not (grupos.n.nunique().eq(1) & grupos.size().eq(5) & grupos.variante.nunique().eq(5)).all():
        raise ValueError("Comparación sin emparejar")
    sin = general[general.variante == "sin_horario"].set_index(CLAVES).sort_index()
    mod = respaldo[respaldo.variante == "sin_horario"].set_index(CLAVES).sort_index()
    pd.testing.assert_index_equal(sin.index, mod.index)
    np.testing.assert_array_equal(sin.n, mod.n)
    np.testing.assert_allclose(sin.cv, mod.original, rtol=0, atol=1e-8)
    mod = mod.assign(variante="sin_horario_respaldo", variables=sin.variables)
    todo = pd.concat([general, mod.reset_index()[general.columns]], ignore_index=True)
    if contraste is not None:
        completo = general[general.variante == "conjunto"].set_index(CLAVES).sort_index()
        for caso in ("conjunto", "quitar_lag14"):
            prueba = contraste[contraste.variante == caso].set_index(CLAVES).sort_index()
            pd.testing.assert_index_equal(completo.index, prueba.index)
            np.testing.assert_array_equal(completo.n, prueba.n)
            np.testing.assert_array_equal(mod.faltan, prueba.faltan)
            if caso == "conjunto":
                np.testing.assert_allclose(completo.cv, prueba.original, rtol=0, atol=1e-8)
            prueba = prueba.assign(variante=caso + "_respaldo",
                                   variables=completo.variables - int(caso == "quitar_lag14"))
            todo = pd.concat([todo, prueba.reset_index()[general.columns]], ignore_index=True)
    if todo.isna().any().any():
        raise ValueError("Valores ausentes")
    ref = todo[todo.variante == "conjunto"][CLAVES + ["cv"]].rename(columns={"cv": "completo"})
    todo = todo.merge(ref, on=CLAVES, validate="many_to_one")
    todo["delta"] = todo.cv - todo.completo
    edificios = todo.groupby(["inicio", "variante", "edificio"]).agg(
        n=("n", "first"), cv=("cv", "median"), wape=("wape", "median"),
        delta=("delta", "median"), variables=("variables", "first")).reset_index()
    return edificios.groupby(["inicio", "variante"]).agg(
        edificios=("edificio", "size"), horas=("n", "sum"), minimo=("variables", "min"),
        maximo=("variables", "max"), cv=("cv", "median"), wape=("wape", "median"),
        delta=("delta", "median"), mejoran=("delta", lambda x: (x < -1e-8).sum())).reset_index()


def diagnosticar(ruta, edificio, semillas):
    filas = []
    for semilla in semillas:
        nombre = f"{edificio}_{semilla}.parquet"
        df = pd.read_parquet(ruta / nombre)
        mod = pd.read_parquet(ruta / ("respaldo_" + nombre))
        np.testing.assert_array_equal(df.timestamp, mod.timestamp)
        np.testing.assert_array_equal(df.conjunto, mod.original)
        df["respaldo"] = mod.respaldo.to_numpy()
        df["semilla"] = semilla
        filas.append(df)
    horas = pd.concat(filas, ignore_index=True)
    horas["dia"] = horas.timestamp.dt.date
    horas["falta_lag7"] = horas.lag7.isna()
    for modelo in ("base", "conjunto", "respaldo"):
        horas["sse_" + modelo] = (horas[modelo] - horas.consum_kwh)**2
    horas["exceso"] = horas.sse_conjunto - horas.sse_base
    diario = horas.groupby(["dia", "falta_lag7", "semilla"])[
        ["sse_base", "sse_conjunto", "sse_respaldo", "exceso"]].sum().groupby(level=[0, 1]).mean()
    diario.reset_index().sort_values("exceso", ascending=False).to_csv(
        ruta / f"diagnostico_{edificio}.csv", index=False)
    return horas.groupby("timestamp")[["consum_kwh", "base", "conjunto", "respaldo",
                                        "lag7", "lag14", "exceso"]].mean().nlargest(5, "exceso")


if __name__ == "__main__":
    tabla = pd.concat([pd.read_csv(RUTA / f"detalle_{a}.csv") for a in (2025, 2026)])
    respaldo = pd.read_csv(RUTA / "respaldo.csv")
    contraste = pd.read_csv(RUTA / "contraste.csv")
    resumen = comparar(tabla, respaldo, contraste)
    if len(resumen) != 40 or not resumen.edificios.eq(40).all():
        raise ValueError("Faltan periodos o edificios")
    resumen.to_csv(RUTA / "resumen.csv", index=False, float_format="%.6f")
    aux = respaldo[respaldo.variante == "conjunto"].assign(variante="conjunto_respaldo")
    centros = tabla[(tabla.inicio == "2026-01-01") & tabla.edificio.isin(aux.edificio)]
    sin14 = contraste[(contraste.variante == "quitar_lag14") & contraste.edificio.isin(aux.edificio)
                      & (contraste.inicio == "2026-01-01")].assign(variante="quitar_lag14_respaldo")
    casos = pd.concat([centros, aux, sin14, respaldo[(respaldo.variante == "sin_horario") &
                       (respaldo.inicio == "2026-01-01") & respaldo.edificio.isin(aux.edificio)]
                       .assign(variante="sin_horario_respaldo")])
    casos.groupby(["edificio", "variante"])[["cv", "wape"]].median().to_csv(
        RUTA / "excepciones.csv", float_format="%.6f")
    picos = {e: diagnosticar(RUTA, e, aux.semilla.unique()) for e in aux.edificio.unique()}
    pd.concat(picos, names=["edificio", "timestamp"]).to_csv(RUTA / "picos.csv", float_format="%.6f")
