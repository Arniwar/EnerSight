# EnerSight 2.0

**Building electricity analytics and anomaly detection**

[Español](README.md) · English  |  [Local demo](#local-demo) · [Architecture](#architecture) · [Project history and credits](docs/EVOLUTION_20.md)

EnerSight estimates how much electricity a building would typically have used given its consumption history, the calendar and observed weather. You can compare meter readings with hourly estimates and investigate which features shaped a prediction.

**Arnau Guerra i González** · [Version 2.0.0](https://github.com/Arniwar/EnerSight/tree/v2.0.0) · [Platform validation](docs/INTEGRACION_410.md)

**[Download the demo · 54 s · MP4 · Spanish captions, no audio](https://github.com/Arniwar/EnerSight/releases/download/v2.0.0/EnerSight-2.0-LinkedIn.mp4)**

[![Helsinki overview showing 40 buildings, actual and estimated hourly consumption and the highlighted ED-005 episode](docs/img/overview-en.png)](https://github.com/Arniwar/EnerSight/releases/download/v2.0.0/EnerSight-2.0-LinkedIn.mp4)

## An alert worth a closer look

On 16 February 2026, from 07:00 to 13:00 Helsinki time, ED-005 used **171.79 kWh**. The model expected **89.74 kWh**. What might explain the **82.05 kWh** gap over six hours?

Opening the episode reveals a SHAP contribution of −114.60 kWh from the school holiday feature. This was one of several contributions to the estimate. The first operational check would be to compare the school calendar with actual building activity. Establishing a cause or estimating savings would require additional evidence. [Episode analysis](docs/ALERTAS_36.md)

## My contributions

- **Data engineering.** I integrated 36 education buildings and four offices in Helsinki. Reconciling hourly and 15-minute readings with daily totals revealed 1,057 building-days where the hourly sum was twice the published total. I added a check that retains raw readings and excludes disputed days from feature calculations. [Data audit](docs/AUDITORIA_HELSINKI.md)
- **Machine learning.** I tested school holidays, operating hours and lagged consumption, tuned XGBoost with time-based validation and recalibrated alerts by building. On the same 284,392 Helsinki observations, median CV(RMSE) fell from **18.04% to 15.83%** between v1.2 and v1.3. [Experiments](docs/EXPERIMENTOS_32.md) · [Model tuning](docs/AJUSTE_34.md)
- **Platform engineering.** I extended FastAPI and built a React and TypeScript interface in English, Spanish and Catalan. I added comparisons per square metre, SHAP explanations, threshold simulations, error drift monitoring, data quality checks, browser tests and HTTPS deployment. [Comparison with the original project](docs/EVOLUTION_20.md)

## Results reproduced in Docker

| Source | Buildings | Evaluation period | Selected model | Median CV(RMSE) | Alerts |
|---|---:|---|---|---:|---:|
| Helsinki | 40 | Jan–Nov 2026 | XGBoost | 15.83% | 912 |
| BDG2 | 30 | Oct–Dec 2017 | Ridge | 17.23% | 256 |
| Synthetic demo | 6 | Oct–Dec 2017 | Random Forest | 13.15% | 12 |

CV(RMSE) divides root mean squared error by each building’s mean consumption. Lower values indicate smaller errors. The table shows the [v1.3 results](docs/INTEGRACION_37.md) served by the 2.0 platform. Each dataset covers different buildings and dates.

This is a retrospective analysis. I explored the 2026 evaluation period during development. Assessing future performance would require an independent period. Without labelled incidents, the false positive rate remains unknown.

## Architecture

The Python pipeline processes each source separately and stores the results. The web client queries FastAPI without retraining models. Nginx serves React over HTTPS and keeps the original Streamlit dashboard available.

<p align="center"><img src="docs/img/architecture-en.png" width="660" alt="Meter, weather and calendar data flow through Python into SQLite and Parquet. FastAPI and Streamlit serve results through Nginx to web and API clients."></p>

¹ SHAP explanations are available for XGBoost in Helsinki. [Editable diagram](docs/architecture-en.mmd) · [API v2](docs/API_43.md) · [Integration tests](docs/INTEGRACION_410.md)

## Local demo

Run these commands from the repository root on Linux with Bash, OpenSSL and Docker Compose. The first build requires internet access. The setup script prompts for a password and generates a local self-signed certificate.

```bash
bash scripts/preparar_seguretat.sh localhost
export ENERSIGHT_MODE=demo
docker compose build
docker compose run --rm pipeline
docker compose up -d --wait
```

Open [EnerSight](https://localhost/) with username `gestor` and your chosen password. Select English in the header. Under **Anomalies**, choose ED-001 and inspect the night of 17–18 October 2017. The demo contains two known episodes per building. The screenshot above uses real Helsinki data.

To process real data, set `ENERSIGHT_MODE` to `helsinki` or `bdg2`, repeat the final two commands and reload the page. Building IDs are unique only within a source. Stop the services with `docker compose down`.

<details>
<summary>Windows alternative with PowerShell, Python 3.11 and Node 24</summary>

From the root of a fresh checkout, run the following commands. Skip environment creation if you already have a compatible virtual environment.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-ci.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m enersight.pipeline --mode demo
.\.venv\Scripts\python.exe scripts/preview_44.py --config config.yaml
```

Open the [local preview](http://127.0.0.1:8544/). The preview server listens on the loopback interface only. Press Ctrl+C to stop it.

</details>

[Web guide](frontend/README.md) · [Streamlit](https://localhost/legacy/) · [Interactive API docs](https://localhost/api/docs) · [CI checks](.github/workflows/proves.yml)

## Origins and data

EnerSight began as the DataMakers capstone for the AI and Big Data specialisation at Institut Obert de Catalunya. I was responsible for feature engineering, weather data, quality checks, exploratory analysis and testing. I continued development independently from v1.1 onwards. [Original credits](docs/AUTORIA.md) · [Contribution history](docs/EVOLUTION_20.md)

- [City of Helsinki](https://avoindata.suomi.fi/data/sv/dataset/helsingin-kaupungin-palvelukiinteistojen-energiankulutustietoja) via [Nuuka](https://helsinki-openapi.nuuka.cloud/swagger) and [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Processing includes building selection, hourly aggregation, local time alignment and derived indicators.
- [Building Data Genome Project 2](https://doi.org/10.1038/s41597-020-00712-x), Miller et al. (2020). [Data and terms](https://github.com/buds-lab/building-data-genome-project-2) · [NASA POWER](https://power.larc.nasa.gov/).
