from pathlib import Path

import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def informes(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import explicar_35
    import informe_35

    return explicar_35, informe_35


def test_tree_shap_reconstruye_y_separa_recorte(informes):
    exp, _ = informes
    x = pd.DataFrame({"hora": np.arange(30), "lag7": [np.nan, 2., 4.]*10}, index=range(5, 35))
    modelo = exp.xgb.XGBRegressor(n_estimators=10, max_depth=2, n_jobs=1).fit(x, x.hora-15)
    salida = exp.descomponer(modelo, x)
    assert salida.index.equals(x.index)
    assert salida.ajuste_cero.max() > 0
    suma = salida.base + salida.shap_hora + salida.shap_lag7 + salida.ajuste_cero
    np.testing.assert_allclose(suma, salida.prediccion, atol=.002)
    assert salida.prediccion.min() == 0


def test_importancia_sin_cancelacion_ni_sesgo_de_escala(informes):
    _, inf = informes
    a = inf.importancia(pd.DataFrame({"shap_lag7": [-3., 3.], "shap_vacaciones": [1., -1.]}))
    b = inf.importancia(pd.DataFrame({"shap_temperatura": [500.]}))
    matriz, grupos = inf.resumir({"escuela": a, "oficina": b})
    assert matriz.loc["oficina", "vacaciones"] == 0
    assert grupos.mean()["Historial"] == pytest.approx(37.5)
    assert grupos.mean()["Meteorología"] == pytest.approx(50.)
    assert grupos.mean()["Calendario y horarios"] == pytest.approx(12.5)


@pytest.mark.parametrize("valor", [0., np.nan, np.inf])
def test_importancia_invalida(informes, valor):
    _, inf = informes
    with pytest.raises(ValueError):
        inf.importancia(pd.DataFrame({"shap_hora": [valor]}))
