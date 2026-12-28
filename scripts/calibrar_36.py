"""Calibración de XGBoost de Helsinki exclusivamente con datos anteriores a 2026."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from ajuste_34 import CORTES, particion, predecir
from calibrar_alertas_helsinki import ensayar
from enersight.alertes.calibracio import combinar_sigma
from enersight.alertes.deteccio import detectar_alertes, estimar_sigma
from enersight.comu.config import carregar_config
from enersight.models.metriques import cv_rmse, wape
from enersight.models.preparacio import files_valides
from enersight.variables.experimentals import candidatas
from enersight.variables.features import VARIABLES_MODEL
from experimentos_32 import variantes

RUTA = Path("reports/fase3/bloque36")
LIMITES = [(3., 4.), (3.25, 4.), (3.5, 4.5), (4., 5.)]
PRUEBAS = ["aviso_50", "aviso_75", "critica_50", "critica_75"]


def residuos(df, cfg, ref):
    cols = variantes(df.us_principal.iloc[0] == "Education")["conjunto"]
    df = files_valides(candidatas(df), VARIABLES_MODEL)
    partes = []
    for corte in CORTES[:-1]:
        tr, ev = particion(df, corte)
        _, pred = next(predecir(tr, ev, cols, cfg, 42, ["xgb_lento"]))
        y = ev.consum_kwh.to_numpy()
        np.testing.assert_allclose([len(y), cv_rmse(y, pred), wape(y, pred)],
                                   ref.loc[corte, ["n", "cv", "wape"]].to_numpy(float), rtol=0, atol=1e-8)
        partes.append(ev[["building_id", "timestamp", "laborable"]].assign(
            model="xgb_lento", prediccio=pred, residu=y-pred))
    return pd.concat(partes, ignore_index=True)


def escala(pasado, inicio, ventana):
    if pasado.empty or pasado.timestamp.ge(inicio).any():
        raise ValueError("Se requieren residuos estrictamente anteriores al corte")
    if ventana == "acumulada":
        return estimar_sigma(pasado)
    reciente = estimar_sigma(pasado[pasado.timestamp >= inicio - pd.Timedelta(weeks=8)])
    if ventana == "mixta":
        return combinar_sigma(reciente, pasado)
    if ventana != "reciente":
        raise ValueError("Ventana desconocida")
    return reciente


def comparar(df):
    filas = []
    for inicio in pd.to_datetime(CORTES[2:4]):
        pasado, ev = particion(df, inicio)
        for ventana in ("reciente", "acumulada", "mixta"):
            sigma = escala(pasado, inicio, ventana)
            for k, kc in LIMITES:
                a = detectar_alertes(ev, sigma, k, 3, kc, 6)
                filas.append(dict(inicio=inicio, ventana=ventana, k=k, kc=kc, alertas=len(a),
                                  criticas=a.gravetat.eq("critica").sum(), **ensayar(ev, sigma, k, kc)))
    return pd.DataFrame(filas)


def elegir(tabla):
    base = tabla.query("ventana=='mixta' and k==3 and kc==4").set_index("inicio")
    if len(base) != 2 or not base.index.is_unique:
        raise ValueError("Falta la referencia de validación")
    t = tabla.copy()
    t["retencion"] = (t.set_index("inicio")[PRUEBAS] /
                      base[PRUEBAS].reindex(t.inicio)).min(axis=1, skipna=False).to_numpy()
    if not np.isfinite(t.retencion).all() or t.duplicated(["ventana", "k", "kc", "inicio"]).any():
        raise ValueError("Ensayo incompleto")
    ranking = t.groupby(["ventana", "k", "kc"], as_index=False).agg(
        alertas=("alertas", "sum"), retencion=("retencion", "min"), cortes=("inicio", "size"))
    return ranking.query("cortes==2 and retencion>=0.95").sort_values(
        ["alertas", "retencion"], ascending=[True, False]).iloc[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datos", type=Path, default=Path("data"))
    args = parser.parse_args()
    RUTA.mkdir(parents=True, exist_ok=True)
    cfg = carregar_config(mode="helsinki", crear_directoris=False)["models"]
    df = pd.read_parquet(args.datos / "helsinki/processed/features.parquet",
                         filters=[("timestamp", "<", pd.Timestamp(CORTES[-1]))])
    ref = pd.read_csv(RUTA.parent / "bloque34/validacion.csv").query("modelo=='xgb_lento' and semilla==42")
    partes = Parallel(n_jobs=8, verbose=10)(
        delayed(residuos)(g, cfg, ref[ref.edificio == e].set_index("inicio"))
        for e, g in df.groupby("building_id"))
    r = pd.concat(partes, ignore_index=True)
    if len(r) != 328128 or r.building_id.nunique() != 40 or r.duplicated(["building_id", "timestamp"]).any():
        raise ValueError("Cobertura de calibración incorrecta")
    r.to_parquet(RUTA / "residuos.parquet", index=False)
    tabla = comparar(r)
    tabla.to_csv(RUTA / "validacion.csv", index=False)
    ganadora = elegir(tabla)
    print(ganadora)
    escala(r, pd.Timestamp(CORTES[-1]), ganadora.ventana).to_csv(RUTA / "sigma.csv", index=False)
