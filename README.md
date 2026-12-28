# EnerSight 2.0

**Análisis del consumo eléctrico y detección de anomalías en edificios**

Español · [English](README.en.md)  |  [Demo](#demo-local) · [Arquitectura](#arquitectura) · [Evolución y autoría](docs/EVOLUCION_20.md)

EnerSight estima el consumo eléctrico habitual de un edificio a partir de las condiciones meteorológicas observadas, el calendario y su historial. Permite comparar el consumo real con el estimado hora a hora y examinar qué variables influyeron en la predicción.

**Arnau Guerra i González** · [Versión 2.0.0](https://github.com/Arniwar/EnerSight/tree/v2.0.0) · [Validación de la plataforma](docs/INTEGRACION_410.md)

**[Descargar vídeo de presentación · 54 s · MP4 · Sin sonido](https://github.com/Arniwar/EnerSight/releases/download/v2.0.0/EnerSight-2.0-LinkedIn.mp4)**

[![Resumen de Helsinki con 40 edificios, consumo horario real y estimado, y el episodio destacado de ED-005](docs/img/overview-es.png)](https://github.com/Arniwar/EnerSight/releases/download/v2.0.0/EnerSight-2.0-LinkedIn.mp4)

## Una alerta que merece una segunda mirada

El 16 de febrero de 2026, entre las 07:00 y las 13:00 de Helsinki, ED-005 consumió **171,79 kWh**. El modelo esperaba **89,74 kWh**. ¿Por qué una diferencia de **82,05 kWh** en seis horas?

La explicación SHAP atribuye a la variable de vacaciones escolares una contribución de −114,60 kWh al cálculo de la estimación. Lo primero que comprobaría es si el centro tuvo actividad durante esas vacaciones. Hace falta información operativa para determinar la causa o estimar un ahorro. [Análisis del episodio](docs/ALERTAS_36.md)

## Mi aportación

- **Ingeniería de datos.** Incorporé 36 centros educativos y 4 oficinas de Helsinki. Al reconciliar lecturas horarias y de 15 minutos con los totales diarios, detecté 1.057 casos en los que la suma horaria duplicaba el total publicado. Añadí un control que conserva el dato bruto y excluye los días dudosos del cálculo de variables. [Auditoría](docs/AUDITORIA_HELSINKI.md)
- **Modelado.** Evalué el calendario escolar, los horarios y el consumo de semanas anteriores. Ajusté XGBoost con validación temporal y recalibré las alertas por edificio. Sobre las mismas 284.392 observaciones de Helsinki, el CV(RMSE) mediano pasó del **18,04 % al 15,83 %** entre v1.2 y v1.3. [Experimentos](docs/EXPERIMENTOS_32.md) · [Ajuste](docs/AJUSTE_34.md)
- **Plataforma.** Amplié FastAPI y desarrollé una interfaz en React y TypeScript en español, inglés y catalán. Integré comparativas por m², explicaciones SHAP, simulación de umbrales, deriva del error y controles de calidad. Añadí pruebas de navegador y despliegue por HTTPS. [Comparativa con la versión original](docs/EVOLUCION_20.md)

## Resultados reproducidos en Docker

| Fuente | Edificios | Periodo evaluado | Modelo seleccionado | CV(RMSE) mediano | Alertas |
|---|---:|---|---|---:|---:|
| Helsinki | 40 | Ene–nov 2026 | XGBoost | 15,83 % | 912 |
| BDG2 | 30 | Oct–dic 2017 | Ridge | 17,23 % | 256 |
| Demo sintética | 6 | Oct–dic 2017 | Random Forest | 13,15 % | 12 |

El CV(RMSE) divide la raíz del error cuadrático medio por el consumo medio de cada edificio. Un valor menor indica menos error. La tabla resume los resultados de [v1.3](docs/INTEGRACION_37.md) que consulta la plataforma 2.0. Las fuentes tienen edificios y periodos diferentes.

El análisis es retrospectivo. Exploré el periodo de 2026 durante los experimentos. Para medir el rendimiento futuro haría falta otro periodo independiente. Sin incidencias etiquetadas, queda por determinar cuántas alertas fueron falsos positivos.

## Arquitectura

El pipeline de Python procesa cada fuente por separado y guarda los resultados de cada ejecución. La web consulta esos resultados mediante FastAPI sin volver a entrenar los modelos. Nginx sirve React por HTTPS y mantiene disponible el panel Streamlit.

<p align="center"><img src="docs/img/architecture-es.png" width="660" alt="Flujo de datos desde los contadores, la meteorología y el calendario hasta SQLite y Parquet, FastAPI, Streamlit y el cliente React a través de Nginx"></p>

¹ Las explicaciones SHAP están disponibles para XGBoost en Helsinki. [Diagrama editable](docs/architecture-es.mmd) · [API v2](docs/API_43.md) · [Pruebas de integración](docs/INTEGRACION_410.md)

## Demo local

Desde la raíz del repositorio en Linux, con Bash, OpenSSL y Docker Compose. La primera compilación requiere conexión. El script solicita una contraseña y genera un certificado local autofirmado.

```bash
bash scripts/preparar_seguretat.sh localhost
export ENERSIGHT_MODE=demo
docker compose build
docker compose run --rm pipeline
docker compose up -d --wait
```

Abre [EnerSight](https://localhost/) con el usuario `gestor` y la contraseña elegida. En **Anomalías**, selecciona ED-001 y revisa la noche del 17 al 18 de octubre de 2017. La demo incluye dos episodios conocidos por edificio. La captura superior corresponde a los datos reales de Helsinki.

Para procesar datos reales, cambia `ENERSIGHT_MODE` a `helsinki` o `bdg2`, repite las dos últimas órdenes y vuelve a cargar la página. Cada fuente tiene su propio inventario. Los códigos de edificio solo son únicos dentro de cada fuente. Usa `docker compose down` para detener los servicios.

<details>
<summary>Alternativa en Windows con PowerShell, Python 3.11 y Node 24</summary>

En una copia nueva, desde la raíz del proyecto, ejecuta las siguientes órdenes. Si ya tienes un entorno preparado, puedes omitir su creación.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-ci.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m enersight.pipeline --mode demo
.\.venv\Scripts\python.exe scripts/preview_44.py --config config.yaml
```

Abre [la vista previa local](http://127.0.0.1:8544/). Esta opción utiliza un servidor de desarrollo limitado a tu equipo. Detén el proceso con Ctrl+C.

</details>

[Guía de la web](frontend/README.md) · [Streamlit](https://localhost/legacy/) · [Documentación interactiva](https://localhost/api/docs) · [Pruebas de CI](.github/workflows/proves.yml)

## Origen y datos

EnerSight nació en el proyecto final de especialización en IA y Big Data del IOC con DataMakers. Mi responsabilidad inicial fue la ingeniería de variables, la meteorología, la calidad, el análisis exploratorio y las pruebas. A partir de v1.1 continué el desarrollo de forma individual. [Créditos originales](docs/AUTORIA.md) · [Historial de aportaciones](docs/EVOLUCION_20.md)

- [Ciudad de Helsinki](https://avoindata.suomi.fi/data/sv/dataset/helsingin-kaupungin-palvelukiinteistojen-energiankulutustietoja) vía [Nuuka](https://helsinki-openapi.nuuka.cloud/swagger) y [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Selección de edificios, agregación horaria, ajuste a hora local e indicadores derivados.
- [Building Data Genome Project 2](https://doi.org/10.1038/s41597-020-00712-x), Miller et al. (2020). [Datos y condiciones](https://github.com/buds-lab/building-data-genome-project-2) · [NASA POWER](https://power.larc.nasa.gov/).
