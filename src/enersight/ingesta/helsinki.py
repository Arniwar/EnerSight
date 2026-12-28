"""Selección de Helsinki a partir de Nuuka. Uso: python scripts/seleccionar_helsinki.py

Fuente: Helsingin kaupunkiympäristön toimiala, CC BY 4.0.
Véanse atribución, alcance y limitaciones en docs/FASE_2_FUENTES.md.
"""
import gzip
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd
import requests

API = "https://helsinki-openapi.nuuka.cloud/api/v1.0/"
TIPOS = ("EducationalInstitution", "Office")
INICIO, FIN = "2024-01-01", "2026-12-01"
HORAS = pd.date_range(INICIO, FIN, freq="h", inclusive="left")


def descargar(ruta, params):
    respuesta = requests.get(API + ruta, params={"Customer": "Helsinki", **params}, timeout=120)
    respuesta.raise_for_status()
    registros = respuesta.json()
    if not isinstance(registros, list):
        raise ValueError(f"Respuesta inesperada para {ruta}")
    time.sleep(0.5)
    return registros


def consulta(ruta, params, archivo, offline):
    if not archivo.exists():
        if offline:
            raise FileNotFoundError(archivo)
        try:
            registros = descargar(ruta, params)
        except (requests.Timeout, requests.HTTPError) as error:
            if "StartTime" not in params or (error.response is not None and error.response.status_code < 500):
                raise
            # El servicio admite ambos extremos. No contar dos veces el límite.
            cortes = [INICIO, "2025-01-01", "2026-07-01", "2026-10-01", FIN]
            registros = []
            for inicio, fin in zip(cortes, cortes[1:]):
                tramo = descargar(ruta, dict(params, StartTime=inicio, EndTime=fin))
                registros.extend(r for r in tramo if r["timestamp"][:10] < fin)
        contenido = json.dumps(registros, ensure_ascii=False).encode()
        archivo.write_bytes(gzip.compress(contenido) if archivo.suffix == ".gz" else contenido)
        return registros
    datos = archivo.read_bytes()
    return json.loads(gzip.decompress(datos) if archivo.suffix == ".gz" else datos)


def preseleccion(x):
    if len(x.get("buildings") or []) != 1:
        return "número de edificios distinto de uno"
    nombre = x["locationName"].lower()
    if any(t in nombre for t in ("disab", "poist")):
        return "inactiva"
    uso = x.get("purposeOfUse") or ""
    if not (uso.startswith("H ") or uso == "D toimisto"):
        return "uso distinto o ausente"
    if (x.get("totalArea") or 0) <= 0 or not x["buildings"][0].get("buildingCode"):
        return "faltan metadatos"
    return ""


def mayor_racha(mask):
    bordes = np.diff(np.r_[0, np.asarray(mask, dtype=int), 0])
    return int((np.flatnonzero(bordes == -1) - np.flatnonzero(bordes == 1)).max(initial=0))


def auditar(x, datos):
    edificio = x["buildings"][0]
    nombre = x["locationName"]
    oficina = x["buildingType"] == "Office"
    causas = []
    uso = edificio.get("purposeOfUse") or ""
    if not uso.startswith(("D toimisto", "151 ") if oficina else ("H ", "511 ")):
        causas.append("uso inconsistente")
    if not (59 < float(x["latitude"] or 0) < 61 and 24 < float(x["longitude"] or 0) < 26):
        causas.append("coordenadas")
    try:
        _, informe = normalizar(nombre, datos)
    except ValueError as exc:
        return {"motivo": str(exc)}
    informe["motivo"] = ", ".join(filter(None, [*causas, informe["motivo"]]))
    return informe


def normalizar(nombre, datos):
    causas = []
    if not datos:
        raise ValueError("sin lecturas")
    d = pd.DataFrame(datos)
    if d.locationName.nunique(dropna=False) != 1:
        raise ValueError("varias series para el mismo código")
    if not d.locationName.fillna("").eq(nombre).all():
        raise ValueError("nombre distinto del catálogo")
    if not (d.unit.fillna("").eq("kWh") & d.reportingGroup.fillna("").eq("Electricity")).all():
        raise ValueError("magnitud o unidad incorrecta")
    d.index = pd.to_datetime(d.timestamp, format="ISO8601")
    d = d[(d.index >= INICIO) & (d.index < FIN)]
    if not d.index.is_unique:
        raise ValueError("marcas duplicadas")
    v = pd.to_numeric(d.value, errors="coerce").sort_index()
    if not v.index.floor("15min").equals(v.index):
        raise ValueError("fuera de rejilla")
    negativos = int(v.lt(0).sum())
    # Se suman kWh, nunca potencias. Una hora con cuartos incompletos queda vacía.
    v = v.where(np.isfinite(v) & v.ge(0))
    horas = v.index.floor("h")
    grupos = v.groupby(horas)
    n = grupos.size()
    cuartos = n.gt(1) | pd.Series(v.index.minute != 0, index=horas).groupby(level=0).any()
    # Inferir el inicio del régimen de 15 minutos por día. Aislar horas
    # incompletas aunque el único dato recibido caiga justo en punto.
    dias = n.index.normalize()
    regimen = cuartos.groupby(dias).transform("sum").ge(12)
    cuartos |= (regimen & (dias != pd.Timestamp("2026-05-01"))) | (n.index >= pd.Timestamp("2026-05-01 03:00"))
    completa = grupos.count().eq(np.where(cuartos, 4, 1))
    s = grupos.sum().where(completa).reindex(HORAS)
    if negativos:
        causas.append("negativos")
    cobertura = s.notna().groupby(s.index.year).mean() * 100
    hueco = mayor_racha(s.isna())
    ceros = mayor_racha(s.eq(0))
    plana = mayor_racha(s.eq(s.shift())) + 1
    if cobertura.min() < 98:
        causas.append("cobertura")
    if hueco > 72:
        causas.append("hueco")
    if ceros >= 24 or s.eq(0).sum() > 0.01 * s.count():
        causas.append("ceros")
    if plana >= 48:
        causas.append("constante")
    return s, dict(horas=int(s.count()), cobertura_pct=100*s.count()/len(s),
                horas_2024=int(s.loc["2024"].count()), horas_2025=int(s.loc["2025"].count()),
                horas_2026=int(s.loc["2026"].count()), consumo_mediano_kwh=s.median(),
                pico_kwh=s.max(),
                **{f"pct_{y}": cobertura[y] for y in (2024, 2025, 2026)},
                hueco_max_h=hueco, ceros_h=int(s.eq(0).sum()), racha_ceros_h=ceros,
                constante_max_h=plana, negativos=negativos, horas_15min=int((cuartos & completa).sum()),
                motivo=", ".join(causas))



def control_diari(serie, registres, nom, tolerancia=0.01):
    """Compara energia bruta. Cap total diari entra a les variables del model."""
    df = pd.DataFrame(registres)
    if df.empty or not (df.locationName.eq(nom) & df.unit.eq("kWh")
                        & df.reportingGroup.eq("Electricity")).all():
        raise ValueError(f"Sèrie diària invàlida per a {nom}")
    dates = pd.DatetimeIndex(pd.to_datetime(df.timestamp, format="ISO8601"))
    if dates.tz is not None or not dates.is_unique or not dates.equals(dates.normalize()):
        raise ValueError(f"Dates diàries invàlides per a {nom}")
    total = pd.to_numeric(df.value, errors="coerce").set_axis(dates)
    grups = serie.resample("D")
    dies = pd.DataFrame({"hores": grups.count(), "suma_kwh": grups.sum(min_count=1)})
    dies["diari_kwh"] = total.where(np.isfinite(total) & total.ge(0))
    if dies.diari_kwh.isna().all():
        raise ValueError(f"Sense referència diària per a {nom}")
    dies["diferencia_kwh"] = dies.suma_kwh - dies.diari_kwh
    # La graella de 24 hores no representa les 23 o 25 hores físiques.
    limits = pd.date_range(dies.index.min(), periods=len(dies) + 1, tz="Europe/Helsinki")
    canvi = (limits[1:] - limits[:-1]) != pd.Timedelta(days=1)
    dies["canvi_hora"] = canvi
    dies["estat"] = np.select(
        [canvi, dies.hores.ne(24), dies.diari_kwh.isna(),
         dies.diferencia_kwh.abs().gt(tolerancia + 1e-9)],
        ["canvi_hora", "incomplet", "sense_referencia", "discrepant"], default="conforme")
    if not dies.estat.eq("conforme").any():
        raise ValueError(f"Cap dia verificat per a {nom}")
    return dies.rename_axis("data")


def carregar_helsinki(cache: Path):
    """Helsingin kaupunkiympäristön toimiala (CC BY 4.0), mostra fixa de 40 edificis."""
    mostra = pd.read_csv(Path(__file__).with_suffix(".csv"), dtype={"codigo": str})
    if len(mostra) != 40 or not mostra.codigo.is_unique or not mostra.codigo.str.isalnum().all():
        raise ValueError("Manifest de Helsinki invàlid")
    directori = cache / "nuuka"
    directori.mkdir(parents=True, exist_ok=True)
    (cache / "daily").mkdir(parents=True, exist_ok=True)
    lectures, meta, controls = [], [], []
    for fila in mostra.itertuples():
        params = {
            "Record": "BuildingCode", "SearchString": fila.codigo, "ReportingGroup": "Electricity",
            "StartTime": INICIO, "EndTime": FIN,
        }
        dades = consulta("EnergyData/Hourly/ListByProperty", params, directori / (fila.codigo + ".gz"), False)
        oficina = fila.tipo == "Office"
        serie, informe = normalizar(fila.nombre, dades)
        if informe["motivo"]:
            raise ValueError(f"{fila.codigo}: {informe['motivo']}")
        diaris = consulta("EnergyData/Daily/ListByProperty", params, cache / "daily" / (fila.codigo + ".gz"), False)
        control = control_diari(serie, diaris, fila.nombre)
        controls.append(control.reset_index().assign(building_id=fila.codigo))
        # Blocs de dies sencers abans de la neteja i de qualsevol retard.
        aptes = control.estat.eq("conforme").reindex(HORAS.normalize()).to_numpy()
        lectures.append(pd.DataFrame(dict(building_id=fila.codigo, timestamp=HORAS,
                                           consum_kwh=serie.where(aptes).to_numpy())))
        meta.append(dict(building_id=fila.codigo, site_id="HEL", sqm=fila.superficie_m2,
                         lat=fila.latitude, lng=fila.longitude, timezone="Europe/Helsinki",
                         yearbuilt=int(fila.yearOfIntroduction[:4]),
                         primaryspaceusage="Office" if oficina else "Education"))
    return pd.concat(lectures, ignore_index=True), pd.DataFrame(meta), pd.concat(controls, ignore_index=True)


def meteo_helsinki(cache: Path):
    """Històric Open-Meteo (CC BY 4.0). Hora civil local sense duplicar la tardor."""
    from ..variables.meteo import completar_buits

    camps = {"temperature_2m": "temperatura", "relative_humidity_2m": "humitat",
             "shortwave_radiation": "radiacio", "precipitation": "precipitacio"}
    fitxer = cache / "open_meteo_20231231_20261130.json"
    if fitxer.exists():
        dades = json.loads(fitxer.read_bytes())
    else:
        resposta = requests.get("https://archive-api.open-meteo.com/v1/archive", params={
            "latitude": 60.18, "longitude": 24.94, "start_date": "2023-12-31",
            "end_date": "2026-11-30", "hourly": ",".join(camps), "timezone": "UTC",
        }, timeout=90)
        resposta.raise_for_status()
        dades = resposta.json()
    unitats = {"temperature_2m": "°C", "relative_humidity_2m": "%",
               "shortwave_radiation": "W/m²", "precipitation": "mm"}
    if any(dades["hourly_units"].get(k) != v for k, v in unitats.items()):
        raise ValueError("Unitats meteorològiques inesperades")
    if dades["utc_offset_seconds"] != 0:
        raise ValueError("S'esperava meteorologia UTC")
    df = pd.DataFrame(dades["hourly"]).rename(columns=camps)
    utc = pd.to_datetime(df.pop("time"), utc=True)
    if not utc.is_unique:
        raise ValueError("Hores UTC duplicades")
    if df.isna().any().any() or not pd.DatetimeIndex(utc).equals(
        pd.date_range("2023-12-31", "2026-12-01", inclusive="left", freq="h", tz="UTC")
    ):
        raise ValueError("Meteorologia UTC incompleta")
    df.index = utc.dt.tz_convert("Europe/Helsinki").dt.tz_localize(None)
    df = df.groupby(level=0).mean().reindex(HORAS).rename_axis("timestamp").reset_index()
    meteo = completar_buits(df.assign(site_id="HEL", font="open_meteo"))
    if meteo.isna().any().any():
        raise ValueError("Meteorologia de Helsinki incompleta")
    if not fitxer.exists():
        fitxer.write_text(json.dumps(dades), encoding="utf8")
    return meteo
