# =============================================================================
# EnerSight · Imatge única per als contenidors pipeline, tauler i API (v1.0)
# Responsable: Mario Pareja Nieto (tasca 3.5 · desplegament a la VM)
# =============================================================================
FROM python:3.11-slim

# Dependències del sistema mínimes (compilador per a Prophet/cmdstan i tzdata)
RUN apt-get update \
 && apt-get install -y --no-install-recommends build-essential tzdata curl \
 && rm -rf /var/lib/apt/lists/*

# Usuari sense privilegis: els contenidors no s'executen com a root (seguretat)
RUN useradd --create-home --uid 1000 enersight
WORKDIR /app

COPY requirements.txt constraints-py311.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt && python -m pip check
RUN install -d -o enersight -g enersight /app/reports /app/data /app/logs

COPY --chown=enersight:enersight config.yaml ./
COPY pytest.ini ./
COPY --chown=enersight:enersight src ./src
COPY --chown=enersight:enersight tests ./tests
COPY --chown=enersight:enersight scripts ./scripts

ENV PYTHONPATH=/app/src \
    PYTEST_ADDOPTS="-o cache_dir=/tmp/pytest-cache" \
    PYTHONUNBUFFERED=1 \
    ENERSIGHT_CONFIG=/app/config.yaml

USER enersight
# L'ordre concreta la defineix docker-compose.yml per a cada servei
CMD ["python", "-m", "enersight.pipeline"]
