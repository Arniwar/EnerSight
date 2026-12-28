"""
EnerSight · Consultes compartides pel tauler i les API
=========================================
Responsable: Ainoa Piudo Cabello (tasca 3.4.1)

Funcions sense dependència de Streamlit (així es poden provar amb pytest) que
llegeixen les sortides del pipeline i preparen les dades que mostra el tauler.
El tauler NOMÉS llegeix el volum de dades compartit: no entrena ni modifica res
(contenidor 'enersight-dashboard', Taula 13 de la memòria).
"""

# Permet escriure anotacions de tipus modernes (p. ex. "pd.DataFrame") sense problemes.
from __future__ import annotations

import json
from dataclasses import dataclass

import pandas as pd

# Config: classe que llegeix config.yaml. Les altres tres funcions ens les dona
# el mòdul comú d'emmagatzematge (llegir/escriure taules i consultar SQLite).
from ..alertes.deteccio import estimar_sigma
from ..comu.config import Config
from ..comu.emmagatzematge import existeix_taula, llegir_sql, llegir_taula
from ..models.metriques import wape


# 1. Paquet amb totes les dades que necessita el tauler

@dataclass
class DadesTauler:
    """Una 'caixa' que agrupa tot el que llegim del pipeline, perquè el tauler
    pugui rebre-ho tot junt amb una sola crida."""
    buildings: pd.DataFrame        # llista d'edificis (id, ús principal, lloc...)
    prediccions: pd.DataFrame      # consum real i predit, hora a hora
    sigma: pd.DataFrame            # taula de sigma (desviació), base de les alertes
    resum_prova: pd.DataFrame      # resum dels resultats sobre el conjunt de prova
    metriques: pd.DataFrame        # mètriques d'error de cada model per edifici
    informe_neteja: pd.DataFrame   # què s'ha netejat de les dades (pestanya Qualitat)
    validacio_md: str              # text de validació de variables (Markdown)
    model_seleccionat: str         # nom del model que el pipeline ha triat



# 2. Comprovar i carregar les dades

def historic_diari(cfg: Config) -> pd.DataFrame:
    """Total diari net per edifici. Els dies incomplets queden sense valor."""
    fitxer = cfg.ruta("dades_processades") / "readings.parquet"
    if not existeix_taula(fitxer):
        return pd.DataFrame()
    df = llegir_taula(fitxer)
    dies = df["timestamp"].dt.normalize()
    return df.groupby([dies, "building_id"])["consum_kwh"].sum(min_count=24).unstack()


def dades_disponibles(cfg: Config) -> bool:
    """Diu si el pipeline ja ha generat els fitxers mínims. Si no, el tauler
    pot mostrar un avís en lloc de petar."""
    proc, inf = cfg.ruta("dades_processades"), cfg.ruta("informes")
    informes = ("seleccio_model.json", "resum_prova.csv", "metriques_per_edifici.csv", "informe_neteja.csv")
    return (
        cfg.ruta("sqlite").is_file()
        and all(existeix_taula(proc / nom) for nom in ("predictions.parquet", "sigma.parquet"))
        and all((inf / nom).is_file() for nom in informes)
    )


def carregar_dades(cfg: Config) -> DadesTauler:
    """Llegeix tots els fitxers del pipeline i els retorna dins un DadesTauler."""
    proc, inf = cfg.ruta("dades_processades"), cfg.ruta("informes")
    # Fitxer JSON que indica quin model ha guanyat.
    seleccio = json.loads((inf / "seleccio_model.json").read_text(encoding="utf-8"))
    validacio = inf / "validacio_variables.md"
    pred = llegir_taula(proc / "predictions.parquet")
    sigma = llegir_taula(proc / "sigma.parquet", columnes_data=())
    if "model" not in sigma:  # Resultats v1.0 només amb la σ del guanyador.
        sigma = estimar_sigma(pred[pred["conjunt"] == "validacio"])
    metriques = pd.read_csv(inf / "metriques_per_edifici.csv")
    resum = pd.read_csv(inf / "resum_prova.csv")
    if "wape" not in metriques:  # Compatibilitat amb informes v1.0, sense reentrenar.
        claus = ["building_id", "model", "conjunt"]
        valors = pd.DataFrame(
            [(*clau, wape(g["real"], g["prediccio"])) for clau, g in pred.groupby(claus)],
            columns=[*claus, "wape"],
        )
        metriques = metriques.merge(valors, on=claus, how="left")
        mediana = valors[valors["conjunt"] == "prova"].groupby("model")["wape"].median()
        resum["wape_mediana"] = resum["model"].map(mediana).round(2)
    return DadesTauler(
        # Edificis: consulta SQL a la base de dades SQLite.
        buildings=llegir_sql("SELECT * FROM buildings ORDER BY building_id", cfg.ruta("sqlite")),
        # Prediccions: taula en format parquet (té columna de data 'timestamp').
        prediccions=pred,
        # Sigma no té columna de data, per això columnes_data=() (cap columna a convertir).
        sigma=sigma,
        # Aquests tres són CSV normals.
        resum_prova=resum,
        metriques=metriques,
        informe_neteja=pd.read_csv(inf / "informe_neteja.csv"),
        # El text de validació és opcional: si no existeix, text buit.
        validacio_md=validacio.read_text(encoding="utf-8") if validacio.exists() else "",
        model_seleccionat=seleccio["model_seleccionat"],
    )


def filtrar_prediccions(pred: pd.DataFrame, edifici: str, model: str, inici, fi, conjunt: str = "prova") -> pd.DataFrame:
    """Es queda només amb les files d'un edifici, un model, un conjunt
    ('prova' per defecte) i un interval de dates."""
    mascara = (
        (pred["building_id"] == edifici) & (pred["model"] == model) & (pred["conjunt"] == conjunt)
        & (pred["timestamp"] >= pd.Timestamp(inici))
        # + 1 dia perquè l'últim dia triat s'inclogui sencer (fins a les 23:00).
        & (pred["timestamp"] < pd.Timestamp(fi) + pd.Timedelta(days=1))
    )
    return pred.loc[mascara].sort_values("timestamp")   # ordenat per hora


def indicadors(serie: pd.DataFrame, alertes: pd.DataFrame) -> dict:
    """Indicadors clau (KPI) de la capçalera del tauler."""
    real, predit = float(serie["real"].sum()), float(serie["prediccio"].sum())
    return {
        "consum_real_kwh": real,
        "consum_predit_kwh": predit,
        # Desviació en %: positiva si s'ha consumit més del previst.
        # Si predit és 0 es retorna 0 per no dividir per zero.
        "desviacio_pct": 100 * (real - predit) / predit if predit else 0.0,
        # Comptem alertes de cada gravetat (0 si no n'hi ha cap).
        "alertes_atencio": int((alertes["gravetat"] == "atencio").sum()) if len(alertes) else 0,
        "alertes_critiques": int((alertes["gravetat"] == "critica").sum()) if len(alertes) else 0,
    }


def alertes_en_periode(alertes: pd.DataFrame, inici, fi) -> pd.DataFrame:
    """Alertes que cauen (encara que sigui en part) dins de l'interval triat."""
    if alertes.empty:
        return alertes
    fi_dia = pd.Timestamp(fi) + pd.Timedelta(days=1)
    # Una alerta compta si acaba després de l'inici i comença abans del final.
    return alertes[(alertes["fi"] >= pd.Timestamp(inici)) & (alertes["inici"] < fi_dia)]
