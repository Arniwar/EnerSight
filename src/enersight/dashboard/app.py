"""
EnerSight · M6 — Tauler de control (aplicació Streamlit)
========================================================
Responsable: Ainoa Piudo Cabello (tasca 3.4.1 · requisits RF10, RF11 i RF12)

Execució:
    streamlit run src/enersight/dashboard/app.py            (local)
    docker compose up -d dashboard                          (VM, port 8501)

Estructura (disseny de la tasca 2.3):
    Barra lateral : edifici, període, model i sensibilitat de les alertes (RF11)
    Pestanya 1    : indicadors + gràfic real vs. predicció + residu (RF10)
    Pestanya 2    : taula d'alertes filtrable per gravetat i edifici + exportació CSV (RF12)
    Pestanya 3    : comparació de models i compliment ASHRAE G14 (RF06)
    Pestanya 4    : qualitat de dades (informe de neteja i validació)

Les alertes es recalculen en viu amb els llindars triats a la barra lateral,
fent servir la mateixa funció que el pipeline (alertes/deteccio.py).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# Permet executar `streamlit run` sense instal·lar el paquet.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from enersight.alertes.deteccio import afegir_z, detectar_alertes  # noqa: E402
from enersight.comu.config import config_lectura  # noqa: E402
from enersight.dashboard import dades as D  # noqa: E402
from enersight.dashboard import grafics as G  # noqa: E402
from enersight.models.deriva import estat_deriva, wape_mobil  # noqa: E402

cfg = config_lectura()
st.set_page_config(page_title="EnerSight", page_icon="⚡", layout="wide")
st.title(cfg["tauler"]["titol"])


@st.cache_data(show_spinner="Carregant dades del pipeline…")
def _carregar(cfg, actualitzacio):
    return D.carregar_dades(cfg)


@st.cache_data(show_spinner=False)
def _historic(cfg, actualitzacio):
    return D.historic_diari(cfg)


fonts = {"Helsinki · 2024–2026": "helsinki", "BDG2 · 2016–2017": "bdg2", "Demo · sintètica": "demo"}
if config_lectura("demo").get("separar_fonts"):
    opcions = {nom: config_lectura(mode) for nom, mode in fonts.items()}
    disponibles = {nom: c for nom, c in opcions.items() if D.dades_disponibles(c)}
    if disponibles:
        nom = st.sidebar.selectbox("Font de dades", list(disponibles))
        cfg = disponibles[nom]
        if cfg.mode == "helsinki":
            st.sidebar.caption("Helsingin kaupunkiympäristön toimiala · Nuuka · Open-Meteo · CC BY 4.0")

if not D.dades_disponibles(cfg):
    st.warning("Encara no hi ha resultats. Executeu primer el pipeline: `python -m enersight.pipeline`")
    st.stop()

actualitzacio = ((cfg.ruta("informes") / "seleccio_model.json").stat().st_mtime_ns,
                 tuple(p.stat().st_mtime_ns for p in cfg.ruta("dades_processades").glob("sigma.*")))
dades = _carregar(cfg, actualitzacio)
defecte = cfg["alertes"]

# ---------------------------------------------------------------- barra lateral
with st.sidebar:
    st.header("Filtres")
    etiquetes = {D.etiqueta_edifici(f): f["building_id"] for _, f in dades.buildings.iterrows()}
    edifici = etiquetes[st.selectbox("Edifici", list(etiquetes))]

    prova_edifici = dades.prediccions[(dades.prediccions["building_id"] == edifici)
                                      & (dades.prediccions["conjunt"] == "prova")]
    models = sorted(prova_edifici["model"].unique())
    if not models:
        st.warning("Aquest edifici no té prediccions de prova.")
        st.stop()
    model = st.selectbox("Model", models, index=models.index(dades.model_seleccionat),
                         help=f"Model seleccionat automàticament: {dades.model_seleccionat}")

    prova = dades.prediccions[dades.prediccions["conjunt"] == "prova"]["timestamp"]
    rang = st.date_input("Període", (prova.min().date(), prova.max().date()),
                         min_value=prova.min().date(), max_value=prova.max().date())
    inici, fi = (rang if isinstance(rang, (tuple, list)) and len(rang) == 2 else (prova.min(), prova.max()))

    st.header("Sensibilitat de les alertes")
    if "sigma_anual" in dades.sigma and dades.sigma.loc[dades.sigma.model == model, "sigma_anual"].notna().any():
        st.caption("σ calibrada per edifici i tipus de dia amb validació recent i quatre trimestres previs. "
                   "Les alertes són desviacions que cal revisar.")
    k_at = st.slider("Llindar d'atenció (σ)", 1.5, 6.0, float(defecte["k_atencio"]), 0.5)
    d_at = st.slider("Durada mínima d'atenció (h)", 1, 12, int(defecte["durada_atencio"]))
    k_cr = st.slider("Llindar crític (σ)", 2.0, 8.0, float(defecte["k_critica"]), 0.5)
    d_cr = st.slider("Durada mínima crítica (h)", 1, 24, int(defecte["durada_critica"]))
    if k_cr <= k_at or d_cr < d_at:
        st.error("El llindar crític ha de superar el d'atenció i la durada crítica ha de ser igual o superior.")
        st.stop()

# Alertes recalculades amb els llindars actuals (tots els edificis, model triat).
pred_model = dades.prediccions[(dades.prediccions["model"] == model) & (dades.prediccions["conjunt"] == "prova")]
sigma = dades.sigma
alertes_totes = detectar_alertes(pred_model, sigma, k_at, d_at, k_cr, d_cr)
alertes_periode = D.alertes_en_periode(alertes_totes, inici, fi)
alertes_edifici = alertes_periode[alertes_periode["building_id"] == edifici]

serie = afegir_z(D.filtrar_prediccions(dades.prediccions, edifici, model, inici, fi), sigma)
kpi = D.indicadors(serie, alertes_edifici)


def _num(x: float, dec: int = 0) -> str:
    """Format numèric català: punt per als milers i coma per als decimals."""
    return f"{x:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")


amb_shap = cfg.mode == "helsinki" and model == "xgboost"
pestanyes = st.tabs(["Consum i predicció", "Alertes", "Models", "Qualitat de dades"]
                    + (["Explicacions SHAP"] if amb_shap else []))
tab1, tab2, tab3, tab4 = pestanyes[:4]

with tab1:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Consum real", f"{_num(kpi['consum_real_kwh'])} kWh")
    c2.metric("Consum previst", f"{_num(kpi['consum_predit_kwh'])} kWh")
    c3.metric("Desviació", f"{'+' if kpi['desviacio_pct'] >= 0 else '−'}{_num(abs(kpi['desviacio_pct']), 1)} %")
    c4.metric("Alertes (crítiques)", f"{kpi['alertes_atencio'] + kpi['alertes_critiques']} ({kpi['alertes_critiques']})")
    st.plotly_chart(G.grafic_real_vs_prediccio(serie, alertes_edifici, f"{edifici} · model {model}"), width="stretch")
    st.caption("Franges taronja = alerta d'atenció · franges vermelles = alerta crítica")
    st.plotly_chart(G.grafic_residu(serie, k_at, k_cr), width="stretch")
    if not alertes_edifici.empty:
        st.subheader("Alertes d'aquest edifici en el període")
        st.dataframe(D.taula_alertes_presentacio(alertes_edifici, dades.buildings), hide_index=True, width="stretch")

    historic = _historic(cfg, actualitzacio)
    if edifici in historic:
        with st.expander(f"Històric de consum · {historic.index.min():%Y}–{historic.index.max():%Y}"):
            st.caption("Consum diari net en kWh, incloses les interpolacions. S'ometen dies incomplets. "
                       "Inclou entrenament i prova. Els filtres de predicció no afecten aquest gràfic.")
            st.line_chart(historic[[edifici]], y_label="kWh", x_label="Data")

with tab2:
    f1, f2 = st.columns(2)
    gravetats = f1.multiselect("Gravetat", ["atencio", "critica"], default=["atencio", "critica"])
    edificis_triats = f2.multiselect("Edifici", list(etiquetes), default=list(etiquetes),
                                     key="alertes_edificis", help="Per defecte es mostren tots els edificis.")
    ids_triats = [etiquetes[e] for e in edificis_triats]
    filtrades = alertes_periode[alertes_periode["gravetat"].isin(gravetats)
                                & alertes_periode["building_id"].isin(ids_triats)]
    st.write(f"**{len(filtrades)}** alertes que coincideixen amb el període seleccionat. Es mostren episodis sencers.")
    st.dataframe(D.taula_alertes_presentacio(filtrades, dades.buildings), hide_index=True, width="stretch")
    st.download_button("⬇️ Exportar alertes (CSV)", filtrades.to_csv(index=False).encode("utf-8"),
                       f"enersight_{cfg.mode}_alertes.csv", "text/csv")

with tab3:
    st.subheader(f"Resum del conjunt de prova ({prova.min():%d/%m/%Y} – {prova.max():%d/%m/%Y})")
    st.dataframe(dades.resum_prova, hide_index=True, width="stretch")
    st.caption("Criteri ASHRAE Guideline 14 (dades horàries): CV(RMSE) ≤ 30 % i |NMBE| ≤ 10 %. Objectiu RNF01: ≥ 70 % d'edificis.")
    st.subheader(f"Comparació de models · {edifici}")
    errors = dades.metriques[(dades.metriques["building_id"] == edifici)
                              & (dades.metriques["conjunt"] == "prova")]
    st.dataframe(errors[["model", "mae", "wape", "mape"]].rename(columns={
        "model": "Model", "mae": "MAE (kWh)", "wape": "WAPE (%)", "mape": "MAPE (%)"
    }).round(2), hide_index=True, width="stretch")
    st.caption("Prova completa. El MAPE dona el mateix pes a cada hora amb consum no nul. "
               "Amb consums gairebé nuls, consulteu també el MAE i el WAPE, que divideix "
               "la suma dels errors absoluts pel consum total.")
    st.plotly_chart(G.grafic_metriques_models(dades.metriques[dades.metriques["building_id"] == edifici]), width="stretch")
    st.download_button("⬇️ Exportar mètriques (CSV)", dades.metriques.to_csv(index=False).encode("utf-8"),
                       f"enersight_{cfg.mode}_metriques.csv", "text/csv")

    # Seguiment de la deriva del model (TEA4 · Ainoa + Ian · apartat 3.8 de la memòria)
    cfg_deriva = cfg.get("deriva", {})
    st.subheader(f"Seguiment de la deriva · model {model}")
    estat = estat_deriva(dades.prediccions, dades.metriques, model, cfg_deriva)
    n_reentrenar = int(estat["cal_reentrenar"].sum()) if len(estat) else 0
    pendents = estat["wape_mobil_actual"].isna().sum()
    if pendents:
        st.info(f"{pendents} edifici(s) sense WAPE actual per manca de dades al tancament, pocs dies o consum total nul.")
    if n_reentrenar:
        st.warning(f"⚠️ {n_reentrenar} edifici(s) superen el llindar de WAPE mòbil. Reviseu el consum i els errors abans de reentrenar.")
    elif not pendents and not estat.empty:
        st.success("✅ Cap edifici no supera el llindar de WAPE mòbil.")
    fila = estat[estat["building_id"] == edifici]
    if not fila.empty:
        mobil = wape_mobil(pred_model[pred_model["building_id"] == edifici],
                           int(cfg_deriva.get("finestra_dies", 30)), int(cfg_deriva.get("min_dies", 7)))
        st.plotly_chart(G.grafic_deriva(mobil, float(fila["llindar"].iloc[0]), edifici), width="stretch")
    estat["cal_reentrenar"] = estat["cal_reentrenar"].astype("boolean").mask(estat["wape_mobil_actual"].isna())
    st.dataframe(estat.round({c: 2 for c in estat.select_dtypes("number")}).rename(columns={
        "mae_mobil": "MAE mòbil (kWh)",
        "building_id": "Edifici", "dia": "Últim dia", "wape_referencia": "WAPE validació (%)",
        "wape_mobil_actual": f"WAPE mòbil {cfg_deriva.get('finestra_dies', 30)} d (%)",
        "llindar": "Llindar (%)", "cal_reentrenar": "Revisar model"}), hide_index=True, width="stretch")

with tab4:
    if cfg.mode == "helsinki" and "dies_conforme" in dades.informe_neteja:
        st.subheader("Control diari de Helsinki")
        totals = dades.informe_neteja.filter(regex="^dies_").sum()
        st.write(f"{int(totals['dies_conforme'])} de {int(totals.sum())} dies d'edifici verificats.")
        st.caption("Es comparen les lectures amb el total diari de Nuuka abans de netejar-les. "
                   "S'exclouen els dies amb diferències de més de 0,01 kWh, sense referència, "
                   "incomplets o amb canvi d'hora. Els models també necessiten historial suficient.")
        st.dataframe(totals.rename(index={"dies_conforme": "Conformes", "dies_discrepant": "Discrepants",
                     "dies_incomplet": "Incomplets", "dies_canvi_hora": "Canvis d'hora",
                     "dies_sense_referencia": "Sense referència"}).rename("Dies d'edifici"))
    st.subheader("Informe de neteja (M1)")
    st.dataframe(dades.informe_neteja, hide_index=True, width="stretch")
    st.subheader("Validació de variables (M3)")
    st.markdown(dades.validacio_md)

if amb_shap:
    from enersight.dashboard.explicacions import mostrar
    with pestanyes[4]:
        mostrar(cfg, dades, edifici, serie, alertes_edifici, alertes_totes, k_at, d_at)

st.sidebar.caption(f"EnerSight v{cfg.get('versio')} · DataMakers · IOC")
