"""Revisión de episodios originales y calibrados de Helsinki, sin etiquetas de avería."""
from pathlib import Path
import sqlite3

import pandas as pd
from enersight.alertes.deteccio import detectar_alertes, estimar_sigma

ROOT = Path("data/helsinki")
OUT = Path("reports/fase2/alertas")


def revisar(antes, despues, edificios, features):
    a = antes.merge(edificios, on="building_id", validate="many_to_one")
    dias = a.inici.dt.normalize()
    a["coincidencias"] = a.groupby([dias, "signe"]).building_id.transform("nunique")
    a["colectiva"] = a.coincidencias.ge(5)
    a["breve"] = a.hores.eq(3)
    a["receso_octubre"] = a.us_principal.eq("Education") & dias.between("2026-10-12", "2026-10-16")
    a["solapes"] = 0
    a["sigue_critica"] = False
    a["horas_interpoladas"] = 0
    horas = features.set_index(["building_id", "timestamp"]).qualitat.eq("interpolat").sort_index()
    grupos = despues.groupby(["building_id", "signe"])
    for i, fila in a.iterrows():
        clave = (fila.building_id, fila.signe)
        a.at[i, "horas_interpoladas"] = horas.loc[fila.building_id].loc[fila.inici:fila.fi].sum()
        if clave in grupos.groups:
            g = grupos.get_group(clave)
            solape = g[(g.inici <= fila.fi) & (g.fi >= fila.inici)]
            a.at[i, "solapes"] = len(solape)
            a.at[i, "sigue_critica"] = solape.gravetat.eq("critica").any()
    return a


if __name__ == "__main__":
    with sqlite3.connect(ROOT / "enersight.db") as db:
        edificios = pd.read_sql("select building_id,us_principal from buildings", db)
    OUT.mkdir(exist_ok=True, parents=True)
    pred = pd.read_parquet(ROOT / "processed/predictions.parquet").query("model == 'xgboost'")
    antes = detectar_alertes(pred[pred.conjunt == "prova"], estimar_sigma(pred[pred.conjunt == "validacio"]))
    despues = pd.read_csv(ROOT / "informes/alertes.csv", parse_dates=["inici", "fi"])
    features = pd.read_parquet(ROOT / "processed/features.parquet", columns=["building_id", "timestamp", "qualitat"])
    a = revisar(antes, despues, edificios, features)
    a.to_csv(OUT / "revision.csv", index=False)
    print(pd.crosstab(a.gravetat, a.solapes))
    for nombre, sub in [("todos", a), ("criticas", a[a.gravetat.eq("critica")]),
                        ("simultaneos", a[a.colectiva]), ("breves", a[a.breve]),
                        ("receso", a[a.receso_octubre]), ("interpolados", a[a.horas_interpoladas.gt(0)]),
                        ("24h", a[a.hores.ge(24)])]:
        print(nombre, len(sub), "bajadas", sub.signe.eq("defecte").sum(), "sin solape",
              sub.solapes.eq(0).sum(), "crítica tras ajuste", sub.sigue_critica.sum())
    print(a[a.receso_octubre].building_id.nunique(), "centros en receso")
    print("alertas nuevas sin solape", len(despues) - sum(
        ((a.building_id == f.building_id) & (a.signe == f.signe)
         & (a.inici <= f.fi) & (a.fi >= f.inici)).any() for f in despues.itertuples()))
