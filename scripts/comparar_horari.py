"""Comparación emparejada de Ridge con NASA LST y UTC en hora civil para BDG2 2016–17."""
from pathlib import Path
import pandas as pd
import requests
import json
from enersight.comu.config import carregar_config
from enersight.comu.emmagatzematge import llegir_sql
from enersight.variables.meteo import parsejar_resposta_nasa, completar_buits
from enersight.variables.features import construir_features, VARIABLES_MODEL
from enersight.models.preparacio import files_valides, particio_temporal
from enersight.models.candidats import crear_model
from enersight.models.metriques import calcular_metriques
import numpy as np


def carregar_utc(site, fila, cfg, dest):
    params = {"parameters": ",".join(cfg["parametres"]), "community": cfg["comunitat"],
              "latitude": round(fila.lat, 4), "longitude": round(fila.lng, 4),
              "start": "20151231", "end": "20180101", "format": "JSON", "time-standard": "UTC"}
    path = dest / f"{site}.json"
    if path.exists():
        dades = json.loads(path.read_text())
        if dades["params"] != params:
            raise ValueError(f"Consulta de caché distinta en {site}")
        data = dades["data"]
    else:
        response = requests.get(cfg["url_api"], params=params, timeout=60)
        response.raise_for_status()
        data = response.json()
    if data["header"]["time_standard"] != "UTC":
        raise ValueError(site)
    df = parsejar_resposta_nasa(data, site)
    if not path.exists():
        path.write_text(json.dumps({"params": params, "data": data}))
    return df


def preparar(cfg, dest):
    dest.mkdir(parents=True, exist_ok=True)
    buildings = llegir_sql("SELECT * FROM buildings", cfg.ruta("sqlite"))
    proc = cfg.ruta("dades_processades")
    original = pd.read_parquet(proc / "weather.parquet")
    sites = buildings.groupby("site_id").first()
    parts = []
    for site, g in original.groupby("site_id"):
        if not g.font.eq("nasa_power").all():
            parts.append(g)
            continue
        fila = sites.loc[site]
        utc = carregar_utc(site, fila, cfg["meteo"], dest)
        print(site, len(utc), flush=True)
        utc["timestamp"] = utc.timestamp.dt.tz_localize("UTC").dt.tz_convert(fila.timezone).dt.tz_localize(None)
        # Una fila por hora civil como en el contador. Media en otoño e interpolación en primavera.
        cols = ["temperatura", "humitat", "radiacio", "precipitacio"]
        civil = utc.groupby("timestamp")[cols].mean().reset_index()
        civil = civil[civil.timestamp.between(g.timestamp.min(), g.timestamp.max())]
        parts.append(completar_buits(civil.assign(site_id=site, font="nasa_power")))
    return construir_features(pd.read_parquet(proc / "readings.parquet"), buildings, pd.concat(parts))


def comparar(cfg, dest):
    civil = preparar(cfg, dest / "utc")
    proc = cfg.ruta("dades_processades")
    lst = pd.read_parquet(proc / "features.parquet")
    claus = ["building_id", "timestamp"]
    pd.testing.assert_frame_equal(lst[claus], civil[claus])
    pd.testing.assert_series_equal(lst.consum_kwh, civil.consum_kwh)
    pred = pd.read_parquet(proc / "predictions.parquet").query("model == 'ridge'").set_index(claus)
    params = cfg["models"]
    resultats = []
    for edifici, original in lst.groupby("building_id"):
        alternatiu = civil.loc[original.index]
        transicio = original.font.iloc[0] == "nasa_power"
        a, b = [files_valides(g, VARIABLES_MODEL) for g in (original, alternatiu)]
        if not a.index.equals(b.index):
            raise ValueError(f"Cambia la cobertura en {edifici}")
        for variant, df in (("lst", a), ("civil", b)):
            p = particio_temporal(df, params["inici_prova"], params["setmanes_validacio"])
            for conjunt, train, test in (("validacio", p.entrenament_curt, p.validacio),
                                         ("prova", p.entrenament, p.prova)):
                model = crear_model("ridge", params, cfg.llavor)
                model.ajustar(train)
                yhat = model.predir(test)
                anterior = pred.loc[edifici, "prediccio"].loc[test.timestamp]
                if variant == "lst" or not transicio:
                    np.testing.assert_allclose(yhat, anterior, atol=1e-7, rtol=1e-8)
                resultats.append(dict(edifici=edifici, site=original.site_id.iloc[0], nasa=transicio,
                                       variant=variant, conjunt=conjunt, n=len(test),
                                       **calcular_metriques(test.consum_kwh, yhat)))
    resultat = pd.DataFrame(resultats)
    resultat.to_csv(dest / "ridge.csv", index=False)
    print(resultat.groupby(["conjunt", "variant"])[["cv_rmse", "wape", "mae"]].median())


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--dest", type=Path, default=Path("reports/horari"))
    args = parser.parse_args()
    comparar(carregar_config(args.config, crear_directoris=False), args.dest)
