# Fase 2 · Validación local del 21 de diciembre de 2026

Se ejecutaron las tres fuentes en Windows y en contenedores Linux amd64.
Se mantuvieron separados los resultados habituales, las copias de prueba
y la referencia histórica de BDG2. Los datos reales se procesaron a partir
de cachés locales. Se verificó la igualdad de los archivos de entrada por
SHA-256 entre sistemas, 15 en BDG2 y 82 en Helsinki. Las ejecuciones Linux
con datos reales se hicieron sin red. La disponibilidad actual de los
proveedores externos queda fuera de esta prueba.

## Resultados de prueba

| Fuente | Edificios | Modelo seleccionado | CV(RMSE) mediano Windows / Linux | Alertas Windows / Linux | Críticas Windows / Linux |
|---|---:|---|---:|---:|---:|
| Helsinki | 40 | XGBoost | 18,34 % / 18,04 % | 1.178 / 1.184 | 238 / 252 |
| BDG2 | 30 | Ridge | 17,23 % / 17,23 % | 256 / 256 | 112 / 112 |
| Demo | 6 | Random Forest | 13,15 % / 13,15 % | 12 / 12 | 12 / 12 |

Las 957.072 predicciones de Helsinki (validación y prueba de los tres métodos)
coincidieron exactamente entre dos ejecuciones en Docker con distintos límites
de CPU. También coincidieron las 1.184 alertas. En Windows, Helsinki reprodujo
las predicciones y alertas anteriores de Windows. BDG2 reprodujo las 450.421
predicciones y los 256 episodios de la copia histórica de Windows.
La demo recuperó los 12 episodios críticos inyectados sin avisos adicionales
en ambos sistemas.

Entre plataformas se comprobaron las claves, los consumos objetivo, el ganador
y la coherencia de los registros de alertas en CSV y SQLite. En BDG2 y la demo
coincidieron todos los episodios, aunque variaron algunas predicciones de los
modelos secundarios. En Helsinki coinciden exactamente 591 episodios al exigir
edificio, inicio, fin, gravedad y signo iguales. De los 1.178 de Windows,
1.028 se solapan al menos una hora con un episodio del mismo edificio y signo
en Linux. Para publicar resultados, indicar siempre el entorno y utilizar
predicciones, métricas y alertas de una misma ejecución.

### Diagnóstico de XGBoost

En ED-001 se usó el mismo Parquet generado por Linux para los dos ajustes,
con XGBoost 3.2.0 y la misma semilla. Al variar el muestreo durante este
experimento se observaron las siguientes diferencias máximas en las 7.417
predicciones de prueba entre sistemas.

| Fracción de filas | Fracción de columnas | Máximo absoluto (kWh) |
|---:|---:|---:|
| 0,8 | 0,8 | 10,148 |
| 1 | 0,8 | 6,906 |
| 0,8 | 1 | 10,945 |
| 1 | 1 | 0 |

El muestreo contribuye a la diferencia en este caso. Es una comprobación de
un edificio. No se modificaron los hiperparámetros del proyecto. Se recomienda
usar una imagen fija como referencia cuando se necesite repetibilidad exacta.
La etiqueta base de Python del Dockerfile puede cambiar en futuras compilaciones.

## CI y despliegue

- Windows con Python 3.11.5 en un entorno de CI nuevo y Linux con Python
  3.11.18 en la imagen del proyecto. Pasaron la instalación de requisitos de CI,
  `pip check`, 141 pruebas con avisos como errores, la cobertura con ramas
  del 88,99 % en variables, API y deriva (mínimo 80 %) y la demo verificada.
- El flujo de GitHub Actions ejecuta pruebas y demo. Las ejecuciones completas
  de Helsinki y BDG2 son pruebas locales adicionales. Los ejecutores alojados,
  la caché remota y la publicación de artefactos quedan pendientes de comprobar
  en GitHub. No se ha hecho push.
- Docker Compose construyó la imagen reutilizando la capa de dependencias.
  Se comprobó la igualdad del código con el espacio de trabajo, normalizando
  los finales de línea de las restricciones de dependencias. Se utilizaron
  rutas aisladas, certificados temporales y puertos de bucle local. Los
  entrenamientos por lotes usaron entre 3 y 8 CPU en Docker. No se midió
  el rendimiento con el límite predeterminado de 2 CPU de Compose.
- Los tres servicios de Compose pasaron los controles de salud en cada modo.
  Se verificaron la redirección HTTP, HTTPS, el rechazo sin credenciales,
  el acceso autenticado y las consultas de edificios, predicciones, modelos
  y alertas. AppTest abrió las cuatro pestañas de las tres fuentes en el
  contenedor del panel. La API toma el mismo ENERSIGHT_MODE que el pipeline
  al iniciar el servicio. Para cambiarlo hay que recrear el servicio.
- Prophet advierte de que dispone de menos de dos años de historial en algunos
  ajustes. En BDG2 siguen existiendo imputaciones y meteorología alternativa
  por falta de coordenadas. Estos avisos se conservan en los registros.

## Repetir las comparaciones

Desde la raíz, con las carpetas locales de esta validación, excluidas de Git.
En una instalación nueva hay que proporcionar dos carpetas de resultados
por fuente, cada una con su base SQLite, informes y Parquet.

```powershell
$qa = 'reports/fase2/qa'
.\.venv\Scripts\python.exe scripts/verificar_fuentes.py helsinki "$qa/linux/data/helsinki" "$qa/repeat/data/helsinki"
.\.venv\Scripts\python.exe scripts/verificar_fuentes.py helsinki "$qa/windows/data/helsinki" "$qa/linux/data/helsinki" --multiplataforma
.\.venv\Scripts\python.exe scripts/verificar_fuentes.py bdg2 "$qa/windows/data/bdg2" "$qa/linux/data/bdg2" --multiplataforma
.\.venv\Scripts\python.exe scripts/verificar_fuentes.py demo data/fase1-ci/data "$qa/linux/data" --multiplataforma
```

La comparación de demo con Parquet usa la referencia de Windows de fase 1.
Las dos demos de CI actuales se verificaron también con `scripts/verificar_demo.py`.
Por defecto el comparador exige predicciones y CSV de alertas idénticos.
Con `--multiplataforma` informa de sus diferencias y conserva los controles
de integridad, objetivos y selección.
