# EnerSight 1.3.0 · Integración y validación local

## Alcance

Esta versión conserva el flujo de BDG2 y la demo. El perfil de Helsinki
añade calendario escolar para centros educativos, horario de actividad,
preapertura, retardos a siete y catorce días y tendencia. La media de 28 días
se conserva para comprobar la misma cobertura de filas que en los experimentos,
pero se excluye de las entradas de Ridge y XGBoost. Las variables se calculan
en la rejilla horaria antes de descartar filas. Si falta la lectura a siete
días en predicción, se usa la mediana disponible de esa hora de las cuatro
semanas anteriores.

La [validación temporal](AJUSTE_34.md) fijó los hiperparámetros de XGBoost.
El pipeline mantiene la comparación de candidatos en las ocho semanas de
validación. Se seleccionó XGBoost en Helsinki. El cálculo de σ usa los
residuos trimestrales fuera de muestra de 2025 y sus últimas ocho semanas,
según la [calibración](ALERTAS_36.md). Para reproducir las mejoras se debe
ejecutar el flujo completo de Helsinki, no solo la etapa de alertas.

## Resultados en Docker

| Fuente | Modelo | Predicciones de validación y prueba, todos los candidatos | Mediana de CV(RMSE) en prueba | Alertas | Críticas |
|---|---|---:|---:|---:|---:|
| Helsinki | XGBoost | 957.072 | 15,83 % | 912 | 212 |
| BDG2 | Ridge | 450.421 | 17,23 % | 256 | 112 |
| Demo | Random Forest | 106.560 | 13,15 % | 12 | 12 |

El 15,83 % corresponde a la semilla 42 de la ejecución integrada. El 15,80 %
del bloque 3.4 resume cinco semillas. En Helsinki, el WAPE mediano es 10,02 %
y 39 de 40 edificios cumplen los límites horarios usados en el proyecto.
Los resultados son históricos y emplean meteorología observada. La reducción
de alertas no demuestra por sí sola una reducción de falsos positivos.

## Comprobaciones

- Los tres pipelines se ejecutaron con la imagen de dependencias de fase 2,
  código y configuración locales, cachés copiadas, sin red y con carpetas
  aisladas. Los datos originales se conservaron. Se usaron límites de 8 CPU
  para los datos reales y 4 para la demo. No se midió el rendimiento con
  las 2 CPU de la configuración ordinaria de Compose.
- Las predicciones y alertas de BDG2 y la demo coinciden exactamente con
  la referencia Docker de v1.2.0. Se detectaron las 12 anomalías inyectadas.
  Se mantienen los avisos de Prophet sobre el historial anual y las fuentes
  meteorológicas alternativas de BDG2.
- Las 284.392 predicciones de prueba de XGBoost, sus bases y aportes SHAP
  coinciden con 3.5. Se comprobaron los 912 episodios devueltos por la capa
  de servicio frente a 3.6, incluidos límites temporales, gravedad, signo,
  energía esperada, variable principal y señales de revisión.
- Pytest con avisos como errores en Windows y en el contenedor Linux dio
  169 pruebas superadas y 88,95 % de cobertura de ramas y líneas conjunta
  en los módulos medidos por CI (variables, API y deriva).
- Docker Compose con imagen reconstruida, puertos locales y credenciales
  temporales superó las comprobaciones de salud, redirección HTTP, acceso
  HTTPS y rechazo sin credenciales para las tres fuentes. Se consultaron
  edificios, modelos, predicciones y alertas. Se comprobó el detalle horario
  de ED-018 y el episodio de ED-005 en Helsinki, y el 404 de SHAP en las otras
  fuentes. Streamlit AppTest verificó cambio de fuente, modelo, hora y alerta.
  Estas comprobaciones son locales y no incluyen GitHub Actions.

## Repetir las verificaciones

Con los datos de las tres fuentes ya generados en las rutas de la configuración,
los resultados experimentales de 3.5 y 3.6 disponibles en `reports/fase3` y
Python 3.11 desde la raíz en PowerShell, usar las siguientes órdenes.

```powershell
$env:PYTHONPATH = "src"
$env:ENERSIGHT_CONFIG = (Resolve-Path reports/fase3/qa37/config.yaml).Path
.\.venv\Scripts\python.exe scripts/verificar_37.py --config $env:ENERSIGHT_CONFIG
.\.venv\Scripts\python.exe scripts/verificar_37.py --panel
.\.venv\Scripts\python.exe scripts/verificar_fuentes.py bdg2 reports/fase2/qa/linux/data/bdg2 reports/fase3/qa37/data/bdg2
.\.venv\Scripts\python.exe scripts/verificar_fuentes.py demo reports/fase2/qa/linux/data reports/fase3/qa37/data
.\.venv\Scripts\python.exe -m streamlit run src/enersight/dashboard/app.py --server.address 127.0.0.1 --server.port 8537
```

La carpeta de validación local se excluye de Git. Para trabajar con las
salidas ordinarias, abrir una terminal nueva sin `ENERSIGHT_CONFIG` y usar
las órdenes del [README](../README.md). En el panel elegir Helsinki y
XGBoost para acceder a las explicaciones. La [guía de la API](API_43.md)
detalla los parámetros y la autenticación.
