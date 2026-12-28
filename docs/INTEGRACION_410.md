# Integración local de EnerSight 2.0 · Bloque 4.10

## Despliegue

Nginx sirve la compilación de React en `/` y mantiene Streamlit en `/legacy/` con su conexión WebSocket. Ambas interfaces usan autenticación básica sobre HTTPS. Si React falla, se puede abrir directamente `/legacy/` mientras se revisa el frontend. Esta alternativa comparte el almacenamiento con React y requiere que Streamlit y el proxy sigan disponibles.

Las peticiones del cliente React a `/web/v2/sources` pasan por una lista de rutas permitidas en Nginx. El proxy inyecta la clave de la API en el servidor. Los clientes externos mantienen `/api/` y su cabecera `X-API-Key`. La compilación de React utiliza Node 24, npm ci y el archivo de bloqueo. La imagen final del proxy contiene únicamente Nginx, la web compilada y los archivos de arranque. Tras cambiar la web o la configuración del proxy hay que reconstruir la imagen.

## Repetir la verificación

Desde la raíz, con Docker Compose compatible con `!override`, Python 3.11, OpenSSL, Chrome y Node 24 disponibles, ejecutar los siguientes comandos. En Windows se puede usar el OpenSSL que incluye Git.

```bash
npm ci --prefix frontend
npm run build --prefix frontend
docker build -t enersight-qa410:local -f docker/Dockerfile .
docker build -t enersight-qa410:web -f docker/nginx/Dockerfile .
docker run --rm --network none -e MPLBACKEND=Agg enersight-qa410:local python -m pytest -q -W error
python scripts/validar_docker_410.py
```

La última orden crea una demo nueva en un directorio temporal bajo `reports/`. El script genera credenciales y un certificado de prueba, publica puertos aleatorios en la interfaz local y elimina su proyecto Compose al terminar. Python verifica el certificado y la dirección IP antes de abrir Chrome con el certificado local autofirmado. Las claves no se incluyen en el repositorio.

Si se dispone de la referencia privada de la fase 3.7, ejecutar también lo siguiente.

```bash
python scripts/validar_docker_410.py --snapshot reports/fase3/qa37
```

Se montan los datos en modo de solo lectura y se copian los resúmenes de ejecución. La prueba simula el fallo de la última etapa de la demo en la copia del registro, exige el estado `failed`, comprueba que el resumen anterior se puede consultar y restaura el registro para verificar el estado `complete`. También exige HTTP 409 ante una revisión obsoleta. Esta prueba cubre la conservación de resultados intactos. Una interrupción durante la escritura de los propios Parquet o SQLite requeriría una prueba adicional y una estrategia de publicación atómica.

Las pruebas completas del navegador usan la vista previa descrita en el [manual web](../frontend/README.md). El trabajo de CI utiliza la demo y prescinde de las referencias privadas de Helsinki y BDG2.

## Resultados de la revisión local

La referencia de 3.7 conservó los resultados siguientes en la API v2.

| Fuente | Edificios | Horas comparables | Alertas |
|---|---:|---:|---:|
| Helsinki | 40 | 284.392 | 912 |
| BDG2 | 30 | 64.072 | 256 |
| Demo | 6 | 13.248 | 12 |

En Windows y en el contenedor Linux pasaron 181 pruebas por entorno. La cobertura de ramas y líneas medida en Windows para variables, API y deriva fue del 90,65 %. El cliente TypeScript regenerado desde el esquema OpenAPI del contenedor coincidió con el archivo local.

## Rendimiento observado

Tiempos de una pasada con Chrome en Docker Desktop a través de HTTPS, desde el inicio de la navegación hasta que aparece el componente comprobado. Helsinki abrió la sesión en frío. BDG2 y la demo reutilizaron el navegador. Los tiempos dependen de la máquina y de la carga concurrente.

| Vista | Helsinki | BDG2 | Demo |
|---|---:|---:|---:|
| Resumen | 2.035 ms | 338 ms | 218 ms |
| Modelos | 849 ms | 223 ms | 101 ms |
| Deriva | 842 ms | 326 ms | 217 ms |
| Calidad | 837 ms | 215 ms | 219 ms |

En Helsinki, el mapa horario de ED-005 apareció a los 1.872 ms y la explicación SHAP del episodio 64 a los 1.867 ms. La página de alertas tardó 325 ms. Consumo, Comparar y Anomalías omiten la consulta global de la cartera. La prueba comprueba que entrar en consumo y anomalías no genera peticiones al resumen.

Con gzip, Chrome registró 369.231 bytes de JavaScript y CSS frente a 948.480 bytes descomprimidos en el recorrido de las tres fuentes, una reducción del 61,1 %. La medición excluye las respuestas de datos de la API. Para estimar capacidad con varios usuarios haría falta una prueba de concurrencia independiente.
