"""Reconcilia intervalos de Nuuka con su API diaria. Ejecutar con PYTHONPATH=src."""
from pathlib import Path

import pandas as pd
import numpy as np

from enersight.comu.config import carregar_config
from enersight.ingesta import helsinki as hel
from enersight.models.metriques import cv_rmse

BASE = Path("reports/fase2")
CAMBIO = pd.Timestamp("2026-05-01 03:00")


def auditar(fila, raw):
    codigo = fila.codigo
    nombre = codigo + ".gz"
    datos = hel.consulta("", {}, raw / "nuuka" / nombre, True)
    serie, info = hel.normalizar(fila.nombre, datos)
    if info["motivo"]:
        raise ValueError(f"{codigo}: {info['motivo']}")
    registros = pd.DataFrame(datos)
    registros.index = pd.to_datetime(registros.timestamp)
    registros = registros.loc[registros.index < hel.FIN]
    n = registros.value.resample("h").size().reindex(hel.HORAS, fill_value=0)
    diaria = hel.consulta("EnergyData/Daily/ListByProperty", {
        "Record": "BuildingCode", "SearchString": codigo, "ReportingGroup": "Electricity",
        "StartTime": hel.INICIO, "EndTime": hel.FIN,
    }, BASE / "daily" / nombre, False)
    d = pd.DataFrame(diaria)
    d.index = pd.to_datetime(d.timestamp)
    if not (d.index.is_unique and d.locationName.eq(fila.nombre).all()
            and d.reportingGroup.eq("Electricity").all() and d.unit.eq("kWh").all()):
        raise ValueError(codigo)
    horas = serie.resample("D")
    dias = pd.DataFrame(dict(suma=horas.sum(min_count=1), horas=horas.count(),
                             cuartos=n.eq(4).resample("D").sum()))
    dias["diaria"] = d.value
    dias["error"] = (dias.suma - dias.diaria).abs()
    # Si cada marca fuera el final del intervalo, el día incluiría el
    # primer valor de la fecha siguiente en lugar del primero de la actual.
    primeras = registros.value[registros.index == registros.index.normalize()]
    cierre = dias.suma - primeras + primeras.shift(-1, freq="D")
    dias["error_fin"] = (cierre - dias.diaria).abs()
    dias["codigo"] = codigo
    # La hora 03:00 de otoño puede incluir la energía de las dos horas físicas.
    dias["ratio_03"] = serie.values.reshape(-1, 24)[:, 3] / (
        (serie.values.reshape(-1, 24)[:, 2] + serie.values.reshape(-1, 24)[:, 4]) / 2
    ).clip(min=0.01)
    resumen = dict(codigo=codigo, previas=n.loc[n.index < CAMBIO].eq(4).sum(),
                   posteriores=n.loc[CAMBIO:].eq(4).sum(), parciales=n.isin([2, 3]).sum(),
                   aisladas=n.loc[CAMBIO:].eq(1).sum(), ausentes=n.eq(0).sum(),
                   primer_cuarto=n[n.eq(4)].index.min(), horas_validas=serie.count())
    return dias, resumen


def impacto(dias, proc):
    """Diagnóstico posterior. Nunca se usan los totales diarios como predictores."""
    dias = dias.rename_axis("fecha").reset_index()
    dias["estado"] = np.select(
        [dias.horas.ne(24) | dias.diaria.isna(), dias.error.gt(.01)],
        ["incompleto", "discrepante"], default="conforme")
    dias["building_id"] = dias.codigo.map(hel_id(dias.codigo.unique()))
    pred = pd.read_parquet(proc / "predictions.parquet")
    pred["fecha"] = pred.timestamp.dt.normalize()
    p = pred.merge(dias[["fecha", "building_id", "estado"]], how="left",
                   on=["fecha", "building_id"], validate="many_to_one")
    assert p.estado.notna().all()
    p["cuadrado"] = (p.real - p.prediccio) ** 2
    filas = []
    for (periodo, modelo), g in p.groupby(["conjunt", "model"]):
        for estado, sub in [("todos", g), *g.groupby("estado")]:
            errores = [cv_rmse(b.real, b.prediccio) for _, b in sub.groupby("building_id")]
            filas.append(dict(periodo=periodo, modelo=modelo, estado=estado,
                              horas=len(sub), edificios=len(errores),
                              pct_horas=100 * len(sub) / len(g),
                              pct_sse=100 * sub.cuadrado.sum() / g.cuadrado.sum(),
                              cv_mediana=np.median(errores)))
    return pd.DataFrame(filas)


def hel_id(codigos):
    from enersight.ingesta.metadades import pseudonimitzar
    return pseudonimitzar(list(codigos)).set_index("id_original").building_id


if __name__ == "__main__":
    (BASE / "daily").mkdir(parents=True, exist_ok=True)
    raw = carregar_config(mode="helsinki", crear_directoris=False).ruta("dades_brutes")
    muestra = pd.read_csv(Path(hel.__file__).with_suffix(".csv"), dtype=str)
    datos = [auditar(x, raw) for x in muestra.itertuples()]
    dias = pd.concat([d for d, _ in datos])
    resumen = pd.DataFrame([r for _, r in datos])
    dias.to_csv(BASE / "dias.csv", index_label="fecha")
    resumen.to_csv(BASE / "frecuencia.csv", index=False)
    efectos = impacto(dias, carregar_config(mode="helsinki", crear_directoris=False).ruta("dades_processades"))
    efectos.to_csv(BASE / "impacto.csv", index=False)
    print(resumen.sum(numeric_only=True), resumen.primer_cuarto.value_counts())
    print(dias.groupby([dias.index >= CAMBIO.normalize(), dias.horas.eq(24)]).error.agg(
        ["size", "count", "max", lambda x: (x > 0.01).sum()]))
    print(dias.loc[dias.cuartos.gt(0) & (dias.index < CAMBIO.normalize())].head())
