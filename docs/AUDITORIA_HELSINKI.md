# Helsinki · Auditoría de intervalos y predicciones

Muestra de 40 edificios de enero de 2024 a noviembre de 2026. Fuente de consumo
[Helsingin kaupunkiympäristön toimiala](HELSINKI_SELECCION.md), mediante
[Nuuka](https://helsinki-openapi.nuuka.cloud/swagger/index.html). Comparación
antes de limpiar, sumar valores interpolados o entrenar. Una observación diaria
corresponde a un edificio y una fecha. Tolerancia absoluta de 0,01 kWh.

## Frecuencia y contraste diario

El 1 de mayo de 2026 a las 03:00 los 40 edificios pasan de horas a cuartos.
Hay 205.320 horas posteriores con cuatro lecturas, sin intervalos incompletos.
Antes hay otras 24 horas con cuartos en 103170991F el 15 de septiembre de 2024.
Ese día tiene una discrepancia de 6.957,868 kWh. Cada lectura expresa energía
en kWh. Promediar cuatro valores en lugar de sumarlos reduciría el total un 75 %.
El adaptador suma correctamente. Entre los 8.560 días desde mayo, 8.549 concuerdan.

De 42.600 días, 228 carecen de alguna marca en la rejilla de 24 horas.
Entre los 42.372 completos, 1.716 difieren del total diario. De ellos, 1.664
se concentran entre diciembre de 2025 y febrero de 2026, incluidos 1.057 con suma
exactamente doble (tolerancia de 0,000001 kWh). Los dos endpoints pertenecen
al mismo proveedor. No permiten identificar por sí solos cuál refleja el consumo
físico. Se repitieron consultas horarias individuales en 1022876343 el 23/12/2025,
103190151J el 05/02/2025 y 103170991F el 15/09/2024 con las mismas sumas.

## Reloj e intervalo

En cada cambio de primavera falta la marca de las 03:00 en los 40 edificios.
Son 120 de los 464 huecos, compatibles con el reloj civil de Helsinki.
En otoño hay una única hora 03. Su energía mediana relativa a la media de
las dos vecinas es 2,00, 1,99 y 1,24 en los tres años. No se pueden separar
de forma fiable las dos horas físicas. La rejilla regularizada sirve para modelizar
pero puede alterar totales diarios alrededor del cambio de hora.

Si las marcas indican inicio, la suma incluye la medianoche del propio día.
Si indican fin, se sustituye por la medianoche siguiente. Entre los 42.228
días completos comparables, concuerdan 40.513 con inicio y 888 con fin.
La evidencia favorece inicio y Europe/Helsinki. El esquema público no explicita
la zona. La comprobación de límites diarios no certifica el reloj de cada contador.

[Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api) proporciona
temperatura y humedad instantáneas, radiación media y precipitación acumulada
de la hora previa. Para representar 10–11 h retrospectivamente, el escenario
«intervalo» mantiene las instantáneas de las 10 y usa los agregados de las 11.
El desplazamiento se hace en UTC antes de convertir al reloj civil. No presupone
que se conozcan esos valores al emitir una predicción futura.

## Sensibilidad

Se reajustaron los modelos con idénticas particiones, edificios y filas.
CV(RMSE) mediano en %, menor es mejor. Validación de ocho semanas al cierre
de 2025 y prueba de enero a noviembre de 2026. Los resultados del panel se conservan.

| Modelo y meteorología | Validación | Prueba | WAPE de prueba |
|---|---:|---:|---:|
| Ridge actual | 44,934 | 32,600 | 19,236 |
| Ridge por intervalo | 44,988 | 32,631 | 19,233 |
| Ridge con clima de una hora antes | 44,974 | 32,640 | 19,249 |
| Ridge con clima de una hora después | 44,896 | 32,574 | 19,239 |
| Ridge con UTC+2 todo el año | 44,897 | 32,575 | 19,237 |
| XGBoost actual | 45,939 | 30,331 | 16,385 |
| XGBoost por intervalo | 45,907 | 30,098 | 16,379 |

Con el ajuste por intervalo mejoran 10 de 40 edificios con Ridge y 23 con XGBoost.
Con la alineación original, antes y después del cambio de frecuencia en 2026,
Ridge pasa de 35,97 a 25,02 y XGBoost de 38,06 a 18,33. Los periodos también
difieren en estación y calidad. La diferencia no identifica un efecto causal.

En prueba, los días completos discrepantes abarcan el 6,70 % de las horas
evaluadas y concentran el 24,42 % del error cuadrático total de Ridge y el
32,75 % del de XGBoost. En validación abarcan el 35,58 % de las horas y
concentran el 86,42 % y el 92,49 % respectivamente. Estas proporciones suman
errores cuadrados en kWh² y dan más peso a edificios grandes.

Al evaluar las mismas predicciones solo en días completos concordantes, el
CV(RMSE) mediano de prueba es 28,44 % para la referencia, 27,90 % para Ridge
y 24,24 % para XGBoost. Es un diagnóstico posterior con otra muestra. Los
retardos aún pueden contener datos discrepantes. No sustituye a la evaluación
original ni permite seleccionar el ganador con la prueba.

Antes de cerrar la fase, marcar discrepancias, auditar las horas de cambio
estacional y comprobar el efecto de excluir entradas dudosas del entrenamiento
y los retardos. Conservar los originales. Evitar dividir automáticamente por
dos o usar el total diario futuro como predictor.

## Reproducción desde la raíz con los resultados de Helsinki disponibles

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe scripts/auditar_frecuencia.py
.\.venv\Scripts\python.exe scripts/auditar_horario.py
```

La primera consulta diaria requiere conexión. Las respuestas y resultados
se conservan localmente en `reports/fase2/` (daily, dias.csv, frecuencia.csv,
impacto.csv y horario/horario.csv). El segundo script recalcula predicciones
en memoria sin sustituir modelos ni métricas de la aplicación.
