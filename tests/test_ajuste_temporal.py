from pathlib import Path

import pandas as pd
import pytest


@pytest.fixture
def seleccion(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import seleccion_34

    return seleccion_34


def ejemplo(s):
    filas = []
    for ed in ("A", "B", "C"):
        for i, inicio in enumerate(s.CORTES):
            for modelo in s.MODELOS:
                cv = {"baseline": 2, "xgb_33": 10, "ridge": 8 if ed == "A" else 15,
                      "random_forest": 9.8 if ed == "B" else 18}.get(modelo, 17)
                filas.append(dict(edificio=ed, inicio=inicio, modelo=modelo, semilla=42,
                                  cv=cv, wape=cv/2, n=100+i))
    return pd.DataFrame(filas)


def test_decision_sin_futuro_y_margen(seleccion):
    s = seleccion
    datos = ejemplo(s)
    inicio = s.CORTES[-1]
    with pytest.raises(ValueError, match="anteriores"):
        s.elegir(datos, inicio)
    eleccion = s.elegir(datos[datos.inicio < inicio], inicio)
    assert eleccion.comun.tolist() == ["xgb_33"]*3
    assert eleccion.familia.tolist() == ["ridge", "random_forest", "xgb_33"]
    assert eleccion.prudente.tolist() == ["ridge", "xgb_33", "xgb_33"]
    prueba = datos[datos.inicio == inicio].copy()
    prueba.loc[prueba.modelo == "ridge", "cv"] = 20
    filas = s.evaluar(eleccion, prueba)
    resumen = s.resumir(filas).set_index("politica")
    assert resumen.loc["familia", "empeoran"] == 1
    assert resumen.loc["familia", "mejoran"] == 1
    assert resumen.loc["prudente", "mejoran"] == 0


def test_cobertura_comparable(seleccion):
    s = seleccion
    d = ejemplo(s)
    s.comprobar(d, s.CORTES, ["A", "B", "C"])
    for mal in (d.iloc[1:], pd.concat([d, d.iloc[:1]]), d.assign(n=d.n + (d.modelo == "ridge"))):
        with pytest.raises(ValueError):
            s.comprobar(mal, s.CORTES, ["A", "B", "C"])


def test_particiones_temporales(seleccion):
    from ajuste_34 import particion

    datos = pd.DataFrame({"timestamp": pd.date_range("2024-01-01", "2026-12-01", freq="h")})
    for inicio, fin in zip(seleccion.CORTES, [*seleccion.CORTES[1:], "2026-12-01"]):
        tr, ev = particion(datos, inicio)
        assert tr.timestamp.max() < pd.Timestamp(inicio) == ev.timestamp.min()
        assert ev.timestamp.max() == pd.Timestamp(fin) - pd.Timedelta(hours=1)


def test_repetir_sin_cambiar_eleccion(seleccion):
    from estabilidad_34 import repetir

    s = seleccion
    datos = ejemplo(s)
    inicio = s.CORTES[-1]
    decision = s.elegir(datos[datos.inicio < inicio], inicio)
    ensayos = pd.concat([datos[datos.inicio == inicio].assign(semilla=i)
                         for i in [42, 17, 73, 101, 2026]])
    ref = ensayos[ensayos.modelo == "xgb_33"]
    resultado = repetir(decision, ensayos, ref)
    assert len(resultado) == 3*5*6
    assert resultado.groupby(["politica", "edificio"]).modelo.nunique().eq(1).all()
    with pytest.raises(ValueError):
        repetir(decision, ensayos[ensayos.modelo != "ridge"], ref)
