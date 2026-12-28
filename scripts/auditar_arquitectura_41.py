"""Mide la cobertura de las consultas v1 sin modificar los resultados del pipeline."""
import argparse
import csv
import sys
from pathlib import Path

import pandas as pd

from enersight.api.servei import Servei
from enersight.comu.config import carregar_config
from enersight.alertes.registre_alertes import carregar_alertes


def auditar(config, fuente):
    cfg = carregar_config(config, mode=fuente, crear_directoris=False)
    servicio = Servei(cfg)
    edificios = {fila["building_id"] for fila in servicio.edificis()}
    datos = servicio.dades()
    pred = datos.prediccions
    prueba = pred[(pred.conjunt == "prova") & (pred.model == datos.model_seleccionat)]
    horas = prueba.groupby("building_id").size()
    if set(horas.index) != edificios or prueba.duplicated(["building_id", "timestamp"]).any():
        raise ValueError(f"{fuente}: revisar cobertura y duplicados del modelo seleccionado")
    limite = int(cfg["api"]["max_files_resposta"])
    ejemplo = "ED-001" if "ED-001" in edificios else sorted(edificios)[0]
    respuesta = servicio.prediccions(ejemplo)
    if (respuesta["files"] != min(limite, horas[ejemplo])
            or respuesta["retallat"] != (horas[ejemplo] > limite)):
        raise ValueError(f"{fuente}: límite distinto del observado en el servicio")
    # Reconstruir la serie por meses contra el mismo método usado por FastAPI.
    instantes = prueba.loc[prueba.building_id == ejemplo, "timestamp"].sort_values()
    recuperados = []
    for mes in instantes.dt.to_period("M").unique():
        parte = servicio.prediccions(ejemplo, str(mes.start_time.date()), str(mes.end_time.date()))
        if parte["retallat"]:
            raise ValueError(f"{fuente}: mes incompleto en el servicio")
        recuperados.extend(fila["timestamp"] for fila in parte["dades"])
    if recuperados != [t.isoformat() for t in instantes]:
        raise ValueError(f"{fuente}: horas omitidas o duplicadas al consultar por meses")
    alertas = carregar_alertes(cfg.ruta("sqlite"))
    cruzan = alertas.inici.dt.normalize() != alertas.fi.dt.normalize()
    calendario = pd.date_range(prueba.timestamp.min().normalize(),
                               prueba.timestamp.max().normalize() + pd.Timedelta(days=1),
                               freq="h", inclusive="left")
    return {
        "fuente": fuente, "edificios": len(edificios), "modelo": datos.model_seleccionat,
        "filas_predicciones": len(pred),
        "mib_dataframe": round(pred.memory_usage(index=True, deep=True).sum() / 2**20, 2),
        "horas_prueba": int(horas.sum()), "min_horas": int(horas.min()), "max_horas": int(horas.max()),
        "limite": limite, "series_truncadas": int((horas > limite).sum()),
        "horas_fuera_primera_respuesta": int((horas-limite).clip(lower=0).sum()),
        "ejemplo": ejemplo, "horas_ejemplo": int(horas[ejemplo]), "devueltas": respuesta["files"],
        "ultima_devuelta": respuesta["dades"][-1]["timestamp"],
        "ultima_disponible": prueba.loc[prueba.building_id == ejemplo, "timestamp"].max().isoformat(),
        "horas_por_meses": len(recuperados), "horas_sin_prediccion": len(calendario)*len(horas)-int(horas.sum()),
        "alertas": len(alertas), "alertas_cruzan_dia": int(cruzan.sum()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True, help="Configuración con las tres fuentes procesadas")
    args = parser.parse_args()
    filas = [auditar(args.config, fuente) for fuente in ("helsinki", "bdg2", "demo")]
    writer = csv.DictWriter(sys.stdout, fieldnames=filas[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(filas)
