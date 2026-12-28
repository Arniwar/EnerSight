# EnerSight 1.3 · Bloque 3.3 · Simplificación y errores de Helsinki

## Protocolo

Se conservan los cortes, filas, hiperparámetros y semillas del
[bloque 3.2](EXPERIMENTOS_32.md). La referencia estable es XGBoost de v1.2.0
con 21 variables. El conjunto de 3.2 emplea 26 en enseñanza y 25 en oficinas.
Se retiran sucesivamente los dos indicadores horarios, la tendencia y el
retardo de 14 días. Se mantiene la mediana de la misma hora de las cuatro
semanas anteriores. Las oficinas nunca reciben la variable de vacaciones.

Los cuatro edificios se seleccionan por cambio mediano positivo de CV(RMSE)
frente a v1.2.0, comparando cada semilla con su pareja. Se reentrenan variantes
adicionales para ellos. Los cambios de columnas pueden afectar tanto a la
información disponible como al muestreo de variables de XGBoost.

## Resultados de enero a noviembre de 2026

Cada variante se evalúa sobre las mismas 284.392 observaciones. Se toma la
mediana de las cinco semillas de cada edificio y después la mediana de los
40 edificios. El recuento de mejoras usa la mediana de diferencias emparejadas.

| Variante | Variables (oficinas / educación) | CV(RMSE) | WAPE |
|---|---:|---:|---:|
| v1.2.0 | 21 / 21 | 18,00 % | 11,58 % |
| Conjunto del bloque 3.2 | 25 / 26 | 16,03 % | 9,99 % |
| Sin horarios | 23 / 24 | 16,20 % | 10,08 % |
| Sin horarios ni tendencia | 22 / 23 | 16,22 % | 10,00 % |
| Sin horarios, tendencia ni retardo de 14 días | 21 / 22 | 16,23 % | 10,00 % |
| Sin horarios y con respaldo | 23 / 24 | 16,09 % | 10,05 % |
| Sin retardo de 14 días y con respaldo | 24 / 25 | 16,16 % | 9,93 % |
| Conjunto con respaldo | 25 / 26 | **15,95 %** | **9,92 %** |

El respaldo cubre 4.142 huecos de la lectura semanal. En el conjunto mejora
el CV de 37 de 40 edificios frente al bloque 3.2, con un cambio mediano
emparejado de −0,019 puntos. El efecto típico es pequeño. La mediana global
de cada semilla queda entre el 15,89 % y el 15,99 %. En los cuatro cortes
de 2025 el CV global del conjunto con respaldo cambia menos de 0,03 puntos
respecto al conjunto sin respaldo. Se recomienda conservar las variables
para la validación posterior y evaluar la regla de respaldo fuera de muestra.

[Resumen de los cinco periodos](simplificacion_33.csv) ·
[Comparaciones de los cuatro casos](excepciones_33.csv)

## ED-018

En 168 de 7.345 horas válidas falta la lectura de la misma hora siete días
antes. El CV(RMSE) mediano en esas horas es 159,38 % con el conjunto frente
al 16,35 % de la referencia. En las otras 7.177 horas el conjunto mejora del
25,80 % al 22,12 %. Los dos grupos tienen medias de consumo distintas.

El 23 de abril y el 11 de noviembre de 2026 se descartaron las 24 lecturas
por discrepancia en el control diario. Una semana después, el 30 de abril y
el 18 de noviembre, XGBoost sobreestimó el consumo en varias horas. Como
diagnóstico, si se excluyeran solo esos dos últimos días, la comparación
anual pasaría de 25,74 % a 22,16 % a favor del conjunto. Se conservan ambos
días en todos los resultados principales.

En entrenamiento hay precedentes atípicos. El 5 de febrero de 2025 a las
11 h se registraron 488,35 kWh sin lectura a siete días. Es plausible que
el modelo asocie algunos huecos con consumos altos. No se ha establecido la
causa física de esas lecturas ni el peso causal de ese ejemplo de entrenamiento.

Para comprobar la sensibilidad se mantiene el modelo ajustado y se cambia
únicamente el valor de entrada de `lag7` cuando falta, usando
`consum_hora_setmana_4s`. La mediana utiliza exclusivamente información
disponible con al menos siete días de retraso. La tabla de lecturas se conserva
intacta. El programa comprueba que las predicciones sin huecos sean idénticas.

El 18 de noviembre de 2026 a las 11 h se midieron 79,606 kWh. La predicción
media de cinco semillas bajó de 225,05 a 88,11 kWh. El CV(RMSE) anual mediano
de ED-018 bajó del 30,75 % al 22,05 % y mejoró en las cinco semillas.
En las 168 horas afectadas quedó en el 18,47 %, todavía por encima del
16,35 % de v1.2.0 en ese tramo.

## Los otros tres casos

- **ED-010**. Empeora en tres semillas de cinco. El mayor exceso de error
  cuadrático se concentra en abril y se compensa parcialmente en febrero y
  verano. El 6 de mayo a las 11 h se midieron 51,9 kWh y el conjunto estimó
  118,7 de media. Restaurar la media de 28 días reduce el CV del 22,63 % al
  21,81 %. La diferencia frente a la base es sensible al azar del ajuste.
- **ED-024**. Empeora en cuatro semillas. El mayor deterioro mensual ocurre
  en febrero, con subestimaciones durante el receso escolar. El día 19 a las
  11 h se midieron 145,7 kWh frente a 72,8 estimados. Julio compensa parte del
  daño. Retirar solo la tendencia baja el CV del 20,00 % al 18,97 % y recuperar
  la media de 28 días lo deja en 18,43 % en un ensayo separado.
- **ED-031**. Es una oficina. Empeora en las cinco semillas y el 96 % del
  aumento neto del error cuadrático corresponde a horas con lectura a siete
  días. Las pérdidas se concentran en marzo y abril, con sobreestimaciones
  también en julio. Restaurar la media de 28 días reduce el CV del 11,78 %
  al 10,79 %. Las vacaciones escolares no intervienen en este edificio.

Son resultados exploratorios. Se eligieron los casos tras observar 2026. La
selección de una variante específica por edificio requerirá validación temporal
independiente para evitar sobreajustar la decisión a estos mismos resultados.

## Reproducir

Se necesitan la imagen de validación local y los CSV de detalle del bloque
3.2. Ejecutar en PowerShell desde la raíz del proyecto. Los ficheros de
resultados quedan en `reports/fase3/bloque33`. Abrir `horas.html` para
explorar los diez días de mayor deterioro por edificio. El orden se obtiene
sumando los errores cuadrados horarios de cada día y promediando entre
semillas la diferencia frente a v1.2.0. Las curvas muestran predicciones
medias, mientras que las métricas se calculan antes de agregar las semillas.

```powershell
$datos = (Resolve-Path reports/fase2/qa/linux/data).Path
$opciones = @('run','--rm','--network','none','--cpus=8','--memory=6g',
    '-e','OPENBLAS_NUM_THREADS=1','-e','OMP_NUM_THREADS=1','-e','MKL_NUM_THREADS=1',
    '-v',"${datos}:/datos:ro",'-v',"${PWD}/src:/app/src:ro",
    '-v',"${PWD}/scripts:/app/scripts:ro",'-v',"${PWD}/reports/fase3:/app/reports/fase3",
    'enersight-fase2-qa:local','python')
docker @opciones scripts/experimentos_33.py --datos /datos
docker @opciones scripts/respaldo_33.py --datos /datos --jobs 4
docker @opciones scripts/respaldo_33.py --datos /datos --contraste
.\.venv\Scripts\python.exe -W error scripts/informe_33.py
.\.venv\Scripts\python.exe -W error scripts/horas_33.py
```
