# Referencia local de BDG2 y corrección de alertas

El 17 de diciembre de 2026 se ejecutó la base del equipo DataMakers
(Python 3.11.5, Windows) en 277,65 s. La muestra contiene 30 edificios
y 526.320 lecturas de 2016–2017, con un 98,08 % de registros válidos.
Se usaron NASA POWER y la alternativa meteorológica de BDG2.

Para repetir la ejecución desde la raíz en PowerShell, usa una carpeta nueva
para conservar la demo y la referencia local.

```powershell
$run = New-Item -ItemType Directory -Path data/repeticion-bdg2 -ErrorAction Stop
Copy-Item config.yaml $run.FullName
$env:PYTHONPATH = 'src'
.\.venv\Scripts\python.exe -m enersight.pipeline --mode bdg2 --config "$($run.FullName)\config.yaml"
```

## Mediana de CV(RMSE) en prueba, octubre a diciembre de 2017

| Modelo | Informe del equipo | Ejecución local | Edificios |
|---|---:|---:|---:|
| Baseline estacional | 20,59 % | 20,59 % | 30 |
| Ridge | 17,23 % | 17,23 % | 30 |
| Random Forest | 15,60 % | 15,60 % | 30 |
| XGBoost | 13,46 % | 13,65 % | 30 |
| Prophet | 21,26 % | 21,54 % | 10 |

Ridge ganó en validación. Las diferencias de XGBoost y Prophet respecto al
informe del equipo preceden
a la corrección. La causa sigue pendiente de verificación.

## Efecto de la corrección del panel

Se mantuvieron fijas las 450.421 predicciones de validación y prueba.
Para cada edificio y tipo de día se comparó la desviación típica de los
residuos de validación de Ridge con la del modelo mostrado. Se usaron los
umbrales originales de 3σ durante 3 horas y 4σ durante 6 horas.

| Modelo mostrado | Alertas con σ de Ridge | Alertas con σ propia |
|---|---:|---:|
| Baseline | 379 | 225 |
| Ridge | 256 | 256 |
| Random Forest | 342 | 249 |
| XGBoost | 285 | 248 |
| Prophet (10 edificios) | 353 | 84 |

El CSV de Ridge se reprodujo byte a byte, incluidas las 112 alertas críticas.
El cambio de recuento en los demás modelos mide el efecto de calibrar el
umbral. Para medir falsos positivos harían falta incidentes verificados.

## Consumos casi nulos y errores extremos

Se cotejaron las 2.208 horas de prueba de cada edificio con el CSV de
electricidad de BDG2 mediante la correspondencia de SQLite. En ambos casos
coinciden todas las lecturas. El origen físico de los mínimos es desconocido.

| Edificio y modelo | MAE (kWh) | MAPE | WAPE | CV(RMSE) |
|---|---:|---:|---:|---:|
| ED-019 Ridge | 27,46 | 229.733,34 % | 54,46 % | 77,76 % |
| ED-019 estacional | 23,72 | 253.176,17 % | 47,05 % | 83,92 % |
| ED-020 Ridge | 0,15 | 1,11 % | 99,74 % | 987,64 % |

En ED-019, 15 horas de 0,0003 kWh aportan el 92,60 % de la suma de errores
porcentuales absolutos. Catorce corresponden al 14 de noviembre de 2017.
El MAPE de validación de Ridge (13.845,08 %) eleva el umbral de deriva a
20.767,63 %. En ED-020 hay 2.184 horas de 0,0004 kWh antes del último día.
La media de 0,154 kWh explica que el RMSE de 1,521 kWh produzca un CV tan alto.

El WAPE divide la suma de errores absolutos por la suma de consumos absolutos.
Incluye errores en horas de consumo cero y queda indefinido si el total es cero.
Se conserva el MAE para interpretar la magnitud física y la selección por
CV(RMSE) de validación.

## Seguimiento de errores a 31 de diciembre de 2017

Se suman errores absolutos y consumos absolutos en los últimos 30 días
naturales, con al menos siete días observados y datos en la fecha de cierre.
El panel muestra también el MAE de esa ventana. Se conserva provisionalmente
el mayor entre el 20 % y 1,5 veces el WAPE de validación como umbral de revisión.
Estos parámetros no se han optimizado para WAPE.

Con Ridge, la versión anterior señalaba ED-028, ED-009, ED-023 y ED-001.
La nueva señala ED-020, ED-028 y ED-030. ED-009 y ED-010 carecen de datos al
cierre y se distinguen en la API mediante `edificis_sense_avaluacio`.
ED-019 registra un WAPE móvil del 37,36 % frente al umbral del 50,99 %.
ED-020 alcanza el 99,92 % con un MAE de 0,47 kWh. Un aviso requiere revisar
el consumo y la calidad de las lecturas antes de decidir si reentrenar.

## Comparación horaria de temperaturas

```powershell
.\.venv\Scripts\python.exe scripts/auditar_meteo.py data/baseline-385cdb8/data/processed
```

Se compara la temperatura BDG2 en t con NASA en t+h para h entre −4 y +4,
en horas comunes antes de octubre de 2017. Se excluyen Bobcat, Eagle y Gator
porque ya utilizan la alternativa de BDG2. En los siete trimestres, Lamb
minimiza el MAE con h = −1 y Fox con h = −2. Las diferencias entre fuentes
pueden reflejar tanto sus relojes como el método de medición. La comparación
no identifica la hora física del contador. Se mantiene la alineación original
hasta evaluar una conversión sobre el consumo.

### Contraste independiente con UTC

[NASA POWER](https://power.larc.nasa.gov/docs/faqs/other/) define LST por
franjas de 15 grados de longitud y marca el inicio de la hora. Los autores
de [BDG2](https://www.nature.com/articles/s41597-020-00712-x) documentan
hora local tanto para contadores como para meteorología.

```powershell
.\.venv\Scripts\python.exe -W error scripts/auditar_meteo.py data/baseline-385cdb8/data/processed --utc
```

La opción consulta T2M en UTC, convierte al huso de cada sede y compara ambas
series con BDG2 sobre las mismas horas. Se excluyen las horas ambiguas de
otoño y las inexistentes de primavera. Antes de octubre de 2017, en 182.504
pares sede-hora, el MAE de temperatura pasa de 2,378 a 2,217 °C. Mejora en
81 de 84 combinaciones de sede y trimestre. Las excepciones son Peacock y Wolf
en 2017 T1 y Robin en 2016 T1. No se ha aplicado un desplazamiento fijo.

### Efecto en el consumo estimado por Ridge

Para repetir el experimento desde la raíz con la ejecución local de referencia:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -W error scripts/comparar_horari.py data/baseline-385cdb8/config.yaml
```

El script guarda las respuestas de NASA en `reports/horari/utc` y los resultados
por edificio en `reports/horari/ridge.csv`. Se reconstruyen las variables con
temperatura, humedad, radiación y precipitación observadas en UTC y convertidas
al huso de cada sede. Para conservar una fila por hora del contador se promedian
las dos observaciones de otoño y se interpola la hora ausente de primavera.
Es una aproximación porque no conocemos la convención de cada contador.

Se reajusta Ridge con los mismos parámetros y filas en cada variante. Se
verifica la reproducción de las predicciones originales y la estabilidad de
los seis controles con meteorología BDG2. Los otros 24 edificios aportan
50.956 de las 64.072 observaciones de prueba de octubre a diciembre de 2017.

| Mediana entre los 30 edificios | LST | Hora civil |
|---|---:|---:|
| CV(RMSE) de validación | 14,514 % | 14,528 % |
| CV(RMSE) de prueba | 17,231 % | 17,245 % |
| WAPE de prueba | 10,422 % | 10,403 % |
| MAE de prueba (kWh) | 10,373 | 10,308 |

En prueba, 20 de 24 edificios con NASA mejoran en MAE y 14 en CV(RMSE).
En seis el cambio absoluto de CV(RMSE) es inferior a 0,01 puntos porcentuales.
En ambas variantes, 24 de 30 cumplen los umbrales de CV(RMSE) y NMBE usados.
Se mantiene LST para reproducir la referencia. La comparación se limita a Ridge
y no permite extrapolar a predicción futura con meteorología pronosticada.

## Avisos de las pruebas locales

Se sustituyeron los accesos obsoletos al día de semana y de año en pandas
(230 avisos). Las pruebas HTTP usan AsyncClient y ASGITransport de HTTPX
para evitar la dependencia del adaptador obsoleto de Starlette (un aviso).
Resultado con Python 3.11.5 y `python -m pytest -q -W error` en Windows
local, 126 pruebas superadas y cero avisos. Los avisos operativos de calidad
de los datos siguen activos.

## Reproducibilidad y verificación de la demo

Las versiones de referencia para Python 3.11 están en
[`constraints-py311.txt`](../constraints-py311.txt). Se resolvieron con
`uv pip compile --universal` a partir de las dependencias de CI y las versiones
del entorno local. Los marcadores distinguen dependencias específicas de
Windows y Linux. El entorno opcional de notebooks queda fuera de esta prueba.
Al actualizar una versión hay que revisar sus dependencias transitivas,
reinstalar en un entorno limpio y repetir los dos comandos siguientes.

```powershell
python -m pytest -q -W error --cov=enersight.variables --cov=enersight.api --cov=enersight.models.deriva --cov-branch --cov-fail-under=80
python scripts/verificar_demo.py
```

La demo usa un directorio temporal con la configuración del repositorio.
Los cinco modelos deben evaluar los seis edificios. Se comprueba cada episodio
por edificio, inicio, fin, signo y gravedad. No se exige igualdad exacta de
decimales entre plataformas. Quedan informes en `reports/demo/`.
El umbral de cobertura anterior era del 60 %. El nuevo mínimo del 80 % deja
margen respecto al 88,99 % medido localmente en los tres módulos.

Prophet recibe la semilla configurada. Si falta un candidato solicitado,
el entrenamiento falla en lugar de omitirlo o etiquetar otro estimador como
XGBoost. Prophet avisa de que la estacionalidad anual se estima con menos de
dos años de entrenamiento. Se conserva la configuración académica para comparar.

Estas pruebas utilizan datos sintéticos. Para comparar una ejecución real
también hay que conservar los CSV de BDG2, las respuestas de NASA y la
configuración de la ejecución, ya que las fuentes externas pueden cambiar.

## Auditoría local de Docker

Se construyó la imagen con Python 3.11 sobre Linux y se ejecutaron los servicios
en un proyecto de Compose independiente. La auditoría usó directorios de datos
y registros separados, certificados temporales y puertos publicados solo en
127.0.0.1. El despliegue normal conserva los puertos 80 y 443. Los nombres de
los contenedores y de la imagen dependen ahora del proyecto de Compose para
evitar colisiones con otras copias.

* Las 127 pruebas pasaron en Windows y en el contenedor Linux con los avisos
  tratados como errores. La cobertura de variables, API y deriva fue del 88,99 %
  en Windows. Se añadió una prueba de resultados incompletos para que la API
  no anuncie disponibilidad cuando falta un informe necesario.
* El panel y la API se ejecutaron sin privilegios y con datos de solo lectura.
  Se comprobó el acceso a la ejecución BDG2 guardada de 30 edificios, las cuatro
  pestañas, los filtros, el bloqueo de umbrales incoherentes, las predicciones
  horarias, las alertas y el resumen de modelos. No se repitió el entrenamiento
  de BDG2 en Linux.
* Nginx validó su configuración. Se comprobaron la redirección HTTP, TLS,
  autenticación del panel, WebSocket de Streamlit y respuestas HTTP 401 de la
  API con clave ausente o errónea. Los tres servicios pasaron sus comprobaciones
  de salud. La prueba local no ejecuta GitHub Actions.

La demo completa en Docker con dos CPU y límite de 6 GiB tardó 168,78 s.
Generó 105.264 lecturas y 106.560 predicciones. Se repitieron las comprobaciones
de acceso con estos datos. Random Forest ganó en validación en ambas plataformas.
Coincidieron sus predicciones y las 12 alertas críticas, incluidos edificio,
intervalo, signo y valores exportados. Los consumos de entrada eran idénticos.

| Métrica de prueba de la demo | Windows | Linux en Docker |
|---|---:|---:|
| Random Forest, mediana CV(RMSE) | 13,15 % | 13,15 % |
| XGBoost, mediana CV(RMSE) | 13,12 % | 13,14 % |
| Prophet, mediana NMBE | 0,20 % | 0,19 % |

Las versiones fijadas no garantizan igualdad numérica entre sistemas.
La diferencia absoluta máxima entre predicciones individuales de XGBoost
en validación y prueba fue de 5,23 kWh. La causa no está aislada.
