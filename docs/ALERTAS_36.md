# EnerSight 1.3 · Bloque 3.6 · Alertas de Helsinki

## Calibración

Se usan XGBoost común, semilla 42 y respaldo semanal de los bloques
[3.4](AJUSTE_34.md) y [3.5](EXPLICABILIDAD_35.md). Los 160 ajustes
trimestrales con entrenamiento anterior a cada corte generan 328.128 residuos
de 2025. Se comprueban las métricas por edificio y trimestre frente a 3.4.
El modelo se eligió con 2025 completo, por lo que estos cortes sirven para
calibrar y no constituyen una validación independiente de la selección.

Se prueban tres ventanas y cuatro parejas de multiplicadores en T3 y T4,
siempre con escalas calculadas antes de comenzar cada trimestre. En bloques
completos de 12 h se simulan cambios de ±50 % y ±75 % del consumo sin
modificar la predicción. Se cuentan detecciones nuevas del mismo signo,
excluyendo los casos ya detectados para cada configuración y signo.

Como criterio experimental se minimiza el total de episodios conservando
al menos el 95 % relativo de la sensibilidad de la regla mixta 3/4 en cada
trimestre, nivel y magnitud. Subir el aviso a 3,25 σ bajaría de 286 a 219
episodios, pero en T3 la detección de avisos al 50 % pasa del 68,22 % al
64,14 %, por debajo del criterio. [Resultados completos](calibracion_36.csv).

La regla seleccionada mantiene 3 σ durante 3 h para atención y 4 σ durante
6 h para crítica. Se exigen horas consecutivas del mismo signo. Se recalculan
80 escalas por edificio y tipo de día combinando las últimas ocho semanas
con el año mediante media geométrica limitada al 75–125 % de la reciente.
La mediana de las escalas pasa de 4,84 a 4,72 kWh.

## Enero–noviembre de 2026

Se emparejan 284.392 observaciones por edificio, fecha, consumo y tipo de día.
La referencia de [Docker](VALIDACION_FASE_2.md) conserva 1.184 episodios.
En Windows eran 1.178. Se compara con la misma referencia de Docker que en 3.4.

| Indicador | v1.2.0 | Candidata 3.6 |
|---|---:|---:|
| Atención | 932 | 700 |
| Crítica | 252 | 212 |
| Total | 1.184 | 912 |
| Horas de edificio en alerta | 9.055 | 7.618 |
| Excesos | 436 | 378 |
| Consumo inferior | 748 | 534 |

Se compara cualquier solape del mismo signo y edificio. Hay 524 episodios
anteriores sin coincidencia y 280 nuevos sin coincidencia previa. La relación
puede ser de varios a uno o de uno a varios. De 252 críticas anteriores,
130 se solapan con otra crítica, 76 solo con atención y 46 con ninguna.
De las 212 críticas actuales, 37 carecen de coincidencia previa.

En las 46 críticas sin solape se comprueba por separado si subsiste un aviso
del mismo signo dentro de su intervalo original. Con la predicción anterior
y escala nueva se conserva en las 46. Con predicción nueva y escala anterior
deja de darse en 42. Las otras cuatro requieren ambos cambios para desaparecer.
En las 46 baja el error absoluto medio, sin que eso descarte una incidencia.

## Revisión

No hay etiquetas de incidencias. Las siguientes señales se solapan y se
usan para priorizar la revisión. Ninguna elimina automáticamente alertas.

- 179 episodios no mantienen tres horas seguidas si se sube el aviso a
  3,25 σ. En 136 hubo inicios de igual signo en cinco o más edificios
  el mismo día. 21 cumplen ambas condiciones.
- 24 incluyen lecturas interpoladas, 27 usan respaldo semanal y 229 contienen
  horas de vacaciones escolares. El 30 de mayo hubo excesos en 13 centros
  educativos, cuatro críticos. Conviene verificar los horarios reales.
- ED-037 y ED-007 concentran 223 episodios. En 206 se consume menos de lo
  esperado. Revisar cambios persistentes de uso, horarios y medición.
- ED-005, 16 de febrero de 07 a 12 h inclusive, registra 171,79 kWh frente
  a 89,74 esperados. La variable de vacaciones contribuye con −114,60 kWh.
  Es una hipótesis de calendario a contrastar con actividad real.

Cada ficha suma las contribuciones SHAP horarias por grupo, el valor base y
la corrección por el límite de cero. Se verifica la reconstrucción del consumo
esperado. La variable de mayor aporte neto ya está incluida en su grupo.
El enlace al detalle abre la hora con mayor desviación absoluta en σ.
SHAP explica la predicción y no identifica la causa física del residuo.

## Reproducir

Desde PowerShell, con los resultados de 3.4 y 3.5 y la imagen local de QA.

```powershell
$env:PYTHONPATH = "src"
docker run --rm --name enersight-alertas36 --network none --cpus=8 --memory=6g -e OPENBLAS_NUM_THREADS=1 -e OMP_NUM_THREADS=1 -e MKL_NUM_THREADS=1 -v "${PWD}/reports/fase2/qa/linux/data:/datos:ro" -v "${PWD}/src:/app/src:ro" -v "${PWD}/scripts:/app/scripts:ro" -v "${PWD}/reports/fase3:/app/reports/fase3" enersight-fase2-qa:local python scripts/calibrar_36.py --datos /datos
.\.venv\Scripts\python.exe -W error scripts/alertas_36.py --datos reports/fase2/qa/linux/data
.\.venv\Scripts\python.exe -W error scripts/informe_35.py
.\.venv\Scripts\python.exe -W error scripts/informe_36.py
```

Abrir `reports/fase3/bloque36/alertas.html`. Conservar la carpeta vecina
`bloque35` para el detalle horario. Los CSV de episodios, solapes anteriores,
críticas perdidas y escalas quedan en `bloque36`. El flujo estable sigue intacto.
