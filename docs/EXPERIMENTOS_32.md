# EnerSight 1.3 · Bloque 3.2 · Helsinki

## Diseño

Partimos del [análisis de contribución](CONTRIBUCION_VARIABLES.md) y mantenemos
XGBoost con los parámetros de v1.2.0. Cada variante individual modifica un solo
grupo frente a las 21 variables originales. El ensayo conjunto aplica los cuatro
cambios a la vez. Las mejoras individuales pueden solaparse.

1. **Sin media de 28 días**. Eliminamos `consum_mitja_28d`. Se mantiene la
   mediana de la misma hora y día de semana de las cuatro semanas anteriores.
2. **Vacaciones escolares**. Marcamos los recesos de la enseñanza básica en
   finés según el Ayuntamiento de Helsinki para
   [2023/24](https://paatokset.hel.fi/fi/asia/hel-2022-011504),
   [2024/25](https://paatokset.hel.fi/fi/asia/hel-2023-012659),
   [2025/26](https://paatokset.hel.fi/fi/asia/hel-2024-013102) y
   [2026/27](https://paatokset.hel.fi/fi/asia/hel-2025-015947).
   El verano abarca desde el día siguiente al cierre hasta la víspera del
   inicio de clases. Es una aproximación para 36 centros educativos de usos
   diversos. Las cuatro oficinas reutilizan la predicción de referencia en
   este ensayo individual.
3. **Horario estimado**. En días laborables marcamos la preparación de 06 a
   08 h y la actividad de 08 a 16 h en educación o de 08 a 18 h en oficinas
   (fin excluido). Son hipótesis independientes del receso. La presencia
   real de personas se desconoce.
4. **Retardos y tendencia**. Se añade el consumo de la misma hora hace 7 y
   14 días. Se compara la media de la semana que acaba en t−168 h con la de
   los 21 días previos. Cada media exige al menos la mitad de sus lecturas.
   XGBoost gestiona los huecos en estas variables.

## Comparación temporal

Se usan exactamente las horas válidas del modelo original en todos los ensayos.
Se comprueban las marcas horarias, los consumos y las predicciones de referencia
con semilla 42 frente a los ficheros de v1.2.0 (tolerancia absoluta de 1e−8).

- En 2025 se reentrena antes de cada trimestre con todos los datos anteriores,
  semilla 42 y 328.128 observaciones de edificio y hora entre los cuatro cortes.
- En enero–noviembre de 2026 se entrena con 2024–2025 y se repite con semillas
  42, 17, 73, 101 y 2026. Esto mide la sensibilidad al azar del entrenamiento
  sobre las mismas horas. Las cinco repeticiones comparten el mismo periodo.
- Es una estimación histórica con meteorología observada y consumos que se
  actualizan a medida que transcurre el periodo, con al menos una semana de
  retraso. Ya se exploró 2026 en el bloque 3.1. Para estimar el rendimiento
  futuro de la variante seleccionada hará falta un periodo independiente.

El CV(RMSE) divide la raíz del error cuadrático medio por el consumo medio
y penaliza especialmente los fallos grandes. El WAPE divide la suma de errores
absolutos por el consumo total. Se expresan en porcentaje y cuanto menores, mejor.
Para cada edificio se calcula la mediana entre semillas y después la mediana entre
edificios. Los cambios se calculan primero frente a la referencia de la misma
semilla y edificio, por lo que su mediana puede diferir de restar dos medianas.

### Cambio típico del CV(RMSE) en 2025, en puntos porcentuales

| Variante | T1 | T2 | T3 | T4 |
|---|---:|---:|---:|---:|
| Sin media de 28 días | −0,53 | −0,14 | −0,39 | −0,72 |
| Vacaciones | −3,89 | −0,23 | −0,18 | −2,01 |
| Horario estimado | −0,10 | −0,20 | −0,47 | +0,05 |
| Retardos y tendencia | +0,87 | −0,42 | −0,46 | −0,37 |
| Conjunto | −3,80 | −0,90 | −2,29 | −2,04 |

Durante los recesos del T4 la variable de vacaciones mejoró 32 de 36 centros
(−15,12 puntos). Durante los del T3 mejoró 14 de 36 (+0,46 puntos). El calendario
escolar por sí solo no representa igual de bien todos los periodos del año.

### Enero–noviembre de 2026

Se evaluaron 284.392 observaciones por variante y semilla. Los dos periodos
suman 2.124 ajustes de XGBoost. [Resumen por periodo y tramo](experimentos_32.csv).

| Variante | CV(RMSE) | WAPE | Cambio típico de CV en puntos | Edificios que mejoran |
|---|---:|---:|---:|---:|
| Referencia | 18,00 % | 11,58 % | — | — |
| Sin media de 28 días | 17,30 % | 11,05 % | −0,42 | 26/40 |
| Vacaciones | 17,26 % | 11,15 % | −0,74 | 31/40 (4 oficinas sin cambio) |
| Horario estimado | 17,92 % | 11,66 % | 0,00 | 20/40 |
| Retardos y tendencia | 17,30 % | 10,09 % | −0,51 | 29/40 |
| Conjunto | 16,03 % | 9,99 % | −1,96 | 36/40 |

Con la semilla 42 se reproduce el 18,04 % del bloque 3.1 y el conjunto da
16,11 %. En las cinco semillas la mediana de los cambios por edificio va de
−2,03 a −1,75 puntos para el conjunto. Mejoran 34 edificios en las cinco
repeticiones. En educación el cambio típico es −2,05 puntos y en las cuatro
oficinas es −0,26. Durante los recesos mejoran 35/36 centros con el conjunto
(24,51 % a 18,31 % de CV). Fuera de ellos mejoran 30/36 (16,50 % a 15,71 %).

En ED-037 la combinación reduce el error en 14,00 puntos. ED-018 y ED-031
empeoran en todas las semillas (+5,04 y +0,49 puntos de cambio mediano).
En ED-018 los retardos por separado empeoran 5,10 puntos y el calendario
escolar mejora 1,67. Conviene revisar sus series y los errores por hora antes
de sacar conclusiones sobre la causa.

El horario aproximado aporta poco por separado y su efecto cambia de signo
según la semilla. El siguiente contraste debería retirar solo ese grupo del
conjunto para medir su aporte adicional, revisar los casos adversos y volver
a validar modelos y umbrales de alerta antes de modificar el flujo estable.

## Reproducción local

Desde PowerShell con la imagen y los datos procesados de v1.2.0 de Helsinki.
El informe interactivo queda en `reports/fase3/bloque32/experimentos.html`
junto a los CSV de detalle por semilla y edificio.

```powershell
$datos = (Resolve-Path reports/fase2/qa/linux/data).Path
New-Item -ItemType Directory -Force reports/fase3 | Out-Null
docker run --rm --network none --cpus=8 --memory=6g -e OPENBLAS_NUM_THREADS=1 -e OMP_NUM_THREADS=1 -e MKL_NUM_THREADS=1 -v "${datos}:/datos:ro" -v "${PWD}/src:/app/src:ro" -v "${PWD}/scripts:/app/scripts:ro" -v "${PWD}/reports/fase3:/app/reports/fase3" enersight-fase2-qa:local python scripts/experimentos_32.py --datos /datos
.\.venv\Scripts\python.exe -W error scripts/informe_32.py
```
