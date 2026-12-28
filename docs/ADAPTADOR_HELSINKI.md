# Tres fuentes en EnerSight

Véase la [auditoría posterior de frecuencia y hora](AUDITORIA_HELSINKI.md).
Se detectaron discrepancias de energía entre las series diarias y horarias que afectan a la evaluación.
La ejecución vigente aplica el [control diario y reentrenamiento](CONTROL_HELSINKI.md).
Las métricas de la última sección de este documento corresponden a la ejecución anterior.

En PowerShell, desde la raíz del proyecto, se puede generar Helsinki y abrir el panel.

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m enersight.pipeline --mode helsinki
.\.venv\Scripts\python.exe -m streamlit run src\enersight\dashboard\app.py
```

La primera ejecución necesita conexión. El adaptador consulta los 40 códigos del
[manifiesto](../src/enersight/ingesta/helsinki.csv) y guarda las respuestas en
`data/helsinki/raw/`. Los datos del proveedor pueden revisarse. Para repetir un
experimento con las mismas entradas hay que conservar esa caché y la configuración.

| Modo | Salidas con la configuración del proyecto | Prueba |
|---|---|---|
| demo | Rutas originales de data/ | Octubre–diciembre de 2017 |
| bdg2 | data/bdg2/ | Octubre–diciembre de 2017 |
| helsinki | data/helsinki/ | Enero–noviembre de 2026 |

El selector **Font de dades** ofrece las fuentes procesadas disponibles. El gráfico
**Històric de consum** muestra días completos con las lecturas después de la limpieza.
La predicción se muestra solo durante la prueba. Cada fuente tiene su propio mapa
de identificadores, modelos, métricas y alertas. ED-001 cambia de significado entre fuentes.
La API sirve una fuente por proceso, elegida con ENERSIGHT_MODE al arrancar.
Para BDG2, mientras no exista una nueva base SQLite, los lectores pueden consultar
la copia local configurada en `arxiu_bdg2`. Esta copia se conserva fuera de Git.
En una instalación nueva se genera con `--mode bdg2`. Para ejecutar una etapa
aislada hay que repetir el mismo modo en cada comando.

## Preparación

- [Helsingin kaupunkiympäristön toimiala, vía Nuuka](HELSINKI_SELECCION.md).
  Se seleccionaron 36 centros educativos y 4 oficinas. El año de entrada en servicio
  se usa como aproximación al de construcción. Los códigos se ordenan antes de asignar los ID.
- Desde el 1 de enero de 2024 hasta el 30 de noviembre de 2026 inclusive, se suman
  cuatro cuartos de hora completos en kWh o se conserva el valor horario original.
  Los intervalos incompletos quedan vacíos. Se rechazan series duplicadas, unidades
  inesperadas y edificios que dejan de superar los controles de selección.
- [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api),
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Se usa un punto común
  (60,18° N, 24,94° E) para temperatura, humedad, radiación y precipitación.
  El histórico UTC se convierte a Europe/Helsinki. Se promedia la hora repetida de
  otoño y se interpola la ausente de primavera para ajustarse a la rejilla local.
  Nuuka entrega marcas sin zona. Su interpretación como hora civil sigue pendiente
  de confirmación, incluida la convención de inicio o fin de intervalo. Festivos de Finlandia.
- Estimación retrospectiva con meteorología histórica. Las ocho últimas semanas
  de 2025 sirven para seleccionar modelo. Después se reajusta con 2024–2025.

## Verificación local del 21 de diciembre de 2026

De 1.022.400 horas de edificio, faltaban 464 antes de limpiar. Tras filtrar
extremos e interpolar 2.263 valores quedaron 241 huecos. Se generaron 1.122.477
predicciones entre validación y prueba, contando los tres métodos.

| Método | CV(RMSE) mediano en validación | CV(RMSE) mediano en prueba |
|---|---:|---:|
| Misma hora de la semana anterior | 40,78 % | 29,70 % |
| Ridge | 44,93 % | 32,60 % |
| XGBoost | 45,94 % | 30,33 % |

La regla heredada excluye la referencia semanal de la selección. Por ello se
generaron 425 alertas con Ridge, 73 críticas. Son desviaciones estadísticas
pendientes de revisión. La referencia obtuvo el menor error en ambos periodos.
Antes de ampliar modelos conviene comprobar los cambios de frecuencia y horarios,
y revisar la selección en la fase 3. Random Forest y Prophet quedan fuera de
esta comprobación de integración. Para heredar todos los modelos configurados,
quitar la clave `helsinki.candidats` en una copia de la configuración.
