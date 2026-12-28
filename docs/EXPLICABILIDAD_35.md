# EnerSight 1.3 · Bloque 3.5 · Explicabilidad en Helsinki

Se explica el XGBoost común elegido en [validación temporal](AJUSTE_34.md),
con un ajuste por edificio y semilla 42. Se entrena con 2024–2025 y se explica
enero–noviembre de 2026 con meteorología observada. El CV(RMSE) mediano de
esta semilla es 15,83 %. El 15,80 % del bloque 3.4 agrega cinco semillas.

## Resultados

Para cada variable se calcula la media horaria del valor absoluto de SHAP
en kWh. Se divide por la suma de esas medias en el edificio. Los porcentajes
se promedian dando el mismo peso a cada edificio, con cero para vacaciones
en las oficinas. El historial representa el 51,22 %, el calendario y los
horarios el 41,13 % y la meteorología el 7,65 %.

| Variable | Peso medio | Edificios en los que ocupa el primer puesto |
|---|---:|---:|
| Mediana de la misma hora de las cuatro semanas previas | 29,15 % | 28 |
| Consumo a siete días con respaldo | 17,74 % | 7 |
| Horario de actividad estimado | 14,22 % | 4 |
| Vacaciones escolares | 7,66 % | 0 |
| Coseno de la hora | 4,41 % | 1 |

[Pesos individuales por edificio](importancia_35.csv). Estos pesos describen
el uso de las variables dentro del modelo. No miden causalidad, porcentaje
de energía ni pérdida de precisión si se elimina una variable. Las variables
correlacionadas pueden sustituirse al reentrenar. El horario puede tener peso
alto incluso cuando su mejora aislada en el bloque 3.2 era pequeña.

## ED-018 · 18 de noviembre de 2026, 11 h locales

| Componente | kWh |
|---|---:|
| Base de TreeSHAP | 24,846 |
| Historial | +38,703 |
| Calendario y horarios | +25,086 |
| Meteorología | −1,306 |
| Predicción | 87,329 |
| Lectura | 79,606 |

Las contribuciones por grupo de esta tabla conservan el signo. La mediana
histórica aporta +26,29 kWh, el horario de actividad +11,26 y el retardo
semanal +10,12. En este último se usó la mediana disponible de 82,428 kWh
por falta de lectura semanal. Dejando el hueco, el mismo modelo predice
189,13 kWh. Cambiar una entrada puede alterar varias decisiones de los árboles.
Esa diferencia entre predicciones responde a otra pregunta que el aporte SHAP
respecto al valor base.

## Controles y reproducción

Se usa TreeSHAP nativo de XGBoost con `pred_contribs=True`. El valor base y
los aportes reconstruyen la salida bruta en las 284.392 observaciones.
La discrepancia máxima es 0,001353 kWh redondeada al alza. En una hora el
límite inferior de cero modifica la salida y el visor muestra esa corrección
aparte. Se verifican cobertura, CV(RMSE) y WAPE frente a `bloque34/prueba.csv`
y la igualdad de las predicciones con y sin respaldo cuando hay lectura.

En PowerShell, con la imagen local y los datos procesados de Helsinki, ejecutar
desde la raíz del proyecto.

```powershell
$env:PYTHONPATH = "src"
docker run --rm --name enersight-shap35 --network none --cpus=8 --memory=6g -e OPENBLAS_NUM_THREADS=1 -e OMP_NUM_THREADS=1 -e MKL_NUM_THREADS=1 -v "${PWD}/reports/fase2/qa/linux/data:/datos:ro" -v "${PWD}/src:/app/src:ro" -v "${PWD}/scripts:/app/scripts:ro" -v "${PWD}/reports/fase3:/app/reports/fase3" enersight-fase2-qa:local python scripts/explicar_35.py --datos /datos
.\.venv\Scripts\python.exe -W error scripts/informe_35.py
```

Abrir `reports/fase3/bloque35/explicaciones.html` junto a los 40 archivos
locales `ED-*.js`. Los Parquet guardan los valores sin redondear para
auditoría. El visor funciona sin conexión.
