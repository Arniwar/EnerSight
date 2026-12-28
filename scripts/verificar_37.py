"""Comprobaciones locales con las tres fuentes completas y los experimentos 3.5 y 3.6."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def verificar_panel():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/enersight/dashboard/app.py"),
                            default_timeout=120)

    def seleccionar(nombre, texto):
        campo = next(x for x in app.selectbox if x.label == nombre)
        campo.select(next(x for x in campo.options if x.startswith(texto))).run()
        assert not app.exception and not app.error, (app.exception, app.error)

    app.run()
    assert not app.exception and len(app.tabs) == 5, app.exception
    seleccionar("Edifici", "ED-018")
    seleccionar("Dia amb prediccions", "2026-11-18")
    next(x for x in app.selectbox if x.label == "Hora local de Helsinki").select_index(11).run()
    assert not app.exception and any("87.33" in m.value for m in app.markdown)
    seleccionar("Edifici", "ED-005")
    seleccionar("Període o alerta de l’edifici", "2026-02-16 07:00")
    assert any("89.74" in m.value for m in app.metric)
    assert next(x for x in app.selectbox if x.label == "Hora local de Helsinki").value.hour == 9
    seleccionar("Model", "ridge")
    assert len(app.tabs) == 4
    for mode, model in [("BDG2", "ridge"), ("Demo", "random_forest")]:
        seleccionar("Font de dades", mode)
        assert len(app.tabs) == 4
        assert next(x for x in app.selectbox if x.label == "Model").value == model
    print("Panel OK: Helsinki, hora, episodio, cambio de modelo, BDG2 y demo")


def verificar_helsinki(ruta, experimentos):
    from verificar_fuentes import comprobar
    from enersight.api.servei import Servei
    from enersight.comu.config import carregar_config

    cfg = carregar_config(ruta, mode="helsinki", crear_directoris=False)
    modelo, pred, _ = comprobar(cfg.ruta("sqlite").parent, "helsinki")
    assert modelo == "xgboost"
    servicio = Servei(cfg)
    episodios = []
    for ed in servicio.edificis():
        nombre = ed["building_id"]
        actual = pd.read_parquet(cfg.ruta("dades_processades") / "shap" / f"{nombre}.parquet")
        ref = pd.read_parquet(experimentos / "bloque35" / f"{nombre}.parquet")
        cols = ["timestamp", "prediccion", "base", "ajuste_cero", "respaldo", *ref.filter(regex="^shap_")]
        pd.testing.assert_frame_equal(actual[cols], ref[cols], check_exact=True)
        episodios.extend(dict(r, building_id=nombre) for r in servicio.alertes(nombre, explicar=True)["alertes"])
    claves = ["building_id", "inici", "fi", "gravetat", "signe"]
    a = pd.DataFrame(episodios)
    a[["inici", "fi"]] = a[["inici", "fi"]].apply(pd.to_datetime)
    b = pd.read_csv(experimentos / "bloque36/episodios.csv", parse_dates=["inici", "fi"])
    a, b = [df.set_index(claves).sort_index() for df in (a, b)]
    pd.testing.assert_index_equal(a.index, b.index)
    np.testing.assert_allclose(a.previst, b.esperado, atol=1e-6, rtol=0)
    np.testing.assert_array_equal(a.collectiva, b.colectiva)
    np.testing.assert_array_equal(a.sensible, b.sensible)
    np.testing.assert_array_equal(a.principal, b.principal)
    assert len(pred) == 957072 and len(a) == 912
    print("Helsinki OK: todas las horas SHAP y los episodios coinciden con 3.5 y 3.6")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", action="store_true")
    parser.add_argument("--config", type=Path, default=Path("config.yaml"))
    parser.add_argument("--experimentos", type=Path, default=Path("reports/fase3"))
    args = parser.parse_args()
    if args.panel:
        verificar_panel()
    else:
        verificar_helsinki(args.config, args.experimentos)
