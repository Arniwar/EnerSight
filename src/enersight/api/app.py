"""
EnerSight · API REST de prediccions (RF14)
==========================================
Responsables: Ian Flores Fernández (aplicació i seguretat) i Ainoa Piudo Cabello (servei.py)

Implementa el contracte definit al TEA3. La lògica és a servei.py; aquest fitxer
només tradueix les peticions HTTP i els errors.

Punts d'accés (FastAPI, contenidor 'enersight-api', port intern 8000):

    GET /salut                                  -> estat del servei (sense clau)
    GET /edificis                               -> llista d'edificis (sense id originals)
    GET /edificis/{id}/prediccions?inici&fi&model -> sèrie real / predicció / residu
    GET /edificis/{id}/alertes?gravetat         -> alertes de l'edifici
    GET /models/resum                           -> mètriques del conjunt de prova i deriva

Seguretat:
  * Tots els punts d'accés, excepte /salut, demanen la capçalera  X-API-Key.
  * La clau es llegeix de la variable d'entorn ENERSIGHT_API_KEY (fitxer .env,
    mai al codi ni a config.yaml). Si no està definida, l'API es nega a servir
    dades (503): és més segur fallar tancat que obert.
  * La comparació de la clau es fa en temps constant (hmac.compare_digest).
  * En producció l'API només és accessible a través del proxy HTTPS (Nginx).

Execució:
    uvicorn enersight.api.app:app --host 0.0.0.0 --port 8000      (local)
    docker compose up -d api                                      (VM)
Documentació interactiva: /api/docs (a través del proxy) o http://localhost:8000/docs
"""

from __future__ import annotations

import hmac
import os

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse

from ..comu.config import Config, config_lectura
from .servei import ErrorPeticio, NoTrobat, SenseDades, Servei
from .v2 import router

PUNTS_ACCES = [
    ("GET", "/salut"),
    ("GET", "/edificis"),
    ("GET", "/edificis/{building_id}/prediccions"),
    ("GET", "/edificis/{building_id}/alertes"),
    ("GET", "/edificis/{building_id}/explicacio"),
    ("GET", "/models/resum"),
]


def crear_app(servei: Servei | None = None, *, sources: dict[str, Config] | None = None) -> FastAPI:
    if sources is None:
        if servei is None and config_lectura("demo").get("separar_fonts"):
            sources = {key: config_lectura(key) for key in ("helsinki", "bdg2", "demo")}
        else:
            cfg = servei.cfg if servei is not None else config_lectura()
            sources = {cfg.mode: cfg}
    if any(key != cfg.mode for key, cfg in sources.items()):
        raise ValueError("Source and configured mode must match")
    servei = servei or Servei(config_lectura())
    app = FastAPI(
        title="EnerSight API",
        version=str(servei.cfg.get("versio")),
        description="API REST de prediccions i alertes de consum energètic (RF14). Grup DataMakers · IOC.",
        root_path=os.environ.get("ENERSIGHT_API_ROOT", ""),
    )

    def comprovar_clau(x_api_key: str | None = Header(default=None)) -> None:
        esperada = os.environ.get("ENERSIGHT_API_KEY", "")
        if not esperada:
            raise HTTPException(503, "L'API no té cap clau configurada (ENERSIGHT_API_KEY)")
        if not x_api_key or not hmac.compare_digest(x_api_key.encode(), esperada.encode()):
            raise HTTPException(401, "Clau d'API absent o incorrecta", headers={"WWW-Authenticate": "X-API-Key"})

    @app.exception_handler(ErrorPeticio)
    def _err_peticio(_, exc):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(NoTrobat)
    def _err_no_trobat(_, exc):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(SenseDades)
    def _err_sense_dades(_, exc):
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    protegit = [Depends(comprovar_clau)]
    app.include_router(router(sources), dependencies=protegit)

    @app.get("/salut", tags=["servei"])
    def salut():
        return servei.salut()

    @app.get("/edificis", tags=["edificis"], dependencies=protegit)
    def edificis():
        return servei.edificis()

    @app.get("/edificis/{building_id}/prediccions", tags=["edificis"], dependencies=protegit)
    def prediccions(building_id: str,
                    inici: str | None = Query(None, description="AAAA-MM-DD"),
                    fi: str | None = Query(None, description="AAAA-MM-DD (inclòs)"),
                    model: str | None = Query(None, description="Per defecte, el model seleccionat")):
        return servei.prediccions(building_id, inici, fi, model)

    @app.get("/edificis/{building_id}/alertes", tags=["edificis"], dependencies=protegit)
    def alertes(building_id: str, gravetat: str | None = Query(None, description="atencio | critica"),
                explicar: bool = Query(False, description="Afegeix SHAP i indicadors de revisió de Helsinki")):
        return servei.alertes(building_id, gravetat, explicar)

    @app.get("/edificis/{building_id}/explicacio", tags=["edificis"], dependencies=protegit)
    def explicacio(building_id: str, hora: str = Query(description="Hora local de Helsinki, AAAA-MM-DDTHH:00")):
        return servei.explicacio(building_id, hora)

    @app.get("/models/resum", tags=["models"], dependencies=protegit)
    def resum_models():
        return servei.resum_models()

    return app


# Instància que fa servir uvicorn. Només llegeix config.yaml: les dades es carreguen
# a la primera petició, de manera que importar el mòdul no fa cap feina pesada.
app = crear_app()
