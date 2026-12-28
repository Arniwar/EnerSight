# Selección de edificios de Helsinki

Fuente: [Helsingin kaupungin palvelukiinteistöjen energiankulutustietoja](https://avoindata.suomi.fi/data/sv/dataset/helsingin-kaupungin-palvelukiinteistojen-energiankulutustietoja),
Helsingin kaupunkiympäristön toimiala (Ciudad de Helsinki), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Consulta del 20 de diciembre de 2026 mediante la [API Nuuka](https://helsinki-openapi.nuuka.cloud/swagger).
EnerSight filtró las fichas, convirtió lecturas a horas y calculó los indicadores
del [inventario seleccionado](helsinki_seleccion.csv). La ciudad no ha evaluado esta selección.

## Resultado

De 79 propiedades con series consultadas, 56 superaron los filtros. Se eligieron
36 edificios educativos y las cuatro oficinas aptas. Los otros 16 quedan como
[reservas](helsinki_reservas.csv). De las 23 exclusiones, 15 corresponden a
códigos con varias series, dos a usos inconsistentes, cinco a interrupciones
largas y cobertura insuficiente y una a 209 horas consecutivas a cero.

| Período | Horas con dato | Horas posibles | Cobertura |
|---|---:|---:|---:|
| 2024 | 351.275 | 351.360 | 99,976 % |
| 2025 | 350.297 | 350.400 | 99,971 % |
| Enero–noviembre de 2026 | 320.364 | 320.640 | 99,914 % |
| Total | 1.021.936 | 1.022.400 | 99,955 % |

De las horas presentes, 205.344 se reconstruyeron con cuatro intervalos de
15 minutos. Hay 145 horas a cero, con rachas de hasta siete. Kallion virastotalo
(1862) presenta el hueco mayor, 54 horas. No imputar ese tramo para evaluar
predicciones. La muestra está orientada al sector educativo y las cuatro oficinas
no bastan para generalizar los resultados a todo el mercado de oficinas.

## Alcance

El municipio publica datos del contador principal de cada propiedad. Se limita el
piloto a propiedades con un único edificio en el catálogo. Esto reduce la ambigüedad
del suministro, aunque no certifica que el contador alimente exclusivamente ese
edificio. Se conserva el identificador municipal de edificio para volver a consultar
la serie. Un uso educativo puede incluir otras actividades en el mismo inmueble.

Se consultaron las categorías EducationalInstitution y Office mediante Property/Search.
De 333 fichas, 226 tenían cero o más de un edificio, 10 se identificaban como inactivas,
17 tenían un uso ausente o distinto del buscado y una carecía de metadatos necesarios.
Quedaron 79 códigos distintos con grupo de electricidad. Se comprobó también el uso
del edificio individual. Se apartan las respuestas con más de un nombre de propiedad
para evitar sumar un mismo contador dos veces.

## Criterios del piloto

* Período común desde el 1 de enero de 2024 hasta el 30 de noviembre de 2026.
  Se excluyó 2023 por los huecos detectados en el sondeo inicial. Cada serie tiene
  25.560 horas posibles según el reloj publicado (8.784, 8.760 y 8.016).
  Las marcas no llevan desplazamiento UTC explícito. Queda por resolver el
  tratamiento de los cambios de hora antes de cruzarlas con meteorología.
* Se verifica la unidad kWh, el grupo Electricity, la identidad de la propiedad,
  las coordenadas y la ausencia de duplicados, negativos y marcas fuera de la
  rejilla de 15 minutos. Cuatro intervalos completos se suman. No se imputan huecos.
  Desde el 1 de mayo de 2026 a las 03:00 se exigen cuatro lecturas por hora.
  Antes de esa transición, los días con al menos 12 horas con subintervalos se
  tratan como cuartohorarios. En el resto, se exige la hora en punto o cuatro
  cuartos completos. Los días de transición requieren revisión si cambia la fuente.
* Se contrastó la suma con EnergyData/Daily/ListByProperty del 29 de abril al
  3 de mayo de 2026 para Koskelan (1608) y Töölön (1716). Los diez totales coinciden
  a la precisión de las lecturas. Es una comprobación puntual.
* Mínimo del 98 % en cada tramo anual, máximo de 72 horas seguidas ausentes,
  hasta un 1 % de ceros entre las horas presentes, sin rachas de 24 horas a cero
  ni de 48 horas con idéntico consumo. Son umbrales de selección de EnerSight.
  Los ceros no se borran ni se interpretan automáticamente como averías.
* Se reservan plazas para las oficinas aptas, menos numerosas. Dentro de cada
  clase se prioriza la cobertura del peor tramo, después el hueco máximo más corto
  y el menor número de ceros. El código resuelve empates. La selección usa la calidad
  de todos los años, por lo que la futura evaluación de 2026 será representativa
  de instalaciones con series completas, no del parque municipal entero.

## Reproducción

Con el entorno de EnerSight desde la raíz:

```powershell
.\.venv\Scripts\python.exe scripts/seleccionar_helsinki.py
```

La primera ejecución consulta la API. Para repetir el análisis sobre la caché local
añadir `--offline`. Usar `--cache reports/otra-muestra` para una consulta nueva.
La API puede revisar datos históricos. Los archivos `auditoria.csv` y `seleccion.csv`
se generan en la carpeta de caché, por defecto `reports/fase2/`. El inventario
de esta carpeta de documentación conserva la selección analizada sin las lecturas
originales. Las columnas de cobertura se expresan en porcentaje, los huecos y las
rachas en horas. La superficie procede de la ficha del edificio individual.
