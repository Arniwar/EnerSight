from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from enersight.variables.experimentals import candidatas
from enersight.variables.features import VARIABLES_MODEL

spec = spec_from_file_location("exp", Path(__file__).resolve().parents[1] / "scripts/experimentos_32.py")
exp = module_from_spec(spec)
spec.loader.exec_module(exp)


def datos(inicio="2026-10-12", dias=1, uso="Education"):
    fechas = pd.date_range(inicio, periods=24*dias, freq="h")
    return pd.DataFrame(dict(timestamp=fechas, building_id="ED-001", us_principal=uso,
                             consum_kwh=np.arange(len(fechas), dtype=float),
                             laborable=(fechas.day_of_week < 5).astype(int)))


def test_vacaciones_oficinas_y_horarios_independientes():
    colegio = candidatas(datos(dias=7))
    oficina = candidatas(datos(dias=7, uso="Office"))
    assert colegio.vacaciones.sum() == 5*24 and oficina.vacaciones.sum() == 0
    assert colegio.actividad.sum() == 5*8 and oficina.actividad.sum() == 5*10
    assert colegio.preapertura.sum() == 10
    assert not (colegio.actividad & colegio.preapertura).any()
    assert colegio.actividad.iloc[8] == 1 and colegio.actividad.iloc[16] == 0
    assert oficina.actividad.iloc[17] == 1 and oficina.actividad.iloc[18] == 0
    assert exp.variantes(False)["base"] == exp.variantes(False)["vacaciones"]
    assert exp.variantes(True)["base"] == VARIABLES_MODEL


def test_fin_del_verano_y_receso_de_invierno():
    assert candidatas(datos("2025-08-06", 2)).vacaciones.sum() == 24
    assert candidatas(datos("2026-08-11", 2)).vacaciones.sum() == 24
    assert candidatas(datos("2024-02-19", 7)).vacaciones.sum() == 120


def test_lag_y_tendencia_respetan_corte_semanal():
    df = datos("2025-01-01", 42)
    anterior = candidatas(df)
    i = 900
    assert anterior.lag7.iloc[i] == i-168 and anterior.lag14.iloc[i] == i-336
    assert anterior.tendencia.iloc[i] == pytest.approx(336.)
    df.loc[i-167:, "consum_kwh"] = 1e6
    cols = ["lag7", "lag14", "tendencia"]
    pd.testing.assert_frame_equal(anterior.loc[:i, cols], candidatas(df).loc[:i, cols])
    df.loc[i-168, "consum_kwh"] = np.nan
    assert pd.isna(candidatas(df).lag7.iloc[i])
    with pytest.raises(ValueError, match="Rejilla"):
        candidatas(df.drop(index=1))


def test_mediana_por_edificio_sin_duplicar_horas_entre_semillas():
    tabla = pd.DataFrame(dict(inicio="2026-01-01", tramo="total", variante="actividad",
                              edificio=["a", "a", "a", "b", "b", "b"], n=24,
                              delta_cv=[-3, -2, 1, 4, 5, 6], delta_wape=0., cv=10., wape=5.))
    resumen = exp.resumir(tabla).iloc[0]
    assert (resumen.edificios, resumen.horas, resumen.mejoran, resumen.delta_cv) == (2, 48, 1, 1.5)


def test_informe_detecta_semillas_ausentes_y_comparaciones_incoherentes(tmp_path):
    ruta = Path(__file__).resolve().parents[1] / "scripts/informe_32.py"
    spec_informe = spec_from_file_location("informe", ruta)
    informe = module_from_spec(spec_informe)
    spec_informe.loader.exec_module(informe)
    for anio in (2025, 2026):
        filas = [
            dict(inicio=f"{anio}-{mes:02}-01", edificio=i, uso="Education" if i < 36 else "Office",
                 semilla=s, tramo=tramo, variante=v, n=48 if tramo == "total" else 24,
                 cv=10., wape=8., delta_cv=0., delta_wape=0.)
            for mes in ([1, 4, 7, 10] if anio == 2025 else [1])
            for s in ([42] if anio == 2025 else exp.SEMILLAS)
            for i in range(40)
            for tramo in (["total", "receso", "ordinario"] if i < 36 else ["total"])
            for v in exp.variantes(i < 36)
        ]
        archivo = tmp_path / f"detalle_{anio}.csv"
        df = pd.DataFrame(filas)
        df.to_csv(archivo, index=False)
    assert len(informe.preparar(tmp_path)) == 6048
    df[df.semilla != 17].to_csv(archivo, index=False)
    with pytest.raises(ValueError, match="semillas"):
        informe.preparar(tmp_path)
    df.loc[1, "delta_cv"] = -2.
    df.to_csv(archivo, index=False)
    with pytest.raises(AssertionError):
        informe.preparar(tmp_path)
