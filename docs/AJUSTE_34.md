# EnerSight 1.3 · Bloque 3.4 · Validación temporal de Helsinki

## Qué decisión se evalúa

Cada edificio se entrena con su propia historia en todas las variantes.
Compartir modelo significa usar la misma familia e hiperparámetros para los
40 edificios. Personalizar permite cambiar esa elección entre edificios.

Se conservan las variables y el respaldo del [bloque 3.3](SIMPLIFICACION_33.md).
XGBoost trata los huecos de entrenamiento de forma nativa. Ridge y Random
Forest necesitan entradas completas y se imputan con la mediana aprendida
exclusivamente en cada entrenamiento. En predicción, si falta el consumo
de hace siete días, los tres reciben la mediana de la misma hora de las
cuatro semanas anteriores. Se evalúan las mismas horas válidas.

## Hiperparámetros

| XGBoost | Árboles | Profundidad máxima | Tasa | Peso mínimo de hijo | L2 |
|---|---:|---:|---:|---:|---:|
| xgb_33 | 400 | 6 | 0,05 | 1 | 1 |
| xgb_corto | 200 | 6 | 0,05 | 1 | 1 |
| xgb_suave | 400 | 4 | 0,05 | 1 | 1 |
| xgb_regular | 400 | 6 | 0,05 | 10 | 5 |
| xgb_profundo | 300 | 8 | 0,05 | 10 | 5 |
| xgb_lento | 600 | 5 | 0,03 | 5 | 3 |

Todos muestrean el 80 % de filas y columnas por árbol. Se usa Ridge con
estandarización y alfa 1, y Random Forest con 64 árboles, profundidad 12,
un mínimo de tres observaciones por hoja y la mitad de variables por división.
El ajuste se centra en XGBoost. Las demás familias se evalúan con una
configuración fija. La referencia estacional usa la semana anterior o, si
falta, el perfil de entrenamiento por día y hora. Se excluye de la selección.
Prophet queda fuera de esta comparación de cobertura completa. La configuración
general del proyecto limita su ejecución a diez edificios.

## Selección y comprobación

1. Para cada trimestre de 2025 se entrena con todos los registros válidos
   anteriores desde 2024. Las cuatro evaluaciones suman 328.128 horas de
   edificio. La semilla de selección es 42.
2. Se minimiza la media de las cuatro medianas trimestrales de CV(RMSE)
   por edificio. Se elige primero la configuración de XGBoost y después
   se compara con Ridge y Random Forest. Un trimestre equivale a un voto
   de igual peso con independencia del número de lecturas.
3. La estrategia por familia minimiza la media trimestral de cada edificio
   entre Ridge, Random Forest y el XGBoost elegido en común. La estrategia
   libre permite también cambiar sus hiperparámetros. La prudente solo cambia
   de familia si gana al menos 0,5 puntos de media y en el 75 % o más de cortes.
4. Se simulan decisiones para T3 y T4 de 2025 usando solo los trimestres
   previos disponibles. En enero–noviembre de 2026 se comprueban las decisiones
   fijadas con todo 2025, ajustando los modelos con 2024–2025. Hay 284.392
   horas por variante. Las semillas 17, 73, 101 y 2026 se añaden a la 42
   sin cambiar las decisiones. Para el resumen se toma la mediana por edificio
   entre semillas y a continuación la mediana entre edificios.

El análisis es histórico. La meteorología es observada y los retardos se
actualizan con al menos una semana de antigüedad. La estrategia de respaldo
se diseñó tras estudiar 2026. Aunque el selector no usa las métricas de 2026,
la generalización del proceso completo requiere otro periodo independiente.

## Validación de 2025

| Candidato | T1 | T2 | T3 | T4 | Media |
|---|---:|---:|---:|---:|---:|
| xgb_lento | 16,52 | 17,12 | 14,85 | 12,00 | 15,12 |
| xgb_regular | 16,34 | 17,20 | 14,90 | 12,08 | 15,13 |
| xgb_corto | 16,55 | 17,31 | 14,76 | 11,92 | 15,13 |
| Random Forest | 16,78 | 17,43 | 14,63 | 11,76 | 15,15 |
| xgb_suave | 16,81 | 16,89 | 14,95 | 12,09 | 15,19 |
| xgb_profundo | 16,49 | 17,46 | 15,09 | 11,99 | 15,26 |
| xgb_33 | 16,57 | 17,39 | 15,04 | 12,08 | 15,27 |
| Ridge | 21,38 | 21,40 | 20,33 | 17,75 | 20,21 |
| Estacional | 26,34 | 27,72 | 18,23 | 23,62 | 23,98 |

Todas las cifras son porcentajes de CV(RMSE). La diferencia entre los cuatro
primeros es inferior a 0,03 puntos. Random Forest gana los dos últimos
trimestres. La ventaja media de `xgb_lento` es pequeña y no demuestra
superioridad estadística.

La selección común hecha al terminar T2 y al terminar T3 elige en ambos casos
`xgb_regular`. En T3 la selección por familia pasa de 14,90 % a 14,81 %,
pero solo 9 de los 20 cambios benefician al edificio. En T4 pasa de 12,08 %
a 12,01 % y acierta en 15 de 19 cambios. La mediana por sí sola puede ocultar
que muchos edificios empeoran.

## Enero–noviembre de 2026

| Elección con 2025 | CV(RMSE) | WAPE | Mejoran / empeoran frente a la común |
|---|---:|---:|---:|
| Referencia 3.3 | 15,95 % | 9,92 % | 7 / 33 |
| Común, xgb_lento | 15,80 % | 10,00 % | — |
| Por familia | 15,97 % | 9,77 % | 10 / 11 |
| Libre | 15,96 % | 9,71 % | 17 / 17 |
| Prudente | 15,85 % | 10,00 % | 1 / 4 |

En cada una de las cinco semillas la mediana de CV(RMSE) de la elección
común es menor que la de 3.3 y que la de las estrategias por familia y libre.
El WAPE favorece a la libre en las cinco repeticiones. La selección por
familia mantiene XGBoost en 19 edificios, asigna Random Forest a 18 y Ridge
a tres. El percentil 90 del CV sube de 22,99 % a 23,83 % y la media baja
ligeramente del 16,66 % al 16,65 % frente a la común.

| Edificio | Común | Elección por familia | CV de la elección |
|---|---:|---|---:|
| ED-018 | 22,93 % | Random Forest | 18,83 % |
| ED-031 | 11,15 % | Ridge | 5,99 % |
| ED-007 | 20,98 % | Random Forest | 24,54 % |

En los tres ejemplos el sentido del cambio se mantiene en todas las semillas.
Se recomienda conservar la configuración común como candidata si se prioriza
el CV(RMSE) mediano. Conviene verificar los casos particulares sobre datos
posteriores antes de fijar excepciones. [Resultados por edificio](seleccion_34.csv).

Como contraste, con la semilla 42 el CV en 2026 es 24,80 % para la referencia
estacional, 20,59 % para Ridge, 15,99 % para Random Forest y 15,83 % para
el XGBoost elegido. El modelo de 200 árboles alcanza 15,70 % en esa repetición.
Elegirlo por ese resultado usaría el periodo de prueba para seleccionar.

## Reproducir

Se necesita el fichero `bloque33/contraste.csv` del bloque previo. En
PowerShell desde la raíz, con la imagen local de validación y los datos de
Helsinki ya procesados, ejecutar lo siguiente.

```powershell
$env:PYTHONPATH = "src"
$datos = (Resolve-Path reports/fase2/qa/linux/data).Path
$opciones = @('run','--rm','--network','none','--cpus=8','--memory=6g',
    '-e','OPENBLAS_NUM_THREADS=1','-e','OMP_NUM_THREADS=1','-e','MKL_NUM_THREADS=1',
    '-v',"${datos}:/datos:ro",'-v',"${PWD}/src:/app/src:ro",
    '-v',"${PWD}/scripts:/app/scripts:ro",'-v',"${PWD}/reports/fase3:/app/reports/fase3",
    'enersight-fase2-qa:local','python')
docker @opciones scripts/ajuste_34.py --datos /datos
.\.venv\Scripts\python.exe -W error scripts/seleccion_34.py
docker @opciones scripts/ajuste_34.py --datos /datos --confirmar
.\.venv\Scripts\python.exe -W error scripts/estabilidad_34.py
.\.venv\Scripts\python.exe -W error scripts/informe_34.py
```

Los resultados se generan en `reports/fase3/bloque34`. El informe
`seleccion.html` permite ordenar los edificios por beneficio o perjuicio.
Las diferencias se calculan primero por semilla y después se toma la mediana.
