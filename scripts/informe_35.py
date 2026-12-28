"""Explicaciones locales e importancia global con el mismo peso por edificio."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from enersight.models.explicacions import ETIQUETAS, GRUPOS, importancia

RUTA = Path("reports/fase3/bloque35")
def resumir(pesos):
    # Las oficinas no reciben vacaciones, por tanto su peso en ellas es cero.
    matriz = pd.DataFrame(pesos).T.fillna(0.)
    np.testing.assert_allclose(matriz.sum(axis=1), 100.)
    grupos = pd.DataFrame({nombre: matriz.reindex(columns=cols, fill_value=0.).sum(axis=1)
                           for nombre, cols in GRUPOS.items()})
    np.testing.assert_allclose(grupos.sum(axis=1), 100.)
    return matriz, grupos


def generar(ruta):
    control = pd.read_csv(ruta / "control.csv")
    pesos = {}
    if len(control) != 40 or not control.edificio.is_unique or control.horas.sum() != 284392:
        raise ValueError("Control de cobertura incorrecto")
    for r in control.itertuples():
        df = pd.read_parquet(ruta / f"{r.edificio}.parquet").sort_values("timestamp")
        if len(df) != r.horas or df.timestamp.duplicated().any() or df.error_suma.max() > .002:
            raise ValueError("Explicaciones horarias inconsistentes")
        pesos[r.edificio] = importancia(df)
        cols = pesos[r.edificio].index.tolist()
        tabla = df[["consum_kwh", "prediccion", "base", "ajuste_cero", "respaldo", "sin_respaldo",
                    *cols, *["shap_" + c for c in cols]]].copy()
        tabla.insert(0, "fecha", df.timestamp.dt.strftime("%Y-%m-%d %H"))
        datos = tabla.to_json(orient="values", date_format="iso", double_precision=6)
        (ruta / f"{r.edificio}.js").write_text(
            f'recibir("{r.edificio}",{json.dumps(cols)},{datos});', encoding="utf8")
    matriz, grupos = resumir(pesos)
    matriz.to_csv(ruta / "importancia.csv", index_label="edificio", float_format="%.6f")
    grupos.to_csv(ruta / "grupos.csv", index_label="edificio", float_format="%.6f")
    resumen = {"nombres": ETIQUETAS, "pesos": matriz.to_dict("index"),
               "global": matriz.mean().to_dict(), "grupos": grupos.mean().to_dict()}
    html = Path(__file__).with_name("explicaciones_35.html").read_text(encoding="utf8")
    (ruta / "explicaciones.html").write_text(html.replace("__RESUMEN__", json.dumps(resumen)), encoding="utf8")
    print(grupos.mean().round(3))
    print(matriz.mean().nlargest(8).round(3))


if __name__ == "__main__":
    generar(RUTA)
