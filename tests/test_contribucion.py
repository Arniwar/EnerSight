from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

spec = spec_from_file_location("contribucion", Path(__file__).resolve().parents[1] / "scripts/contribucion_variables.py")
ab = module_from_spec(spec)
spec.loader.exec_module(ab)


def test_ablaciones_conservan_orden_y_retiradas():
    casos = dict(ab.variantes(True))
    assert len(casos) == 25
    for nombre, cols in casos.items():
        quitar = ab.GRUPOS.get(nombre, [nombre])
        assert cols == [c for c in ab.VARIABLES_MODEL if c not in quitar]
    assert len(dict(ab.variantes(False))) == 4


def test_mismas_horas_y_orden_temporal(monkeypatch):
    class Estimador:
        def fit(self, x, y):
            self.fin = x.index.max()
            self.n = len(x.columns)

        def predict(self, x):
            assert self.fin < x.index.min()
            return np.full(len(x), 10. if self.n == 21 else 9.)

    class Modelo:
        estimador = Estimador()

    monkeypatch.setattr(ab, "crear_model", lambda *args: Modelo())
    df = pd.DataFrame({"timestamp": pd.date_range("2025-12-01", periods=35, freq="D"), "consum_kwh": 10.})
    df[ab.VARIABLES_MODEL] = 1.
    df.loc[32, ab.VARIABLES_HISTORIC[0]] = np.nan
    ref = df.loc[24:, ["timestamp"]].drop(index=32).assign(real=10., prediccio=10.)
    ref["conjunt"] = np.where(ref.index < 31, "validacio", "prova")
    cfg = {"inici_prova": "2026-01-01", "setmanes_validacio": 1}
    filas = pd.DataFrame(ab.evaluar("ED-001", df, ref, "ridge", cfg, 42))
    assert filas.groupby("periodo").n.unique().map(list).to_dict() == {"validacio": [7], "prova": [3]}
    assert filas.loc[filas.sin != "completo", "delta_cv"].eq(10).all()
    with pytest.raises(AssertionError):
        ab.evaluar("ED-001", df, ref.assign(prediccio=8.), "ridge", cfg, 42)


def test_mediana_de_cambios_emparejados():
    datos = pd.DataFrame(dict(modelo="ridge", periodo="prova", sin="historial",
                              edificio=["A", "B", "C"], n=24, cv=[30, 20, 10],
                              delta_cv=[20, 1, -30], wape=1., delta_wape=0.))
    fila = ab.resumen(datos).iloc[0]
    assert (fila.delta_cv, fila.empeoran, fila.mejoran) == (1, 2, 1)
