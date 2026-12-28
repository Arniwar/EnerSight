from pathlib import Path

import pandas as pd
import pytest


@pytest.fixture
def scripts(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import alertas_36
    import calibrar_36
    return calibrar_36, alertas_36


def test_corte_y_seleccion_sensible(scripts):
    cal, _ = scripts
    with pytest.raises(ValueError, match="anteriores"):
        cal.escala(pd.DataFrame({"timestamp": pd.to_datetime(["2026-01-01"])}),
                   pd.Timestamp("2026-01-01"), "mixta")
    ensayos = pd.DataFrame([dict(inicio=i, ventana="mixta", k=k, kc=4., alertas=n,
                                 aviso_50=t, aviso_75=80., critica_50=25., critica_75=50.)
                            for i in [1, 2] for k, n, t in [(3., 20, 50.), (3.25, 16, 48.), (3.5, 5, 47.)]])
    assert cal.elegir(ensayos).k == 3.25
    ensayos.loc[1, "aviso_50"] = 47.
    assert cal.elegir(ensayos).k == 3.


def test_shap_episodio_y_solidez(scripts):
    _, a = scripts
    t = pd.date_range("2026-01-01", periods=3, freq="h")
    df = pd.DataFrame(dict(timestamp=t, building_id="ED-001", consum_kwh=6., base=2.,
                           ajuste_cero=0., prediccio=9., shap_hora=-1., shap_lag7=8.,
                           z=[-3.1, -3.4, -3.9], respaldo=False, vacaciones=0))
    episodio = pd.DataFrame([dict(building_id="ED-001", inici=t[0], fi=t[-1], hores=3, signe="defecte")])
    fila = a.enriquecer(episodio, df, 3.).iloc[0]
    assert fila.sensible and fila.pico == t[-1]
    assert fila.esperado == 27 and fila.real == 18 and fila.Historial == 24
    assert fila.principal == "lag7" and fila.aporte == 24
    assert not a.enriquecer(episodio, df.assign(z=-3.3), 3.).sensible.item()
    with pytest.raises(ValueError, match="incompletas"):
        a.enriquecer(episodio, df.drop(index=1), 3.)
    with pytest.raises(AssertionError):
        a.enriquecer(episodio, df.assign(base=20.), 3.)
