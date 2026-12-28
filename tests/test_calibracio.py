import pandas as pd
import pytest

from enersight.alertes.calibracio import combinar_sigma, residus_anuals


def test_escala_acotada_per_model_i_dia():
    recent = pd.DataFrame(dict(model=["ridge", "ridge", "xgboost", "prophet"],
                               building_id="ED-001", laborable=[0, 1, 0, 0], sigma=10.))
    anual = recent.iloc[:3].loc[recent.index[:3].repeat(3)].copy()
    anual["residu"] = [-100, 0, 100, -1, 0, 1, -12.1, 0, 12.1]
    out = combinar_sigma(recent, anual)
    assert out.sigma.tolist() == pytest.approx([12.5, 7.5, 11., 10.])
    assert recent.sigma.eq(10.).all()


def test_plecs_sense_futur(monkeypatch):
    from enersight.alertes import calibracio
    from enersight.variables.features import VARIABLES_MODEL

    df = pd.DataFrame({"timestamp": pd.date_range("2024-12-01", "2026-02-01", freq="MS")})
    df[VARIABLES_MODEL] = 1
    df["building_id"] = "ED-001"
    df["consum_kwh"] = 10
    df.loc[df.timestamp.dt.year.eq(2026), "consum_kwh"] = 9999

    class Model:
        def ajustar(self, tr):
            self.fi = tr.timestamp.max()
            return self

        def predir(self, va):
            assert self.fi < va.timestamp.min()
            return va.consum_kwh.to_numpy() * 0.9

    monkeypatch.setattr(calibracio, "crear_model", lambda *args: Model())
    resultat = residus_anuals(df, {"candidats": ["ridge"], "inici_prova": "2026-01-01", "n_jobs": 1}, 42)
    assert len(resultat) == 12
    assert resultat.timestamp.dt.year.eq(2025).all()
    assert resultat.residu.eq(1).all()
