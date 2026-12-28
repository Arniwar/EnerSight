"""Selección de Helsinki a partir de Nuuka. Uso: python scripts/seleccionar_helsinki.py

Fuente: Helsingin kaupunkiympäristön toimiala, CC BY 4.0.
Véanse atribución, alcance y limitaciones en docs/FASE_2_FUENTES.md.
"""
import argparse
from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from enersight.ingesta.helsinki import FIN, HORAS, INICIO, TIPOS, auditar, consulta, preseleccion  # noqa: E402


def seleccionar(df, limite):
    aptos = df[df.motivo.eq("")].copy()
    aptos["min_pct"] = aptos[["pct_2024", "pct_2025", "pct_2026"]].min(axis=1)
    return aptos.sort_values(["tipo", "min_pct", "hueco_max_h", "ceros_h", "codigo"],
                             ascending=[False, False, True, True, True]).head(limite)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path("reports/fase2"))
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--limite", type=int, default=40, choices=range(30, 51))
    args = parser.parse_args()
    base = args.cache
    (base / "nuuka").mkdir(parents=True, exist_ok=True)
    filas = []
    for tipo in TIPOS:
        propiedades = consulta("Property/Search", {"SearchFromRecord": "BuildingType", "SearchString": tipo},
                               base / (tipo + ".json"), args.offline)
        for x in propiedades:
            fila = dict(nombre=x["locationName"], tipo=tipo, motivo=preseleccion(x))
            filas.append(fila)
            if fila["motivo"]:
                continue
            codigo = x["buildings"][0]["buildingCode"]
            fila.update(codigo=codigo, superficie_m2=x["buildings"][0]["totalArea"],
                        uso=x["purposeOfUse"])
            datos = consulta("EnergyData/Hourly/ListByProperty", {
                "Record": "BuildingCode", "SearchString": codigo, "ReportingGroup": "Electricity",
                "StartTime": INICIO, "EndTime": FIN,
            }, base / "nuuka" / (codigo + ".gz"), args.offline)
            fila.update(auditar(x, datos))
    df = pd.DataFrame(filas)
    if df.codigo.dropna().duplicated().any():
        raise ValueError("Revisar códigos de edificio repetidos")
    aptos = seleccionar(df, len(df))
    muestra = aptos.head(args.limite)
    df["seleccionado"] = df.index.isin(muestra.index)
    df.to_csv(base / "auditoria.csv", index=False, float_format="%.4f")
    muestra.drop(columns="motivo").to_csv(base / "seleccion.csv", index=False, float_format="%.4f")
    aptos.iloc[args.limite:].drop(columns="motivo").to_csv(base / "reservas.csv", index=False, float_format="%.4f")
    print(df.motivo.value_counts(), muestra.tipo.value_counts(), sep="\n")
    if len(muestra) < 30:
        raise ValueError("Menos de 30 edificios aptos. Revisar la muestra antes de entrenar.")


if __name__ == "__main__":
    main()
