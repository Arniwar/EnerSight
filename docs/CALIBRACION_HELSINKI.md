# Calibración de alertas de Helsinki

Los 40 edificios conservan las predicciones de XGBoost y la misma muestra de
enero a noviembre de 2026 del [control de calidad](CONTROL_HELSINKI.md).
Se ha cambiado la escala de los umbrales exclusivamente para Helsinki.

## Decisión y evaluación

La validación de ocho semanas deja entre 624 y 1.344 horas por edificio y
representa sobre todo el final de 2025. Para estimar el error en otras estaciones,
se ajustó cada modelo antes de cada trimestre de 2025 y se predijo el trimestre
siguiente sin entrenar con esas filas. Hay 328.128 residuos por método.
Se calcula la desviación estándar por edificio, modelo y tipo de día
(laborable o no) para el año y para la validación reciente. Son ventanas
solapadas, no muestras independientes.

La escala es la media geométrica de ambas desviaciones, limitada al intervalo
75–125 % de la reciente. Si falta la anual, se conserva la reciente.
La atención exige superar 3 veces esa escala durante 3 horas seguidas y
la crítica exige 4 veces durante 6 horas. Los huecos y cambios de signo
interrumpen el episodio. Los umbrales se recalculan en la etapa de alertas.
Este ajuste no equivale a una probabilidad de avería.

Se ensayaron 3/4, 3,5/4,5 y 4/5 con tres ventanas para XGBoost. Para julio
y octubre de 2025 se estimó la escala con residuos anteriores a cada corte,
usando ocho semanas, el año acumulado hasta el corte o la combinación.
Se evaluó el trimestre posterior. La prueba de sensibilidad modifica el
consumo real en ±50 % y ±75 % en bloques completos de 12 h sin recalcular
predicciones ni retardos. Se cuentan detecciones nuevas del mismo signo
dentro del bloque. El denominador excluye bloques ya detectados para esa
configuración y signo. Los porcentajes son diagnósticos sintéticos.

| Trimestre | Escala, 3/4 | Episodios sin inyección | Aviso ±50 % | Aviso ±75 % | Crítica ±75 % |
|---|---|---:|---:|---:|---:|
| T3 | Reciente | 294 | 65,73 % | 84,25 % | 54,53 % |
| T3 | Acumulada | 151 | 48,77 % | 73,25 % | 33,20 % |
| T3 | Mixta | 218 | 60,31 % | 81,48 % | 46,86 % |
| T4 | Reciente | 241 | 81,43 % | 93,50 % | 68,22 % |
| T4 | Acumulada | 138 | 71,06 % | 87,94 % | 48,29 % |
| T4 | Mixta | 186 | 79,28 % | 92,68 % | 60,54 % |

Se eligió la escala mixta para reducir la carga de revisión conservando
más sensibilidad que la acumulada o multiplicadores mayores. Se pierde
sensibilidad, particularmente para la clasificación crítica. La elección
es provisional. 2026 ya se había inspeccionado en la fase de diagnóstico.
No se usaron sus residuos para estimar la escala ni se dispone de etiquetas
de incidentes que permitan calcular precisión o falsos positivos reales.

## Revisión de 2026

| Indicador | Original | Calibrado |
|---|---:|---:|
| Atención | 1.299 | 940 |
| Crítica | 391 | 238 |
| Total | 1.690 | 1.178 |
| Horas en alerta | 13.026 | 8.879 |

Se cruzaron episodios del mismo edificio y signo que comparten al menos
una hora. De los originales, 610 pierden toda coincidencia, todos de atención.
De las 391 críticas, 228 mantienen alguna crítica y 163 solo coinciden con
atención. Hay 37 episodios nuevos sin solape. Otros se parten o se unen.
Mantener algún solape no garantiza conservar la duración ni la energía.

- De 366 episodios de tres horas desaparecen 248. En 603 casos hubo inicios
  del mismo signo en al menos cinco edificios el mismo día. Es un criterio de
  revisión, no una regla de supresión. Solo 21 incluyen horas interpoladas.
- Según el [calendario municipal](https://www.hel.fi/en/childhood-and-education/school-term-dates-and-holidays),
  del 12 al 16 de octubre hubo vacaciones de otoño. En 19 centros educativos
  comenzaron 42 episodios, 36 de consumo inferior. Conviene verificar los
  horarios de cada centro, que pueden diferir del calendario general.
- ED-037 concentra 156 bajadas de 158 avisos originales y conserva 140
  bajadas. Revisar cambios de uso o sesgo persistente antes de elevar más el umbral.
- ED-040 conserva el exceso crítico de 3.230,80 kWh en 91 h desde el 23 de
  noviembre. ED-026 pierde un aviso de 300,99 kWh en 6 h el 15 de enero.
  Ambos merecen contraste con ocupación, mantenimiento y contadores.

## Reproducción local

Con los modelos de Helsinki ya entrenados, desde la raíz del proyecto:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m enersight.pipeline --mode helsinki --etapa alertes
.\.venv\Scripts\python.exe scripts/calibrar_alertas_helsinki.py
.\.venv\Scripts\python.exe scripts/revisar_alertas_helsinki.py
```

La etapa sustituye las alertas generadas de Helsinki en SQLite y CSV.
Las escalas quedan en `data/helsinki/informes/llindars_helsinki.csv`.
Los scripts escriben `sensibilidad.csv` y `revision.csv` en
`reports/fase2/alertas/`. Se conservó una copia local previa al ajuste.
