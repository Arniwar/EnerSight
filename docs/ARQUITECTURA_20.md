# EnerSight 2.0 · Auditoría y plan de arquitectura

Bloque 4.1 · Base auditada [v1.3.0](INTEGRACION_37.md). Las secciones de diseño describen propuestas. Este bloque conserva el comportamiento de la versión estable.

## Decisión principal

Mantener el cálculo en Python y hacer que una API común suministre los resultados a la nueva web. Migrar pantalla por pantalla con Streamlit como referencia funcional. La primera demostración debe permitir recorrer una desviación desde el resumen del parque hasta la lectura horaria y explicar qué esperaba el modelo.

La aplicación presenta estimaciones históricas con meteorología observada. Cada pantalla debe indicar fuente, periodo, modelo y cobertura. Una desviación requiere revisión. La interfaz evitará diagnosticar averías o atribuir ahorros. La carga de datos de clientes, la facturación y la operación en tiempo real quedan para una posible fase de producto.

## Cómo funciona hoy

```mermaid
flowchart LR
  I["Helsinki · BDG2 · Demo"] --> P["Pipeline por lotes"]
  P --> D["SQLite · Parquet · informes"]
  P --> L["Registro de ejecución"]
  D --> C["dashboard/dades.py"]
  C --> S["Streamlit"]
  C --> A["FastAPI"]
  D -->|"Alertas persistidas"| A
  D -->|"SHAP"| X["models/explicacions.py"]
  X --> S
  X --> A
  N["Nginx HTTPS"] --> S
  N --> A
```

El [pipeline](../src/enersight/pipeline.py) ejecuta ingesta, variables, modelos y alertas. Guarda inventario, correspondencias privadas y episodios en SQLite, series y explicaciones en Parquet, métricas en informes y el último estado en los registros. [Docker Compose](../docker-compose.yml) permite escribir al pipeline y monta los datos en modo de lectura para el panel y la API. Se conservan esa separación, los controles de calidad y las funciones de ML.

### Mediciones reproducibles

Sobre las salidas locales validadas en 3.7, usando el servicio de v1.3.0 y el modelo ganador de cada fuente, sin reentrenar. La carpeta de QA se generó con la candidata 1.3.0-rc.1. El código de consulta corresponde a la etiqueta final.

| Fuente | Filas de predicciones cargadas | MiB del DataFrame | Horas de prueba del ganador | Series que superarían el límite | Alertas que cruzan de día |
|---|---:|---:|---:|---:|---:|
| Helsinki | 957.072 | 74,94 | 284.392 | 40/40 | 74/912 |
| BDG2 | 450.421 | 36,38 | 64.072 | 0/30 | 8/256 |
| Demo | 106.560 | 8,59 | 13.248 | 0/6 | 6/12 |

- En Helsinki, una petición sin fechas por edificio deja fuera de la primera respuesta 84.392 horas disponibles entre los 40 edificios. El indicador `retallat` lo advierte. En ED-001 devuelve 5.000 de 7.417 y termina el 20 de agosto a las 06 h. Consultando por meses se recuperaron todos los instantes hasta el 30 de noviembre a las 23 h, sin duplicados. Se verificó también ED-001 en BDG2 y demo.
- Hay además 36.248 posiciones sin predicción en la rejilla horaria de Helsinki y 2.168 en BDG2. Estos huecos existen antes de consultar la API. No rellenarlos con cero ni sumar consumo real de más horas que las empleadas en la comparación.
- La memoria se estima con `DataFrame.memory_usage(deep=True)` para la tabla de predicciones completa. No representa la memoria total de la aplicación ni una medida de latencia. Las series afectadas se calculan sobre la distribución de filas y el límite configurado. No se hicieron pruebas de carga.

[Mediciones en CSV](mediciones_41.csv) · [Script de auditoría](../scripts/auditar_arquitectura_41.py)

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -W error scripts/auditar_arquitectura_41.py --config reports/fase3/qa37/config.yaml
```

La carpeta de QA está excluida de Git. Se puede usar otra configuración que apunte a las tres fuentes completas. Los valores dependerán de esas ejecuciones.

## Hallazgos y prioridades

| Prioridad | Evidencia actual | Decisión propuesta y prueba de aceptación |
|---|---|---|
| Antes de conectar la web | [FastAPI](../src/enersight/api/app.py) crea un servicio con una sola fuente. [Streamlit](../src/enersight/dashboard/app.py) permite cambiarla. ED-001 es distinto en cada una. | Incluir fuente en rutas, enlaces y claves de caché. Cambiar de fuente debe reiniciar filtros incompatibles y descartar respuestas tardías de la anterior. |
| Antes de conectar la web | [El servicio](../src/enersight/api/servei.py) importa `DadesTauler` del panel. [La carga](../src/enersight/dashboard/dades.py) lee todas las predicciones incluso para listar edificios. | Extraer consultas compartidas a un módulo Python independiente de Streamlit. El listado leerá solo el inventario permitido. Medir lecturas y latencia antes de añadir infraestructura. |
| Antes de conectar la web | [Nginx](../docker/nginx/enersight.conf) protege el panel con autenticación básica. La API exige `X-API-Key`. | Mantener la clave en el servidor. Para la demo privada, proteger la web y su ruta de datos en el mismo origen, con un intermediario autenticado que limite rutas y métodos. Verificar que la clave no aparece en JavaScript, almacenamiento del navegador ni respuestas. |
| Antes del primer resumen | Las series tienen límite de 5.000 y hay huecos. El [histórico diario](../src/enersight/dashboard/dades.py) exige días completos. | Agregar en Python y paginar el detalle por hora. Devolver cobertura, granularidad y siguiente página. Reconstruir las 7.417 horas del ejemplo. Distinguir histórico de lecturas y periodo evaluado. |
| Antes de actualizar datos en servicio | [El almacenamiento](../src/enersight/comu/emmagatzematge.py) escribe por etapa. La API conserva datos cargados en memoria, pero lee las alertas de SQLite y SHAP desde disco. Una actualización concurrente podría mezclar ejecuciones. | Preparar cada ejecución en una carpeta nueva. Validarla, registrar su identificador y cambiar de forma atómica el puntero de la fuente. Mantener el anterior si falla una etapa. Fijar la ejecución en cada consulta y página. |
| Antes de migrar alertas | El panel recalcula con los controles de sensibilidad. La API devuelve alertas guardadas del ganador. | Separar resultados oficiales y simulaciones temporales. Usar el mismo [detector](../src/enersight/alertes/deteccio.py), sin escribir en SQLite. Mostrar el episodio entero si se solapa con el intervalo y contar una única vez su identificador. |
| Antes de retirar Streamlit | Faltan rutas equivalentes para histórico, calidad, resumen de cartera, estado de ejecución y simulación. El soporte SHAP depende del modelo y fuente. | Publicar capacidades por fuente y edificio, sin ofrecer SHAP en modelos incompatibles. Comparar indicadores, descargas y filtros con el panel actual antes de sustituirlo. |

La posible mezcla de ejecuciones es un riesgo observado en el diseño. No se reprodujo una corrupción de datos. El análisis de acceso se limita a la configuración del proyecto y a los requisitos de la nueva web.

## Arquitectura propuesta

```mermaid
flowchart TB
  B["Navegador"] --> N["Nginx · HTTPS · acceso privado"]
  N --> W["Web estática · React + TypeScript"]
  N -->|"Datos web autenticados"| A["FastAPI · contratos v2"]
  N -->|"Compatibilidad v1 con clave"| V["API actual"]
  N -->|"Transición"| S["Streamlit"]
  A --> Q["Consultas y cálculos comunes en Python"]
  V --> Q
  S --> Q
  Q -->|"Solo lectura"| D["Resultados por fuente y ejecución"]
  P["Pipeline por lotes"] --> T["Validar resultados y manifiesto"]
  T --> D
```

- **Interfaz.** React y TypeScript con Vite para construir la web. Tailwind para compartir estilos y ECharts para explorar series y aportaciones SHAP. Validar en el prototipo el uso con teclado, tablas alternativas, contraste y comportamiento móvil.
- **Servidor.** Mantener FastAPI y un solo proyecto Python modular. Los cálculos de residuos, agregación, deriva, σ y SHAP se comparten. Generar los tipos del cliente desde el contrato OpenAPI y probar su compatibilidad en CI. Los nombres de campos se mantienen estables al cambiar el idioma.
- **Datos.** SQLite y Parquet son suficientes para probar la arquitectura con el volumen actual. Aprovechar selección de columnas, filtros y resúmenes precalculados. Considerar PostgreSQL si aparecen escrituras concurrentes, aislamiento de organizaciones o tiempos de consulta inaceptables medidos.
- **Despliegue.** Servir los archivos web compilados desde Nginx y mantener el pipeline fuera de las peticiones HTTP. Durante la transición conservar la ruta actual de Streamlit y probar la web en una ruta separada. Revertir el enrutado si falla la comprobación de paridad.

### Contrato orientativo para 4.3

Rutas de datos propuestas bajo `/api/v2`. Se mantienen los contratos actuales. Solo se aceptan fuentes de una lista cerrada y se validan edificio, modelo, fechas y granularidad. La web no recibe rutas locales, identificadores originales, claves ni registros sin filtrar.

| Consulta | Resultado esperado |
|---|---|
| `GET /sources` | Fuentes disponibles, ejecución, periodos históricos y de prueba, capacidades y atribución |
| `GET /sources/{source}/overview` | Totales comparables, cobertura, alertas y edificios con mayor desviación |
| `GET /sources/{source}/buildings` | Inventario público del proyecto, modelos disponibles y referencia horaria por edificio |
| `GET /sources/{source}/buildings/{id}/series` | Histórico o comparación, resolución horaria, diaria o mensual y paginación |
| `GET /sources/{source}/alerts` | Episodios persistidos por periodo, edificio, gravedad y sentido |
| `POST /sources/{source}/alert-simulations` | Recálculo sin persistencia con umbrales validados y límites de coste |
| `GET /sources/{source}/buildings/{id}/explanations` | Desglose de una hora con base, contribuciones, ajuste a cero y respaldo |
| `GET /sources/{source}/models`, `/quality`, `/runs` | Métricas y deriva, calidad y estado de las ejecuciones de la fuente |

Cada respuesta de datos incluye fuente, ejecución, periodo efectivo, referencia horaria y unidades cuando procedan. Para un periodo largo se solicita primero una resolución diaria o mensual. El detalle se ordena de forma determinista, con cursor ligado a filtros y ejecución. Si esta deja de estar disponible, la web pide actualizar la consulta. Mantener la hora civil de Helsinki y documentar las particularidades horarias de BDG2. Para la cartera, agregar por día local sin presentar una suma de horas locales de zonas distintas como simultánea.

## Orden de trabajo y criterios de salida

| Bloque | Entrega | Cómo comprobarla |
|---|---|---|
| 4.2 | Identidad, navegación y prototipo navegable de resumen, edificio y alerta | Recorrer Helsinki → ED-005 → 16 de febrero a las 07 h → pico a las 09 h. Mostrar el motivo para revisar el calendario sin afirmar avería. |
| 4.3 | Consultas compartidas, acceso, catálogo y primeras rutas v2 | Una sesión cambia entre las tres fuentes, con selección de ejecución y sin exponer claves. Las rutas v1 siguen pasando sus pruebas. |
| 4.4–4.5 | Base web, resumen, inventario y ficha | Primer recorrido completo con datos reales. Verificar estados de carga, error, ausencia de datos y cambio de fuente. |
| 4.6–4.7 | Series, anomalías y explicaciones | Comprobar ED-018 el 18 de noviembre a las 11 h, 87,33 kWh estimados y 79,61 medidos. Validar los 912 episodios y los filtros con la referencia congelada. |
| 4.8–4.9 | Modelos, calidad, estado, idiomas y accesibilidad | Mantener BDG2 y demo, validar español e inglés, teclado, móvil y alternativas a los gráficos. |
| 4.10–4.11 | Integración, rendimiento, despliegue y presentación | Añadir compilación, tipos, pruebas de navegador y contratos a CI. Verificar recuperación ante un lote fallido, HTTPS, paridad y retorno a Streamlit. Preparar vídeo, README y caso de portfolio. |

Las mediciones de paridad corresponden a los datos de 3.7. Una actualización legítima puede cambiar los recuentos. La publicación y los permisos de reutilización del proyecto original se revisarán antes de compartir el portfolio.
