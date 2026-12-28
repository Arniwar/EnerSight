"""Revisión emparejada de alertas y explicación de la energía esperada por episodio."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from calibrar_36 import RUTA, elegir, escala
from enersight.alertes.deteccio import afegir_z, detectar_alertes
from enersight.models.explicacions import enriquecer
from revisar_alertas_helsinki import revisar


def cargar(ruta):
    anterior = pd.read_parquet(ruta / "processed/predictions.parquet").query(
        "model=='xgboost' and conjunt=='prova'")
    claves = ["building_id", "timestamp"]
    partes = []
    for ed in sorted(anterior.building_id.unique()):
        x = pd.read_parquet(RUTA.parent / f"bloque35/{ed}.parquet")
        if x.us_principal.eq("Office").all():
            x["vacaciones"] = 0
        partes.append(x.assign(building_id=ed, model="xgb_lento", prediccio=x.prediccion,
                               residu=x.consum_kwh-x.prediccion))
    datos = pd.concat(partes, ignore_index=True)
    antiguo = anterior.set_index(claves).sort_index()
    nuevo = datos.set_index(claves).sort_index()
    pd.testing.assert_index_equal(antiguo.index, nuevo.index)
    np.testing.assert_allclose(antiguo.real, nuevo.consum_kwh, atol=1e-8, rtol=0)
    np.testing.assert_array_equal(antiguo.laborable, nuevo.laborable)
    if len(datos) != 284392 or not nuevo.index.is_unique:
        raise ValueError("Cobertura incompatible con 3.5")
    return datos


def revisar_perdidas(antes, datos, ruta, sigma):
    """Separa el efecto de cambiar la predicción del de cambiar la escala."""
    antigua = pd.read_parquet(ruta / "processed/predictions.parquet").query(
        "model=='xgboost' and conjunt=='prova'")
    previa = pd.read_parquet(ruta / "processed/sigma.parquet").query("model=='xgboost'")
    claves = ["building_id", "timestamp"]
    viejo = afegir_z(antigua, previa).set_index(claves).sort_index()
    nuevo = afegir_z(datos, sigma).set_index(claves).sort_index()
    filas = []
    for r in antes.query("gravetat=='critica' and solapes==0").itertuples():
        a = viejo.loc[r.building_id].loc[r.inici:r.fi]
        b = nuevo.loc[r.building_id].loc[r.inici:r.fi]
        signo = 1 if r.signe == "exces" else -1
        def conserva(residuo, escala):
            return (signo*residuo/escala > 3).rolling(3).sum().eq(3).any()
        filas.append(dict(edificio=r.building_id, inicio=r.inici, fin=r.fi,
                          real=a.real.sum(), anterior=a.prediccio.sum(), nuevo=b.prediccio.sum(),
                          solo_modelo=conserva(b.residu, a.sigma), solo_escala=conserva(a.residu, b.sigma),
                          mae_anterior=a.residu.abs().mean(), mae_nuevo=b.residu.abs().mean()))
    return pd.DataFrame(filas)


def ejecutar(ruta):
    decision = elegir(pd.read_csv(RUTA / "validacion.csv"))
    sigma = pd.read_csv(RUTA / "sigma.csv")
    if len(sigma) != 80 or not sigma.sigma.gt(0).all() or not sigma.model.eq("xgb_lento").all():
        raise ValueError("Escalas de XGBoost incompletas")
    datos = cargar(ruta)
    edificios = datos[["building_id", "us_principal"]].drop_duplicates()
    calidad = pd.read_parquet(ruta / "processed/features.parquet",
                              columns=["building_id", "timestamp", "qualitat"])
    previas = pd.read_csv(ruta / "informes/alertes.csv", parse_dates=["inici", "fi"])
    k, kc = decision.k, decision.kc
    nuevas = detectar_alertes(datos, sigma, k, 3, kc, 6)
    original = escala(pd.read_parquet(RUTA / "residuos.parquet"), pd.Timestamp("2026-01-01"), "mixta")
    intermedias = detectar_alertes(datos, original, 3., 3, 4., 6)
    for nombre, a in [("v1.2", previas), ("3.5 con regla anterior", intermedias), ("3.6", nuevas)]:
        print(nombre, len(a), a.gravetat.eq("critica").sum(), a.hores.sum())
    antes = revisar(previas, nuevas, edificios, calidad)
    if k == 3 and kc == 4:
        revisar_perdidas(antes, datos, ruta, sigma).to_csv(RUTA / "perdidas.csv", index=False)
    despues = revisar(nuevas, previas, edificios, calidad)
    revision = enriquecer(despues, afegir_z(datos, sigma), k)
    np.testing.assert_allclose(revision.real - revision.esperado, revision.exces_kwh, atol=1e-7)
    antes.to_csv(RUTA / "anteriores.csv", index=False)
    revision.to_csv(RUTA / "episodios.csv", index=False, float_format="%.8f")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datos", type=Path, default=Path("data"))
    ejecutar(parser.parse_args().datos / "helsinki")
