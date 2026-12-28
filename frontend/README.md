# EnerSight 2.0 · Web local

El modo inicial es oscuro. Se conserva la preferencia de color y, durante la sesión, la unidad de clasificación elegida para cada fuente.

## Idiomas y accesibilidad · 4.9

La aplicación se abre en español. El selector de la cabecera permite cambiar a inglés o catalán sin recargar la página. El navegador recuerda la elección en `enerSight.language`. La interfaz adapta fechas, números y etiquetas de los gráficos. Los identificadores, las rutas y el formato de intercambio CSV se mantienen estables. El selector nativo de fechas depende también de la configuración del navegador.

La primera pulsación de Tab permite saltar al título de la vista. Escape cierra el filtro de fechas. En Consumo, abre «Ajustar intervalo por teclado» y usa las flechas en cada control para mover el inicio y el fin una hora. En el mapa de calor las flechas horizontales cambian la hora y las verticales cambian el día. Las tablas desplegables permiten consultar los valores de los gráficos.

Con la vista previa y los datos de prueba en marcha, ejecuta `npm.cmd --prefix frontend run test:a11y` desde la raíz. La prueba recorre diez vistas de Helsinki en Chrome a 1440, 768, 390 y 320 píxeles y aplica comprobaciones automáticas de axe-core. Para guardar capturas y texto en `reports/fase4`, define `$env:ENER_CAPTURE = "1"`. La prueba automatizada se complementa con la revisión visual. Queda pendiente la evaluación con lectores de pantalla y dispositivos físicos.

## Comparativas y edificios · 4.5

Las fechas del selector son inclusivas. Los accesos de 7, 30 y 90 días terminan el último día evaluado de la fuente. La URL conserva las fechas durante la navegación. Cambiar de fuente inicia el periodo completo. Si una alerta se solapa con el intervalo, el detalle sigue mostrando el episodio completo.

El ranking usa todas las horas evaluadas disponibles en cada edificio. Se puede exigir cobertura completa. La intensidad es el consumo del periodo dividido por el área, en kWh/m². La potencia media en W/m² divide esa intensidad por las horas disponibles y multiplica por 1.000. Sin una superficie positiva se omiten las métricas por área. Las diferencias de uso y ocupación impiden deducir la eficiencia técnica solo a partir de estos valores.

La comparación descarga las series horarias paginadas de los dos edificios y cruza fecha y hora locales. Los dos perfiles, el WAPE y los totales se recalculan sobre esa intersección. Entre zonas distintas se compara el mismo horario civil. La ficha individual usa todas las horas evaluadas de ese edificio. Muestra días hasta 62 días de selección y meses en periodos más largos. Los huecos sin medición no se convierten en ceros.

## Consumo y predicciones · 4.6

En [Consumo](http://127.0.0.1:8544/#/helsinki/consumo/ED-001), selecciona un edificio y un modelo evaluado. El modelo seleccionado en validación se indica en el menú. La vista usa resultados históricos y meteorología observada. El cambio de modelo solo modifica la consulta de esta sección.

El filtro de fechas delimita la descarga de la API. Dentro de ese periodo, arrastra los extremos de la barra inferior o usa Ctrl y la rueda para ampliar. El intervalo visible se mantiene al cambiar de modelo. Cambiar de edificio o periodo lo reinicia. Revisa la cobertura porque los modelos pueden disponer de muestras distintas. El enlace conserva edificio, modelo y fechas, mientras el zoom horario es local a la vista.

Cada residuo es consumo real menos estimación. Se muestra en rosa si es positivo y en azul si es negativo. La suma de residuos puede compensar errores de signos opuestos. El WAPE utiliza los valores absolutos y queda sin valor cuando todo el consumo es cero. Los mapas agrupan por día de la semana y hora local. El de residuos muestra la media con signo. Usa las flechas en la cuadrícula para consultar valores y recuentos.

El CSV incluye una fila por posición horaria local visible, con columnas de trazabilidad y energía en kWh. Las horas sin pares válidos conservan sus celdas vacías. Se usa UTF-8 con BOM, punto y coma como separador y coma decimal. Los cálculos usan la precisión original antes de redondear para exportar.

## Centro de anomalías · 4.7

En [Anomalías](http://127.0.0.1:8544/#/helsinki/alertas) los cuatro contadores corresponden a la fuente, el periodo y el edificio. Gravedad, sentido, indicios, duración mínima y desviación absoluta mínima acotan el listado. Se puede ordenar por fecha, energía, pico en σ o duración. Un episodio que cruza el límite de fechas se cuenta una vez y se muestra completo.

La etiqueta de sensibilidad indica que dentro del episodio deja de existir una secuencia suficientemente larga al elevar en 0,25 σ el umbral de atención. La coincidencia colectiva exige al menos cinco edificios distintos con inicio en la misma fecha local y el mismo signo, en la fuente completa. Los grupos se solapan. No hay etiquetas de incidencias reales que permitan medir la tasa de falsos positivos.

El [caso ED-005](http://127.0.0.1:8544/#/helsinki/alertas/64) permite consultar TreeSHAP para el episodio y la hora con mayor desviación absoluta normalizada. El máximo absoluto en kWh puede corresponder a otra hora si cambia σ. Se verifica la correspondencia con las predicciones XGBoost de Helsinki. Los grupos y las variables son dos desgloses de las mismas aportaciones. BDG2 y demo no tienen SHAP disponible.

En Simular umbrales, el detector procesa toda la serie de prueba del modelo seleccionado en validación y filtra por solapamiento al final. El resultado temporal se descarta al salir de la simulación. Subir el umbral puede dividir un episodio en varios. Los límites admitidos son de 1,5 a 6 σ y de 1 a 24 horas para atención, de 2 a 8 σ y de 1 a 48 horas para críticas. El umbral crítico debe ser superior y su duración al menos igual a la de atención.

## Modelos y datos · 4.8

- [Modelos](http://127.0.0.1:8544/#/helsinki/datos/modelos) muestra las métricas por edificio y sus medianas para validación y prueba. Cambiar de partición no modifica la selección oficial. La importancia relativa de XGBoost en Helsinki se calcula por edificio sobre la prueba, mediante la media del valor absoluto de SHAP normalizada. No mide causalidad.
- [Deriva](http://127.0.0.1:8544/#/helsinki/datos/deriva) evalúa el error predictivo por modelo y edificio. La ventana móvil usa días naturales y exige el mínimo configurado de días observados. El límite es el máximo entre el mínimo absoluto y el factor relativo por el WAPE de validación. Si no se alcanza la fecha de corte o el denominador es cero, el estado queda sin evaluación. La revisión no lanza un entrenamiento.
- [Calidad y pipeline](http://127.0.0.1:8544/#/helsinki/datos/calidad) contrasta los recuentos de las lecturas con el informe de limpieza y resume la validación de variables. Las lecturas interpoladas cuentan para la cobertura final. El estado muestra el último intento registrado, que puede diferir de la revisión de datos. El resumen se escribe al terminar, sin telemetría de etapas en curso.

La sección usa el lote completo y conserva sus particiones originales. Las cuatro rutas GET de FastAPI son `models`, `drift`, `quality` y `runs` bajo `/v2/sources/{source}/`. Las tres primeras aceptan `run_id`. La última es independiente de la revisión para poder informar de un intento fallido. La API lee los registros montados en modo de solo lectura y devuelve exclusivamente el estado, fechas y duraciones de las etapas previstas.

Para validar la paridad del lote 3.7, establece `PYTHONPATH=src` y `ENERSIGHT_CONFIG=reports/fase3/qa37/config.yaml` y ejecuta `python scripts/validar_monitor_48.py`.

## Probar la versión compilada

Desde la raíz del proyecto en PowerShell, con Node 24, Python 3.11 y los resultados de la validación 3.7 disponibles localmente.

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe scripts/preview_44.py --config reports/fase3/qa37/config.yaml
```

Abrir [EnerSight local](http://127.0.0.1:8544/). Para reiniciar sin cambios basta con las últimas dos líneas. Ctrl+C detiene el servidor. La carpeta de QA está excluida del repositorio. También se puede indicar otro YAML de ejecuciones terminadas con las fuentes separadas.

El servidor local ofrece solo los archivos de `frontend/dist` y las consultas GET de `/web/v2`. Se limita a la interfaz de bucle local, sin inicio de sesión. Genera una clave efímera en el proceso y llama a la misma aplicación FastAPI. No usarlo para publicar la web. El despliegue privado seguirá el contrato HTTPS del [bloque 4.3](../docs/API_43.md).

## Comprobaciones

Con la vista local de 3.7 activa, ejecutar en otra terminal `npm.cmd --prefix frontend test`. La prueba usa Chrome instalado, una sesión aislada y los datos de las tres fuentes. Simula una respuesta 409 al final para comprobar la retirada de valores obsoletos.

Para regenerar los tipos tras modificar los modelos de FastAPI, ejecutar desde la raíz.

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -c "import json,pathlib; from enersight.api.app import app; p=pathlib.Path('reports/openapi-43.json'); p.parent.mkdir(exist_ok=True); p.write_text(json.dumps(app.openapi()),encoding='utf8')"
npm.cmd --prefix frontend run types
npm.cmd --prefix frontend run build
```

Las fechas se muestran en hora local del edificio. Las sumas mensuales reflejan las horas evaluadas disponibles y el perfil muestra medias locales. La altura de los edificios representa su consumo mediante una escala de raíz cuadrada. La posición es ilustrativa. El caso destacado de Helsinki corresponde al 16 de febrero de 2026. Las demás fuentes muestran el primer episodio disponible.
