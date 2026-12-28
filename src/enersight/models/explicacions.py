"""TreeSHAP de Helsinki para pipeline, API y panel."""
import numpy as np
import pandas as pd


def desar_explicacions(directori, edifici, model, prova, prediccio):
    x = model.entrada(prova)
    valors = descomponer(model.estimador, x)
    np.testing.assert_array_equal(valors.prediccion, prediccio)
    dades = pd.concat([prova[["timestamp", "consum_kwh", "qualitat"]], x, valors], axis=1)
    dades["respaldo"] = prova.lag7.isna()
    dades["sin_respaldo"] = model.estimador.predict(prova[model.columnes]).clip(min=0)
    directori.mkdir(parents=True, exist_ok=True)
    dades.to_parquet(directori / f"{edifici}.parquet", index=False)


def descomponer(modelo, x):
    import xgboost as xgb
    bruto = modelo.predict(x).astype(float)
    valores = modelo.get_booster().predict(xgb.DMatrix(x, nthread=1), pred_contribs=True)
    if valores.shape != (len(x), x.shape[1]+1) or not np.isfinite(valores).all():
        raise ValueError("Contribuciones SHAP incompletas")
    suma = valores.sum(axis=1, dtype=float)
    np.testing.assert_allclose(suma, bruto, atol=0.002, rtol=0)
    resultado = pd.DataFrame(valores[:, :-1], columns=["shap_" + c for c in x], index=x.index)
    resultado["base"] = valores[:, -1]
    resultado["bruto"] = bruto
    resultado["prediccion"] = bruto.clip(min=0)
    resultado["ajuste_cero"] = resultado.prediccion - bruto
    resultado["error_suma"] = np.abs(suma - bruto)
    return resultado


ETIQUETAS = {
    "hora": "Hora", "dia_setmana": "Día semanal (lunes = 0)", "cap_setmana": "Fin de semana",
    "festiu": "Festivo", "laborable": "Laborable", "mes": "Mes", "hora_sin": "Hora · seno",
    "hora_cos": "Hora · coseno", "dow_sin": "Día semanal · seno", "dow_cos": "Día semanal · coseno",
    "doy_sin": "Día anual · seno", "doy_cos": "Día anual · coseno", "temperatura": "Temperatura (°C)",
    "humitat": "Humedad", "radiacio": "Radiación", "precipitacio": "Precipitación",
    "cdh": "Grados de refrigeración", "hdh": "Grados de calefacción",
    "temp_mitjana_24h": "Temperatura media de 24 h", "consum_hora_setmana_4s": "Mediana de 4 semanas",
    "vacaciones": "Vacaciones escolares", "actividad": "Horario de actividad",
    "preapertura": "Preparación", "lag7": "Consumo hace 7 días", "lag14": "Consumo hace 14 días",
    "tendencia": "Tendencia del consumo",
}
GRUPOS = {
    "Historial": ["consum_hora_setmana_4s", "lag7", "lag14", "tendencia"],
    "Meteorología": ["temperatura", "humitat", "radiacio", "precipitacio", "cdh", "hdh", "temp_mitjana_24h"],
    "Calendario y horarios": ["hora", "dia_setmana", "cap_setmana", "festiu", "laborable", "mes",
                              "hora_sin", "hora_cos", "dow_sin", "dow_cos", "doy_sin", "doy_cos",
                              "vacaciones", "actividad", "preapertura"],
}


def importancia(df):
    aportes = df.filter(regex="^shap_").astype(float)
    aportes.columns = aportes.columns.str.removeprefix("shap_")
    if not aportes.columns.is_unique or not np.isfinite(aportes).all().all():
        raise ValueError("Aportes duplicados o no finitos")
    medias = aportes.abs().mean()
    if medias.sum() <= 0 or not set(medias.index).issubset(ETIQUETAS):
        raise ValueError("No se pueden normalizar los aportes")
    return 100 * medias / medias.sum()


def explicar(horas):
    aportes = horas.filter(regex="^shap_").astype(float).sum()
    aportes.index = aportes.index.str.removeprefix("shap_")
    grupos = {g: aportes.reindex(cols, fill_value=0.).sum() for g, cols in GRUPOS.items()}
    base = horas.base.astype(float).sum()
    ajuste = horas.ajuste_cero.sum()
    esperado = horas.prediccio.sum()
    np.testing.assert_allclose(base + ajuste + sum(grupos.values()), esperado,
                               atol=.002 * len(horas), rtol=0)
    pico = horas.z.abs().idxmax()
    principal = aportes.abs().idxmax()
    return dict(real=horas.consum_kwh.sum(), esperado=esperado, base=base, ajuste=ajuste,
                **grupos, principal=principal, aporte=aportes[principal], pico=pico,
                respaldo=int(horas.respaldo.sum()), vacaciones=int(horas.vacaciones.sum()))


def enriquecer(alertas, datos, k, durada=3):
    series = {e: g.set_index("timestamp").sort_index() for e, g in datos.groupby("building_id")}
    detalles = []
    for r in alertas.itertuples():
        horas = series[r.building_id].loc[r.inici:r.fi]
        if len(horas) != r.hores or not horas.index.equals(pd.date_range(r.inici, r.fi, freq="h")):
            raise ValueError("Horas del episodio incompletas")
        signo = 1 if r.signe == "exces" else -1
        if not (signo * horas.z > k).all():
            raise ValueError("Signo o umbral incorrecto")
        robusta = (signo * horas.z > k + .25).rolling(durada).sum().eq(durada).any()
        detalles.append(dict(**explicar(horas), sensible=not robusta))
    return pd.concat([alertas.reset_index(drop=True), pd.DataFrame(detalles)], axis=1)


def carregar_shap(cfg, edifici, prediccions, sigma):
    """Només es mostren contribucions del mateix edifici, model, hores i prediccions."""
    from ..alertes.deteccio import afegir_z
    ruta = cfg.ruta("dades_processades") / "shap" / f"{edifici}.parquet"
    if cfg.mode != "helsinki" or not ruta.is_file():
        return pd.DataFrame()
    pred = prediccions[(prediccions.building_id == edifici) & (prediccions.model == "xgboost")
                       & (prediccions.conjunt == "prova")].sort_values("timestamp")
    x = pd.read_parquet(ruta).sort_values("timestamp").reset_index(drop=True)
    if (not x.timestamp.is_unique or not np.array_equal(pred.timestamp, x.timestamp)
            or not np.array_equal(pred.prediccio, x.prediccion)
            or not np.array_equal(pred.real, x.consum_kwh)):
        raise ValueError("Les explicacions no corresponen a les prediccions actuals")
    x["building_id"] = edifici
    x["prediccio"] = x.prediccion
    x["z"] = afegir_z(pred, sigma).z.to_numpy()
    if "vacaciones" not in x:
        x["vacaciones"] = 0
    return x


def explicar_hora(fila):
    variables = [c[5:] for c in fila.index if c.startswith("shap_")]
    variables.sort(key=lambda c: abs(fila["shap_" + c]), reverse=True)
    return {
        "building_id": fila.building_id, "model": "xgboost", "hora": fila.timestamp.isoformat(),
        "real": float(fila.consum_kwh), "prediccio": float(fila.prediccion),
        "base": float(fila.base), "ajust_zero": float(fila.ajuste_cero),
        "suport_setmanal": bool(fila.respaldo), "sense_suport": float(fila.sin_respaldo),
        "contribucions": [{"variable": c, "valor": None if pd.isna(fila[c]) else float(fila[c]),
                           "kwh": float(fila["shap_" + c])} for c in variables],
    }


def explicar_alertes(alertes, totes, dades, k, durada):
    if alertes.empty:
        return alertes
    resultat = enriquecer(alertes, dades, k, durada)
    dies = totes.groupby([totes.inici.dt.normalize(), "signe"]).building_id.nunique()
    resultat["colectiva"] = [dies.loc[r.inici.normalize(), r.signe] >= 5 for r in resultat.itertuples()]
    interpolades = dades.set_index("timestamp").qualitat.eq("interpolat")
    resultat["hores_interpolades"] = [int(interpolades.loc[r.inici:r.fi].sum()) for r in resultat.itertuples()]
    return resultat.rename(columns={"Historial": "historial", "Meteorología": "meteo",
                                    "Calendario y horarios": "calendari", "esperado": "previst",
                                    "aporte": "aportacio", "pico": "pic", "ajuste": "ajust_zero",
                                    "respaldo": "hores_suport", "vacaciones": "hores_vacances",
                                    "colectiva": "collectiva"})
