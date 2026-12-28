"""Explicacions de la sèrie i dels episodis amb els llindars actius del tauler."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ..models.explicacions import carregar_shap, explicar_alertes, explicar_hora, importancia


def mostrar(cfg, dades, edifici, serie, alertes, totes, k, durada):
    st.subheader(f"Per què aquesta predicció? · {edifici}")
    try:
        x = carregar_shap(cfg, edifici, dades.prediccions, dades.sigma)
    except ValueError as exc:
        st.warning(str(exc))
        return
    if x.empty:
        st.info("Executeu el pipeline de Helsinki de la versió 1.3 per generar les explicacions.")
        return
    hores = x[x.timestamp.isin(serie.timestamp)]
    if hores.empty and alertes.empty:
        st.info("No hi ha hores vàlides en el període seleccionat.")
        return
    pic = None
    if not alertes.empty:
        detall = explicar_alertes(alertes, totes, x, k, durada)
        opcions = {"Tot el període": None} if not hores.empty else {}
        for r in detall.itertuples():
            opcions[f"{r.inici:%Y-%m-%d %H:%M} · {r.gravetat} · {r.exces_kwh:+.1f} kWh"] = r
        etiqueta = st.selectbox("Període o alerta de l’edifici", list(opcions))
        r = opcions[etiqueta]
        if r is not None:
            hores = x[x.timestamp.between(r.inici, r.fi)]
            pic = r.pic
            st.caption("Episodi complet · La primera hora mostrada correspon al pic de desviació en σ.")
            a, b, c = st.columns(3)
            a.metric("Real de l’episodi", f"{r.real:.2f} kWh")
            b.metric("Previst", f"{r.previst:.2f} kWh")
            c.metric("Desviació", f"{r.exces_kwh:+.2f} kWh")
            st.write(f"Base {r.base:.2f} · Historial {r.historial:+.2f} · Calendari {r.calendari:+.2f} · "
                     f"Meteorologia {r.meteo:+.2f} · Ajust a zero {r.ajust_zero:+.2f} kWh")
            avisos = [text for actiu, text in [
                (r.collectiva, "inici del mateix signe en almenys cinc edificis el mateix dia"),
                (r.sensible, "sensible a un augment de 0,25 σ"),
                (r.hores_interpolades, f"{r.hores_interpolades} h interpolades"),
                (r.hores_suport, f"{r.hores_suport} h amb suport setmanal"),
                (r.hores_vacances, f"{r.hores_vacances} h de vacances escolars")] if actiu]
            if avisos:
                st.info("Indicis per revisar · " + " · ".join(avisos))
        st.download_button("Descarregar episodis amb SHAP", detall.to_csv(index=False).encode("utf-8"),
                           f"{edifici}_shap.csv", "text/csv")
    dies = hores.timestamp.dt.date.unique().tolist()
    d, h = st.columns(2)
    dia = d.selectbox("Dia amb prediccions", dies, index=dies.index(pic.date()) if pic is not None else 0)
    instants = hores.loc[hores.timestamp.dt.date == dia, "timestamp"].tolist()
    instant = h.selectbox("Hora local de Helsinki", instants, index=instants.index(pic) if pic in instants else 0,
                          format_func=lambda t: t.strftime("%H:%M"))
    fitxa = explicar_hora(hores.loc[hores.timestamp == instant].iloc[0])
    st.write(f"**{instant:%d/%m/%Y %H:%M}** · Base {fitxa['base']:.2f} kWh · "
             f"Predicció **{fitxa['prediccio']:.2f} kWh** · Real **{fitxa['real']:.2f} kWh**")
    if fitxa["suport_setmanal"]:
        st.info(f"Sense lectura de fa 7 dies, es fa servir la mediana de les setmanes disponibles. "
                f"Sense aquest suport la predicció seria de {fitxa['sense_suport']:.2f} kWh.")
    if fitxa["ajust_zero"]:
        st.caption(f"Ajust addicional per evitar consums negatius · +{fitxa['ajust_zero']:.3f} kWh")
    taula = pd.DataFrame(fitxa["contribucions"])
    top = taula.head(10).iloc[::-1]
    fig = go.Figure(go.Bar(y=top.variable, x=top.kwh, orientation="h",
                           marker_color=["#b95020" if v < 0 else "#00796b" for v in top.kwh],
                           hovertemplate="%{y} · %{x:+.3f} kWh<extra></extra>"))
    fig.update_layout(height=360, margin=dict(t=10, b=35), xaxis_title="Aportació a la predicció (kWh)")
    st.plotly_chart(fig, width="stretch")
    st.caption("Les deu aportacions més grans en valor absolut. SHAP explica la predicció del model, "
               "no estableix la causa d’una incidència.")
    with st.expander("Totes les variables i el pes mitjà durant la prova"):
        taula["pes_prova_pct"] = taula.variable.map(importancia(x))
        st.dataframe(taula, hide_index=True, width="stretch")
