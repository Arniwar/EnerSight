# EnerSight 2.0 · API de consulta

La [interfaz React](../frontend/README.md) consulta los resultados de cada fuente mediante FastAPI. El [despliegue con Docker](INTEGRACION_410.md) sirve la web en `/` y conserva Streamlit en `/legacy/`.

## Anomalías y simulación

Se conservan las cinco consultas iniciales y se amplía la lista permitida del proxy. El navegador usa las siguientes operaciones bajo `/web/v2`.

- `GET /sources/{source}/alerts?review=true` incluye sensibilidad y número de edificios coincidentes cuando existe calibración. Las consultas ordinarias omiten el cálculo. La revisión de la fuente incorpora σ y los archivos SHAP disponibles.
- `GET /sources/{source}/buildings/{building_id}/explanations?episode_id=64&run_id=…` devuelve contribuciones del episodio oficial y del pico normalizado. Una combinación incompatible devuelve 404. La incoherencia de artefactos impide servir la explicación.
- `POST /sources/{source}/alert-simulations?run_id=…` admite fechas y edificio opcionales en la URL y un cuerpo JSON como `{"attention":3.25,"min_hours":3,"critical":4,"critical_hours":6}`. No escribe resultados ni asigna identificadores oficiales. El proxy exige JSON y limita el cuerpo a 1 KiB.

La validación de referencia se ejecuta con el mismo entorno de 3.7 descrito abajo mediante `python scripts/validar_anomalias_47.py`. También requiere las evidencias del bloque 3.6 para contrastar las señales de revisión.

## Acceso

FastAPI sirve las rutas bajo `/v2`. El proxy conserva las rutas anteriores y expone dos entradas distintas.

- Los clientes de API usan `/api/v2` con `X-API-Key`. OpenAPI sigue disponible en `/api/openapi.json`.
- El navegador usa `/web/v2` en el mismo origen HTTPS con las credenciales del panel. Nginx admite GET en las rutas de consulta y POST exclusivamente para simulaciones. Sustituye la cabecera de clave en el servidor y retira las credenciales del navegador antes de llamar a FastAPI. No se debe incorporar la clave al cliente, al almacenamiento web ni a las URL.

El arranque del proxy usa una inclusión temporal en memoria. Compose debe leer la misma clave desde el entorno del proyecto y desde el fichero `.env` del servicio API. El generador existente usa hexadecimal. El acceso web devuelve 503 si falta la clave o contiene caracteres fuera de letras ASCII, números y `._~-`. No compartir volcados de configuración con secretos.

## Contrato de lectura

Rutas relativas a cada entrada. Los modelos de respuesta se definen en [v2.py](../src/enersight/api/v2.py).

| GET | Uso |
|---|---|
| `/sources` | Catálogo de fuentes, periodos, referencia horaria, modelo seleccionado, capacidades, atribución y fuentes no disponibles |
| `/sources/{source}/buildings` | Código ED, uso, zona, superficie y modelos con métricas de prueba |
| `/sources/{source}/overview` | Totales, WAPE global y mediana por edificio, alertas, perfil medio por hora local y edificios ordenados por diferencia neta absoluta |
| `/sources/{source}/buildings/{building_id}/series` | Histórico con `kind=history` o pares evaluados con `kind=evaluation` (por defecto). Resolución `hour`, `day` (por defecto) o `month`. Modelo opcional en evaluación |
| `/sources/{source}/alerts` | Episodios oficiales completos que se solapan con el periodo. Filtros opcionales `building_id`, `severity` (critical o attention) y `direction` (excess o deficit) |
| `/sources/{source}/models` | Métricas de validación y prueba. Con `building_id` incluye la importancia SHAP si está disponible. |
| `/sources/{source}/drift` | Seguimiento del error. Admite `model` y `building_id`. |
| `/sources/{source}/quality` | Cobertura, huecos, interpolaciones y controles de variables. |
| `/sources/{source}/runs` | Último intento registrado, incluso si falló. Se consulta sin `run_id` y puede corresponder a un intento posterior al lote visible. |

1. Consultar el catálogo y guardar la pareja `source` y `run_id`. Enviar `run_id` en las consultas de la fuente. Al cambiar de fuente, descartar filtros incompatibles, respuestas tardías y cursores anteriores.
2. En resumen, series y alertas usar `start` y `end` opcionales como fechas locales inclusivas. Helsinki sigue la rejilla civil del conjunto. BDG2 y demo usan la hora del edificio. El perfil agrupa la misma hora local y no representa demanda simultánea.
3. En series y alertas, usar `limit` entre 1 y 5.000 y reenviar `next_cursor` como `cursor` con los mismos filtros hasta recibir null. El cursor valida continuidad y no concede acceso.
4. Si llega 409, volver a consultar el catálogo y reiniciar la paginación. Un 422 indica filtros inválidos, un 404 un recurso ausente y un 503 una fuente incompleta o acceso sin configurar.

El resumen usa únicamente pares con medida y estimación. La cobertura se obtiene con `hours / expected_hours` sobre una rejilla de 24 posiciones por día. Las series agregadas suman horas disponibles y devuelven su recuento. Los periodos sin muestras no generan puntos. El histórico de la nueva API permite detectar sumas parciales, mientras Streamlit oculta días incompletos. No presentar una suma parcial como consumo de un día completo.

## Alcance y validación

El identificador actual distingue revisiones según fuente, comienzo de evaluación, tamaños y fechas de modificación de los artefactos. Se verifica antes y después de leer. Solo está disponible la revisión actual por fuente. Esta comprobación no garantiza una instantánea transaccional ni detecta toda sustitución de ficheros. Usar lotes finalizados, sin ejecutar el pipeline sobre las carpetas servidas. La publicación atómica, calidad, modelos y el historial de ejecuciones quedan para bloques posteriores.

Con los resultados congelados de 3.7, ejecutar desde la raíz en PowerShell.

```powershell
$env:PYTHONPATH = "src"
$env:ENERSIGHT_CONFIG = "reports/fase3/qa37/config.yaml"
.\.venv\Scripts\python.exe -W error scripts/validar_api_43.py
```

La validación usa HTTPX contra FastAPI en memoria y una clave efímera. Las pruebas de contrato en [test_api_v2.py](../tests/test_api_v2.py) crean datos temporales independientes de esa carpeta.

| Fuente | Edificios | Horas evaluadas | Alertas | Horas recuperadas ED-001 |
|---|---:|---:|---:|---:|
| Helsinki | 40 | 284.392 | 912 | 7.417 |
| BDG2 | 30 | 64.072 | 256 | 2.208 |
| Demo | 6 | 13.248 | 12 | 2.208 |
