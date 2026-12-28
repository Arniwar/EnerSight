# EnerSight 1.3 en desarrollo · Aportación de las variables

## Qué se compara

¿Cuánto error añade retirar información disponible para cada edificio? Se vuelven
a entrenar los modelos seleccionados en v1.2.0, XGBoost en Helsinki y Ridge en
BDG2. La demo se reserva para pruebas funcionales. Se mantienen los periodos,
la semilla, los hiperparámetros y las horas con datos válidos del modelo completo.
Cada predicción de referencia debe coincidir con la guardada en Docker, con
tolerancia absoluta de 0,00000001 kWh. Un cambio de objetivo, hora o predicción
de referencia interrumpe el experimento.

| Grupo | Variables retiradas conjuntamente |
|---|---|
| Calendario (12) | Hora, día semanal, fin de semana, festivo, laborable, mes y seis componentes cíclicas |
| Meteorología (7) | Temperatura, humedad, radiación, precipitación, grados de refrigeración y calefacción y temperatura media de 24 horas |
| Historial (2) | Mediana de la misma hora de las cuatro semanas anteriores y media móvil de 28 días con una semana de retardo |

En las últimas ocho semanas anteriores a la prueba se comparan cuatro variantes
(completo y tres grupos retirados). En prueba se añaden 21 variantes, cada una
sin una sola variable. Son 29 ajustes por edificio. La referencia que repite el
consumo de la semana anterior es un predictor independiente y queda fuera de
las 21 variables. Los modelos y las alertas de v1.2.0 se mantienen intactos.

## Lectura de resultados

Para cada edificio se resta el error del modelo completo al del modelo sin
la variable. Un valor positivo indica que retirarla empeoró el resultado.
El resumen muestra la mediana de esas diferencias en puntos porcentuales.
Puede diferir de restar dos medianas porque cada variante puede cambiar el
orden de los edificios. Cada edificio pesa lo mismo.

Las variables relacionadas pueden sustituirse. La importancia de un grupo
no se obtiene sumando las individuales. En XGBoost, quitar columnas también
altera el muestreo de variables. Las diferencias pequeñas requieren más
semillas y ventanas temporales. El periodo de prueba de v1.2.0 ya ha sido
examinado, así que estos resultados son exploratorios. Para elegir cambios
en v1.3 se utilizará validación temporal independiente de esta clasificación.

## Resultados en Docker

Se evaluaron 284.392 observaciones de prueba de Helsinki y 64.072 de BDG2
en cada variante. En la tabla, los cambios están calculados por edificio.

| Fuente y grupo retirado | CV(RMSE) mediano | Cambio mediano de CV(RMSE) | Cambio mediano de WAPE | Edificios que empeoran en CV(RMSE) |
|---|---:|---:|---:|---:|
| Helsinki completo | 18,04 % | — | — | — |
| Calendario | 26,71 % | +6,39 pp | +3,96 pp | 39/40 |
| Historial | 23,88 % | +4,38 pp | +4,49 pp | 38/40 |
| Meteorología | 18,77 % | +0,59 pp | +0,40 pp | 30/40 |
| BDG2 completo | 17,23 % | — | — | — |
| Calendario | 18,47 % | +0,73 pp | +0,08 pp | 25/30 |
| Historial | 22,55 % | +4,04 pp | +4,20 pp | 30/30 |
| Meteorología | 17,40 % | +0,08 pp | +0,05 pp | 18/30 |

En Helsinki el calendario tiene más peso en CV(RMSE) y el historial en
WAPE. Los mismos grupos lideran sus respectivas métricas en validación.
El historial encabeza ambas en BDG2. Cambian los modelos, los periodos y
los edificios entre muestras, por lo que la diferencia no se puede atribuir
solo al clima o al país.

La mayor contribución individual en ambas muestras es la mediana de la misma
hora de las cuatro semanas previas. Retirarla aumenta el CV(RMSE) en 40/40
edificios de Helsinki (+2,60 pp de mediana) y 28/30 de BDG2 (+2,02 pp).
Los CSV de [Helsinki](contribucion_helsinki.csv) y [BDG2](contribucion_bdg2.csv)
recogen los resultados completos.

### Contraste de la media móvil

Sin la media de 28 días, XGBoost mejora en 26 de 40 edificios de Helsinki
en 2026. El CV(RMSE) mediano pasa del 18,04 % al 17,31 %. La mediana de
las diferencias por edificio es −0,34 pp. Para contrastar la hipótesis se
hicieron 160 ajustes adicionales sobre los pliegues de calibración de 2025,
comparando con predicciones guardadas de v1.2.0 sobre las mismas horas.

| Trimestre 2025 | Horas | Cambio mediano de CV(RMSE) | Edificios que mejoran al retirar la media |
|---|---:|---:|---:|
| T1 | 84.600 | −0,53 pp | 23/40 |
| T2 | 87.000 | −0,14 pp | 24/40 |
| T3 | 88.296 | −0,39 pp | 25/40 |
| T4 | 68.232 | −0,72 pp | 27/40 |

Solo ocho edificios mejoran en los cuatro trimestres. La comprobación es
retrospectiva y usa una semilla. Antes de retirar la media conviene contrastar
varias semillas y comprobar el efecto sobre los errores de cada edificio y
la calibración de las alertas. No se ha modificado la selección de variables.

## Reproducir

En PowerShell, desde la raíz y con los resultados de v1.2.0 generados en
la misma imagen. La carpeta de entrada debe contener las subcarpetas
`bdg2` y `helsinki` con los informes, variables y predicciones.

```powershell
$datos = (Resolve-Path reports/fase2/qa/linux/data).Path
New-Item -ItemType Directory -Force reports/fase3 | Out-Null
docker run --rm --network none --cpus=8 --memory=6g -e OPENBLAS_NUM_THREADS=1 -e OMP_NUM_THREADS=1 -e MKL_NUM_THREADS=1 -v "${datos}:/datos:ro" -v "${PWD}/src:/app/src:ro" -v "${PWD}/scripts:/app/scripts:ro" -v "${PWD}/reports/fase3:/app/reports/fase3" enersight-fase2-qa:local python scripts/contribucion_variables.py --datos /datos --jobs 8
docker run --rm --network none --cpus=8 --memory=6g -e OPENBLAS_NUM_THREADS=1 -e OMP_NUM_THREADS=1 -e MKL_NUM_THREADS=1 -v "${datos}:/datos:ro" -v "${PWD}/src:/app/src:ro" -v "${PWD}/scripts:/app/scripts:ro" -v "${PWD}/reports/fase3:/app/reports/fase3" enersight-fase2-qa:local python scripts/contraste_media_28d.py --datos /datos
.\.venv\Scripts\python.exe scripts/informe_contribucion.py
```

Los CSV por edificio y la vista interactiva `contribucion.html` se generan
en `reports/fase3/`. El informe funciona sin conexión.
