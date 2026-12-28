from pathlib import Path

import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def scripts33(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import experimentos_33
    import informe_33
    import respaldo_33

    return experimentos_33, informe_33, respaldo_33


@pytest.mark.parametrize("escuela", [True, False])
def test_simplificacion_anidada(scripts33, escuela):
    exp, _, _ = scripts33
    casos = exp.candidatos(escuela, True)
    anterior = set(casos["conjunto"])
    assert len(anterior) == 25 + int(escuela)
    for nombre, quitar in [("sin_horario", {"actividad", "preapertura"}),
                           ("sin_tendencia", {"tendencia"}), ("solo_lag7", {"lag14"})]:
        assert set(casos[nombre]) == anterior - quitar
        anterior = set(casos[nombre])
    assert ("vacaciones" in anterior) == escuela
    assert "lag7" in anterior and "consum_mitja_28d" not in anterior


def test_respaldo_solo_en_huecos(scripts33):
    _, _, sim = scripts33
    df = pd.DataFrame(dict(lag7=[0., np.nan, 3., np.nan], consum_hora_setmana_4s=[9., 7., 8., np.nan]))
    np.testing.assert_equal(sim.respaldo(df).to_numpy(), [0., 7., 3., np.nan])
    assert df.lag7.isna().sum() == 2


def test_comparacion_rechaza_horas_o_modelos_distintos(scripts33):
    _, informe, _ = scripts33
    tabla = pd.DataFrame(dict(inicio="2026-01-01", edificio="ED-018", semilla=42,
                              variante=informe.MODELOS, variables=21, n=100, cv=20., wape=10.))
    mod = tabla[tabla.variante == "sin_horario"].assign(original=20., cv=17., faltan=4)
    salida = informe.comparar(tabla, mod)
    assert salida.loc[salida.variante == "sin_horario_respaldo", "delta"].item() == -3.
    with pytest.raises(AssertionError):
        informe.comparar(tabla, mod.assign(original=19.))
    with pytest.raises(AssertionError):
        informe.comparar(tabla, mod.assign(n=99))
    with pytest.raises(ValueError):
        informe.comparar(tabla.iloc[1:], mod)
    contraste = pd.concat([mod.assign(variante="conjunto"), mod.assign(variante="quitar_lag14")])
    salida = informe.comparar(tabla, mod, contraste)
    assert salida.loc[salida.variante == "quitar_lag14_respaldo", "minimo"].item() == 20
    with pytest.raises(AssertionError):
        informe.comparar(tabla, mod, contraste.assign(faltan=5))
