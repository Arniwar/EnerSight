"""Selección con validación de origen expansivo, independiente del periodo evaluado."""
import numpy as np
import pandas as pd

from ajuste_34 import CORTES, REJILLA, RUTA

MODELOS = ["baseline", "ridge", "random_forest", *REJILLA]


def comprobar(datos, cortes, edificios):
    claves = ["edificio", "inicio", "modelo"]
    esperado = pd.MultiIndex.from_product([edificios, cortes, MODELOS], names=claves)
    if (datos.duplicated(claves).any() or not datos.set_index(claves).index.sort_values().equals(
            esperado.sort_values()) or not datos.semilla.eq(42).all()):
        raise ValueError("Cobertura incompleta o duplicada")
    if (not np.isfinite(datos[["cv", "wape", "n"]]).all().all() or datos.n.le(0).any()
            or not datos.groupby(["edificio", "inicio"]).n.nunique().eq(1).all()):
        raise ValueError("Métricas inválidas u horas sin emparejar")


def elegir(historial, inicio):
    if historial.inicio.ge(inicio).any() or historial.inicio.nunique() < 2:
        raise ValueError("Se requieren dos o más trimestres anteriores")
    # La política común da el mismo peso a cada trimestre y usa la mediana de edificios.
    matriz = historial.pivot(index=["edificio", "inicio"], columns="modelo", values="cv")
    puntuaciones = matriz.groupby(level="inicio").median().mean()
    xgb = puntuaciones[list(REJILLA)].idxmin()
    familias = [xgb, "ridge", "random_forest"]
    comun = puntuaciones[familias].idxmin()
    medias = matriz.groupby(level="edificio").mean()
    local = medias[familias].idxmin(axis=1)
    flexible = medias[[*REJILLA, "ridge", "random_forest"]].idxmin(axis=1)
    decisiones = pd.DataFrame({"comun": comun, "familia": local, "libre": flexible,
                               "xgb_ajustado": xgb}, index=medias.index)
    # Solo cambiar de familia con al menos 0,5 puntos y victorias en el 75 % de cortes.
    decisiones["prudente"] = comun
    for ed, candidato in local.items():
        ganancia = matriz.loc[ed, comun] - matriz.loc[ed, candidato]
        if ganancia.mean() >= 0.5 and (ganancia > 0).mean() >= 0.75:
            decisiones.loc[ed, "prudente"] = candidato
    return decisiones.reset_index().assign(inicio=inicio)


def evaluar(decisiones, prueba):
    claves = ["edificio", "inicio"]
    largos = decisiones.melt(id_vars=claves, var_name="politica", value_name="modelo")
    fijos = prueba[claves + ["modelo"]].assign(politica=prueba.modelo)
    filas = pd.concat([largos, fijos]).merge(prueba, on=claves + ["modelo"], how="left",
                                             validate="many_to_one")
    if filas.cv.isna().any():
        raise ValueError("Falta una predicción seleccionada")
    for metrica in ("cv", "wape"):
        ref = filas[filas.politica == "comun"].set_index(claves)[metrica]
        filas["delta_" + metrica] = filas[metrica] - filas.set_index(claves).index.map(ref)
    return filas


def resumir(filas):
    return filas.groupby(["inicio", "politica"]).agg(
        edificios=("edificio", "size"), horas=("n", "sum"), cv=("cv", "median"),
        wape=("wape", "median"), media_cv=("cv", "mean"), p90=("cv", lambda x: x.quantile(.9)),
        mejoran=("delta_cv", lambda x: (x < -1e-8).sum()),
        empeoran=("delta_cv", lambda x: (x > 1e-8).sum())).reset_index()


def seleccionar(validacion):
    edificios = sorted(validacion.edificio.unique())
    if len(edificios) != 40:
        raise ValueError("Se requieren los 40 edificios de Helsinki")
    comprobar(validacion, CORTES[:-1], edificios)
    return pd.concat([elegir(validacion[validacion.inicio < corte], corte)
                      for corte in CORTES[2:]], ignore_index=True)


if __name__ == "__main__":
    val = pd.read_csv(RUTA / "validacion.csv")
    decisiones = seleccionar(val)
    decisiones.to_csv(RUTA / "decisiones.csv", index=False)
    tabla = val.groupby(["modelo", "inicio"]).cv.median().unstack()
    tabla["media"] = tabla.mean(axis=1)
    tabla.sort_values("media").to_csv(RUTA / "ranking.csv", float_format="%.6f")
    print(tabla.sort_values("media").round(4).to_string())
    if (RUTA / "prueba.csv").exists():
        prueba = pd.read_csv(RUTA / "prueba.csv")
        comprobar(prueba, CORTES[-1:], sorted(val.edificio.unique()))
        datos = pd.concat([val[val.inicio >= CORTES[2]], prueba], ignore_index=True)
        detalle = evaluar(decisiones, datos)
        detalle.to_csv(RUTA / "detalle.csv", index=False)
        resumen = resumir(detalle)
        resumen.to_csv(RUTA / "resumen.csv", index=False, float_format="%.6f")
        print(resumen[resumen.inicio == CORTES[-1]].round(4).to_string(index=False))
