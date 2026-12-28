"""Casos de control de la selección de contadores de Helsinki."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pandas as pd
import pytest

from enersight.ingesta.helsinki import control_diari

spec = spec_from_file_location("helsinki", Path(__file__).resolve().parents[1] / "scripts/seleccionar_helsinki.py")
hel = module_from_spec(spec)
spec.loader.exec_module(hel)

FICHA = {"buildingType": "Office", "locationName": "Oficina", "latitude": "60.2", "longitude": "24.9",
         "buildings": [{"purposeOfUse": "D toimisto"}]}


def lectura(t, valor):
    return {"timestamp": t.isoformat(), "locationName": "Oficina", "unit": "kWh",
            "reportingGroup": "Electricity", "value": valor}


def test_control_diario_tolerancia_duplicacion_y_ausencias():
    horas = pd.date_range("2026-01-01", periods=24 * 5, freq="h")
    serie = pd.Series(1., index=horas)
    serie.iloc[-1] = float("nan")
    totales = [lectura(horas[24 * i], v) for i, v in enumerate([24.01, 12, 24.011, None, 23])]
    control = control_diari(serie, totales, "Oficina")
    assert control.estat.tolist() == ["conforme", "discrepant", "discrepant", "sense_referencia", "incomplet"]
    assert control.suma_kwh.iloc[1] == 24
    with pytest.raises(ValueError):
        control_diari(serie, totales + totales[:1], "Oficina")
    with pytest.raises(ValueError):
        control_diari(serie, [dict(totales[0], unit="kW")], "Oficina")


@pytest.mark.parametrize("dia", ["2026-03-29", "2026-10-25"])
def test_excluye_cambio_horario_aunque_coincida_el_total(dia):
    horas = pd.date_range(dia, periods=48, freq="h")
    serie = pd.Series(1., index=horas)
    d = control_diari(serie, [lectura(t, 24) for t in horas[::24]], "Oficina")
    assert d.estat.tolist() == ["canvi_hora", "conforme"]


def test_discrepancia_no_se_propaga_a_la_mediana_semanal():
    from enersight.variables.features import calcular_nivell_recent

    horas = pd.date_range("2026-01-01", periods=24 * 15, freq="h")
    serie = pd.Series(1., index=horas)
    serie.iloc[168:192] = 2.
    control = control_diari(serie, [lectura(t, 24) for t in horas[::24]], "Oficina")
    filtrada = serie.where(control.estat.eq("conforme").reindex(horas.normalize()).to_numpy())
    df = pd.DataFrame(dict(timestamp=horas, building_id="ED-001", consum_kwh=filtrada.to_numpy()))
    assert calcular_nivell_recent(df).consum_hora_setmana_4s.iloc[-1] == 1


def test_limite_exclusivo_y_cuartos_incompletos():
    horas = [lectura(pd.Timestamp("2026-04-30 23:00"), 8), lectura(pd.Timestamp(hel.FIN), 500)]
    cuartos = [lectura(t, 3) for t in pd.date_range("2026-06-01", periods=96, freq="15min")]
    r = hel.auditar(FICHA, horas + cuartos[:1] + cuartos[4:-1])
    assert r["horas"] == 23
    assert r["horas_15min"] == 22
    assert r["pico_kwh"] == 12


def test_dos_series_del_mismo_codigo_no_se_suman():
    dato = lectura(pd.Timestamp("2024-01-01"), 8)
    r = hel.auditar(FICHA, [dato, dict(dato, locationName="Anexo")])
    assert "varias series" in r["motivo"]


def test_diez_dias_ausentes_no_quedan_ocultos_por_la_media_global():
    cambio = pd.Timestamp("2026-05-01 03:00")
    horas = [lectura(t, 10 + t.hour) for t in hel.HORAS if t < cambio
             and not (t.year == 2025 and t.month == 2 and t.day <= 10)]
    horas.extend(lectura(t, (10 + t.hour) / 4)
                 for t in pd.date_range(cambio, hel.FIN, freq="15min", inclusive="left"))
    r = hel.auditar(FICHA, horas)
    assert r["cobertura_pct"] > 99
    assert r["pct_2025"] < 98
    assert r["hueco_max_h"] == 240
    assert "cobertura" in r["motivo"]


def test_fonts_aillades_i_periodes(monkeypatch):
    from enersight.comu.config import ARREL_PROJECTE, carregar_config

    monkeypatch.setenv("ENERSIGHT_MODE", "bdg2")
    fonts = [carregar_config(ARREL_PROJECTE / "config.yaml", mode=mode, crear_directoris=False)
             for mode in ("demo", "bdg2", "helsinki")]
    assert [cfg.mode for cfg in fonts] == ["demo", "bdg2", "helsinki"]
    for ruta in fonts[0]["rutes"]:
        assert len({cfg.ruta(ruta) for cfg in fonts}) == 3
    assert [cfg["models"]["inici_prova"] for cfg in fonts] == ["2017-10-01"] * 2 + ["2026-01-01"]


def test_manifest_cohort():
    from enersight.ingesta import helsinki

    df = pd.read_csv(Path(helsinki.__file__).with_suffix(".csv"))
    assert df.codigo.is_unique
    assert df.tipo.value_counts().to_dict() == {"EducationalInstitution": 36, "Office": 4}
    assert df.latitude.between(59, 61).all() and df.longitude.between(24, 26).all()


def test_consum_no_es_potencia():
    from enersight.ingesta.helsinki import normalizar
    import pytest

    t = pd.Timestamp("2026-06-01")
    with pytest.raises(ValueError, match="unidad"):
        normalizar("Oficina", [dict(lectura(t, 3), unit="kW")])
    s, _ = normalizar("Oficina", [lectura(t + pd.Timedelta(minutes=i), 3) for i in range(0, 105, 15)])
    assert s[t] == 12 and pd.isna(s[t + pd.Timedelta(hours=1)])


def test_historic_no_suma_dies_parcials(tmp_path):
    from enersight.comu.config import Config
    from enersight.comu.emmagatzematge import escriure_taula
    from enersight.dashboard.dades import historic_diari

    cfg = Config({"rutes": {"dades_processades": "processed"}}, arrel=tmp_path)
    df = pd.DataFrame(dict(timestamp=pd.date_range("2016-01-01", periods=47, freq="h"),
                           consum_kwh=2, building_id="ED-001"))
    escriure_taula(df, cfg.ruta("dades_processades") / "readings.parquet")
    serie = historic_diari(cfg)["ED-001"]
    assert serie.iloc[0] == 48 and pd.isna(serie.iloc[1])


def test_meteo_utc_a_hora_civil(tmp_path):
    import json
    from enersight.ingesta.helsinki import meteo_helsinki

    utc = pd.date_range("2023-12-31", "2026-12-01", freq="h", inclusive="left")
    unidades = {"temperature_2m": "°C", "relative_humidity_2m": "%",
                "shortwave_radiation": "W/m²", "precipitation": "mm"}
    datos = {k: [0] * len(utc) for k in unidades}
    datos.update(time=utc.strftime("%Y-%m-%dT%H:%M").tolist(), temperature_2m=utc.hour.tolist())
    (tmp_path / "open_meteo_20231231_20261130.json").write_text(json.dumps({
        "utc_offset_seconds": 0, "hourly_units": unidades, "hourly": datos,
    }), encoding="utf8")
    serie = meteo_helsinki(tmp_path).set_index("timestamp").temperatura
    assert serie.index.equals(hel.HORAS)
    assert serie.loc["2024-01-01 12:00"] == 10
    assert serie.loc["2024-07-01 12:00"] == 9
    assert serie.loc["2024-10-27 03:00"] == 0.5
    assert serie.loc["2024-03-31 03:00"] == 0.5
