# Control de calidad y reentrenamiento de Helsinki

Las 1.690 alertas de este informe son la referencia previa a la
[calibración de Helsinki](CALIBRACION_HELSINKI.md).

El pipeline de Helsinki contrasta cada edificio con el total diario de
[Nuuka](https://helsinki-openapi.nuuka.cloud/swagger/index.html) antes de la limpieza.
La fuente de energía es Helsingin kaupunkiympäristön toimiala, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Los dos servicios proceden del mismo proveedor. La concordancia comprueba coherencia interna.

| Estado por orden de prioridad | Días de edificio |
|---|---:|
| Cambio de hora local | 240 |
| Menos de 24 horas completas | 108 |
| Referencia ausente o inválida en día completo ordinario | 0 |
| Diferencia absoluta superior a 0,01 kWh | 1.697 |
| Conforme | 40.555 |

De los 1.716 días discrepantes completos de la [auditoría](AUDITORIA_HELSINKI.md),
19 también eran cambios de hora. Se excluyen todos los días de cambio de hora
porque la rejilla fija no representa fielmente los días de 23 o 25 horas.
Es una decisión conservadora que sacrifica horas potencialmente útiles.
Los originales se conservan en caché. Los días excluidos quedan vacíos, sin
dividir consumos ni sustituirlos por el total del día. Se impide interpolar esos bloques.
El resto sigue las reglas habituales. Las variables históricas se recalculan
sobre la serie filtrada. El estado diario y el total de Nuuka quedan fuera de
las variables predictivas. Esta verificación requiere el día cerrado.

## Resultados

Se mantuvieron la meteorología, las fechas, los algoritmos y los hiperparámetros
para aislar el control. Se conservaron 973.297 de 1.022.400 horas, incluidas 1.469
interpolaciones. Hay 34.632 horas de validación por método, entre 624 y 1.344
por edificio. La mediana de CV(RMSE) fue 12,974 % para XGBoost, 13,024 %
para la referencia y 13,526 % para Ridge. La selección heredada compara Ridge y XGBoost.

En prueba quedaron 284.392 predicciones por método de 320.640 horas posibles.
Se excluyeron 24.192 horas por control diario, 19 por limpieza posterior y
12.037 por historial insuficiente. Para la comparación emparejada se exigió
igual modelo, edificio, hora, partición y valor objetivo en ambas ejecuciones.

| Método | CV(RMSE) original completo | Anterior en 284.101 horas comunes | Nuevo en las mismas horas | Edificios que mejoran |
|---|---:|---:|---:|---:|
| Referencia semanal | 29,70 % | 25,32 % | 24,80 % | 17/40 |
| Ridge | 32,60 % | 25,36 % | 22,83 % | 35/40 |
| XGBoost | 30,33 % | 19,07 % | 18,34 % | 34/40 |

Las cifras son medianas por edificio. El WAPE emparejado de XGBoost pasó del
12,68 % al 11,67 %. Parte de la caída del error agregado procede de excluir horas
difíciles. Los días descartados siguen sin evaluación. En la nueva prueba completa
XGBoost supera a la referencia en 31 edificios y 37 cumplen los umbrales del proyecto.

Las alertas cambian de 425 con Ridge a 1.690 con XGBoost, 391 críticas. Al aplicar
la sigma anterior de XGBoost a las predicciones nuevas aparecen 178 alertas,
25 críticas. La mediana de sigma por edificio y tipo de día cae de 16,15 a
4,51 kWh para XGBoost. Hay que validar la sensibilidad en más ventanas estacionales
antes de interpretar episodios como incidencias reales.

## Reproducir

Con el entorno de [Helsinki](ADAPTADOR_HELSINKI.md), ejecutar desde la raíz.
El comparador necesita la copia local previa al control en
`reports/fase2/antes_control/processed/predictions.parquet`, excluida de Git.

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m enersight.pipeline --mode helsinki
.\.venv\Scripts\python.exe scripts/comparar_control_helsinki.py
```

La caché diaria está en `data/helsinki/raw/daily/`. Se reutilizan las respuestas
guardadas, sin actualización automática de fechas. Cada ejecución recalcula el
control en `data/helsinki/informes/control_diari.csv` y muestra los recuentos en
la pestaña de calidad. La comparación queda en `reports/fase2/comparacion_control.csv`.
