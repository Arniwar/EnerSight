import numpy as np
import pandas as pd
import pytest

from enersight.comu.config import carregar_config
from enersight.models.candidats import ModelHelsinki, crear_model
from enersight.models.explicacions import desar_explicacions, explicar_alertes
from enersight.variables.features import VARIABLES_MODEL


@pytest.mark.parametrize("us,n", [("Education", 26), ("Office", 25)])
def test_perfil_i_suport(tmp_path, us, n):
    for mode in ("bdg2", "demo"):
        cfg = carregar_config(mode=mode, crear_directoris=False)
        assert not isinstance(crear_model("xgboost", cfg["models"], 42), ModelHelsinki)
    cfg = carregar_config(mode="helsinki", crear_directoris=False)
    df = pd.DataFrame(1., index=range(72), columns=VARIABLES_MODEL)
    df = df.assign(timestamp=pd.date_range("2026-01-01", periods=72, freq="h"),
                   us_principal=us, consum_kwh=np.arange(72.), qualitat="ok", vacaciones=0,
                   actividad=1, preapertura=0, lag7=2., lag14=3., tendencia=0.)
    df.loc[60, "lag7"] = np.nan
    for nom in ("ridge", "xgboost"):
        m = crear_model(nom, cfg["models"], 42)
        if nom == "xgboost":
            assert m.estimador.n_estimators == 600 and m.estimador.max_depth == 5
            m.estimador.set_params(n_estimators=5)
        m.ajustar(df.iloc[:60])
        assert len(m.columnes) == n and "consum_mitja_28d" not in m.columnes
        assert m.entrada(df).loc[60, "lag7"] == 1 and pd.isna(df.loc[60, "lag7"])
        pred = m.predir(df.iloc[60:])
        assert np.isfinite(pred).all()
    desar_explicacions(tmp_path, "ED-001", m, df.iloc[60:], pred)
    shap = pd.read_parquet(tmp_path / "ED-001.parquet")
    assert shap.respaldo.sum() == 1
    np.testing.assert_array_equal(shap.prediccion, pred)


def test_revisio_amb_llindars_personalitzats():
    ts = pd.date_range("2026-04-04", periods=4, freq="h")
    dades = pd.DataFrame(dict(timestamp=ts, building_id="ED-001", consum_kwh=10., prediccio=6.,
                              z=[4., 4., 4., 3.1], qualitat=["ok"]*3+["interpolat"], respaldo=False,
                              vacaciones=0, base=5., ajuste_cero=0., shap_hora=1.))
    totes = pd.DataFrame(dict(building_id=[f"ED-{i:03d}" for i in range(1, 6)], inici=ts[0],
                              fi=ts[-1], signe="exces", hores=4))
    a = explicar_alertes(totes.head(1), totes, dades, 3, 4).iloc[0]
    assert a.sensible and a.collectiva and a.hores_interpolades == 1
    assert a.previst == a.base + a.calendari == 24
