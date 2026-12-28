"""
EnerSight · M6 — Capa de dades del tauler
=========================================
Responsable: Ainoa Piudo Cabello (tasca 3.4.1)

Funcions sense dependència de Streamlit (així es poden provar amb pytest) que
llegeixen les sortides del pipeline i preparen les dades que mostra el tauler.
El tauler NOMÉS llegeix el volum de dades compartit: no entrena ni modifica res
(contenidor 'enersight-dashboard', Taula 13 de la memòria).
"""

# Permet escriure anotacions de tipus modernes (p. ex. "pd.DataFrame") sense problemes.
from __future__ import annotations

import pandas as pd

# Manté els imports històrics del tauler després de separar la lectura de dades.
from ..comu.consultes import (
    DadesTauler, alertes_en_periode, carregar_dades, dades_disponibles,
    filtrar_prediccions, historic_diari, indicadors,
)


# 3. Preparar les dades per mostrar-les

def etiqueta_edifici(fila: pd.Series) -> str:
    """Text que es mostra al selector: 'ED-004 · Education · lloc Rat'."""
    return f"{fila['building_id']} · {fila['us_principal']} · lloc {fila['site_id']}"


def taula_alertes_presentacio(alertes: pd.DataFrame, buildings: pd.DataFrame) -> pd.DataFrame:
    """Format llegible per a un usuari no tècnic (RNF04)."""
    # Sense alertes: taula buida però amb les columnes, perquè el tauler es vegi bé.
    if alertes.empty:
        return pd.DataFrame(columns=["Edifici", "Ús", "Inici", "Fi", "Hores", "Gravetat", "Tipus", "Desviació màx. (σ)", "Energia (kWh)"])
    # Afegim l'ús principal de cada edifici (unint amb la taula d'edificis).
    t = alertes.merge(buildings[["building_id", "us_principal"]], on="building_id", how="left")
    return pd.DataFrame({
        "Edifici": t["building_id"],
        "Ús": t["us_principal"],
        "Inici": t["inici"].dt.strftime("%d/%m/%Y %H:%M"),   # data en format dia/mes/any
        "Fi": t["fi"].dt.strftime("%d/%m/%Y %H:%M"),
        "Hores": t["hores"],
        # Paraules i icones en lloc dels codis interns:
        "Gravetat": t["gravetat"].map({"atencio": "🟠 Atenció", "critica": "🔴 Crítica"}),
        "Tipus": t["signe"].map({"exces": "Excés de consum", "defecte": "Consum inferior"}),
        "Desviació màx. (σ)": t["desviacio_max_sigma"].round(1),   # 1 decimal
        "Energia (kWh)": t["exces_kwh"].round(1),
    })
