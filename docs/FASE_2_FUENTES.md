# Fase 2 · Selección de datos de consumo eléctrico

Propuesta para el piloto de EnerSight 1.2. Se conserva BDG2 como referencia.
Las muestras de exploración se guardaron fuera de Git en `reports/fase2/`.

## Helsinki · primera opción

La [selección de 40 edificios](HELSINKI_SELECCION.md) amplía el sondeo inicial
de dos escuelas descrito a continuación.

Fuente municipal [Helsingin kaupungin palvelukiinteistöjen energiankulutustietoja](https://avoindata.suomi.fi/data/sv/dataset/helsingin-kaupungin-palvelukiinteistojen-energiankulutustietoja),
Helsingin kaupunkiympäristön toimiala, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Los recuentos siguientes son cálculos propios sobre la [API Nuuka](https://helsinki-openapi.nuuka.cloud/swagger).

La consulta Property/List devolvió 1.809 propiedades. Una propiedad puede
agrupar varios edificios. Comprobé con Property/Search que estas dos tenían
exactamente un elemento en buildings y uso educativo. Se consultó
EnergyData/Hourly/ListByProperty con Customer=Helsinki, Record=LocationName,
SearchString igual al nombre completo y ReportingGroup=Electricity.
Cada intervalo anual incluye su extremo final en la respuesta. Se excluyó
el primer instante del año siguiente al contar las horas.

| Escuela | Superficie declarada | 2023 | 2024 | 2025 | Cobertura 2024–25 |
|---|---:|---:|---:|---:|---:|
| 4172 Ressun peruskoulu | 8.699 m² | 7.759 | 8.783 | 8.757 | 99,98 % |
| 4111 Keinutien ala-asteen koulu | 6.807,5 m² | 7.646 | 8.778 | 8.757 | 99,95 % |

El denominador es 17.544 horas de calendario entre 2024 y 2025. Se cuentan
marcas únicas con valor en kWh, incluidos ceros. Keinutien tiene 52 ceros
en esos dos años. Falta revisar su significado y confirmar el huso horario,
ya que las marcas carecen de desplazamiento UTC explícito.

Se consultó también hasta el 1 de diciembre de 2026. A partir del 1 de mayo
a las 03:00 aparecen cuatro registros por hora. En Ressun, 4,37 + 4,26 +
4,26 + 4,23 = 17,12 kWh, igual al valor horario anterior. Para la serie horaria
se propone sumar los cuatro cuartos solo si están completos, conservar los
originales y marcar huecos. Contrastar totales con el endpoint diario antes
de entrenar. Verificar los cambios de hora y el sentido de cada intervalo.

Propuesta de evaluación: entrenar en 2024, validar en 2025 y reservar enero
a noviembre de 2026 para una prueba temporal, informando por separado del
periodo con cuartos de hora. Ampliar a más escuelas tras validar cobertura,
ceros, unidades y metadatos. Incorporar el calendario finlandés y contrastar
las observaciones del [Instituto Meteorológico Finlandés](https://en.ilmatieteenlaitos.fi/open-data-questions).

## Alternativas

* [COLLECTiEF, Ålesund](https://zenodo.org/records/18370400), CC BY 4.0.
  Se extrajeron únicamente los siete CSV de contadores del ZIP mediante
  peticiones parciales y se verificó su CRC. Entre enero de 2023 y marzo de
  2025, sobre 19.704 horas de calendario, la columna main tiene 19.583 valores
  en B04, 19.224 en B05 y 17.878 en B01. B02 carece de valores en 2024 y
  2025. Confirmar unidades y convención temporal antes de comparar países.
* [UIB, Son Lledó](https://data.mendeley.com/datasets/yxjjtppg6j/1), CC BY 4.0.
  La ficha declara 23.376 marcas horarias de enero de 2023 a agosto de 2025.
  La demanda corresponde al campus agregado. Útil como caso independiente.
* [ETSIT, UPM](https://zenodo.org/records/19006030), CC BY 4.0. El archivo
  Energy_stats_buildingA&C_2026.csv contiene 23.555 filas del edificio A y
  54.960 del C entre el 20 de febrero y el 5 de marzo de 2026. Son medidas
  eléctricas por sensor, aproximadamente cada cinco minutos. Para obtener
  energía hay que validar escalas, integrar potencia y evitar doble conteo.
* [UPC, Sirena](https://www.mdpi.com/2075-5309/16/21/4437), estudio de 2025
  publicado en 2026. Datos horarios disponibles previa solicitud a los autores.
  Dos contadores agrupan centros. Quedan por confirmar años adicionales,
  correspondencia con edificios y condiciones de reutilización.
