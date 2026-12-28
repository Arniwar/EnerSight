# De la versión académica a EnerSight 2.0

[Volver a EnerSight](../README.md) · [English](EVOLUTION_20.md)

**Arnau Guerra i González** · Ingeniería de datos, aprendizaje automático y desarrollo de la plataforma

En la [versión académica](AUTORIA.md) me encargué de convertir lecturas, meteorología y calendario en variables fiables para los modelos. También preparé el análisis exploratorio, las pruebas y la integración continua. A partir de v1.1 amplié el proyecto para investigar dos preguntas. ¿Cómo cambia la estimación al mejorar los datos de entrada? ¿Qué necesita ver una persona para decidir si merece la pena investigar una alerta?

## Qué cambié

| Área | Base académica · v1.0 | Mi ampliación hasta 2.0 |
|---|---|---|
| Datos | BDG2, 30 edificios de 2016–2017, y demo sintética | Añadí 40 edificios de Helsinki de 2024–2026. Aislé resultados y modelos por fuente. |
| Calidad | Limpieza y validación de variables horarias | Detecté cambios de frecuencia y contrasté la energía agregada con el total diario antes de calcular retardos. |
| Variables | 21 variables de calendario, clima e histórico | Evalué grupos de variables. Helsinki utiliza 26 en educación y 25 en oficinas, con un respaldo para lecturas semanales ausentes. |
| Modelos | Comparación temporal con referencia estacional, Ridge, Random Forest, XGBoost y Prophet | Ajusté XGBoost para Helsinki con cortes trimestrales, analicé la sensibilidad a la semilla e incorporé explicaciones TreeSHAP. |
| Alertas | Umbrales según edificio y tipo de día | Corregí la escala del error al cambiar de modelo. En Helsinki añadí calibración estacional, indicios de revisión y simulación de umbrales. |
| Aplicación | Streamlit, Plotly y API REST con clave | Desarrollé la API v2 y el cliente React con seis secciones, tres idiomas, navegación por teclado y exportación CSV. |
| Operación | Docker Compose, Nginx y pruebas Python | Integré ambas interfaces bajo HTTPS y añadí comprobaciones de contratos, navegador, accesibilidad y estado del último lote. |

## Tres decisiones con resultados medibles

### 1. Corregir el cálculo de las alertas antes de ajustar modelos

El panel reutilizaba la desviación típica de los errores del modelo ganador aunque el usuario eligiera otro. Mantuve fijas las **450.421 predicciones** de validación y prueba de BDG2. Al aplicar a XGBoost su propia escala, el panel pasó de 285 a 248 alertas. Ridge, el ganador original, conservó sus 256 episodios. [Comparación por modelo](FASE_1_BDG2.md)

### 2. Separar el efecto de la limpieza del cambio de muestra

Excluir días dudosos también elimina horas difíciles de evaluar. Para medir qué parte de la mejora se mantenía, comparé XGBoost sobre **284.101 observaciones comunes** de Helsinki en Windows. El CV(RMSE) mediano bajó del 19,07 % al 18,34 % y mejoraron 34 de los 40 edificios. Esta prueba tiene su propia muestra y entorno. [Control de calidad](CONTROL_HELSINKI.md)

### 3. Investigar un error concreto y medir el resultado global

El 18 de noviembre de 2026 a las 11:00, ED-018 registró **79,61 kWh**. Al faltar la lectura de la semana anterior, XGBoost estimaba 189,13 kWh. Usar la mediana disponible de esa misma hora y día de las cuatro semanas anteriores dio **87,33 kWh**. Esta comparación mantiene fijo el modelo y cambia una entrada. [Análisis de ED-018](EXPLICABILIDAD_35.md)

En la evaluación integrada en Docker comparé las mismas **284.392 observaciones** de Helsinki entre [v1.2](VALIDACION_FASE_2.md) y [v1.3](INTEGRACION_37.md). Con los cambios de variables, ajuste y respaldo semanal, el CV(RMSE) mediano bajó del 18,04 % al 15,83 %, una diferencia de **2,21 puntos porcentuales**. La recalibración y los nuevos residuos dieron 912 alertas frente a 1.184. Para medir falsos positivos harían falta etiquetas de incidencias reales.

## Qué añade la versión 2.0

La nueva plataforma conserva las estimaciones de v1.3. En ED-005 se puede pasar del resumen a un episodio, consultar la contribución del calendario y examinar los residuos horarios. La simulación permite comprobar cómo afecta otro umbral sin modificar el registro oficial. [Arquitectura](img/architecture-es.png) · [Validación local y rendimiento](INTEGRACION_410.md)

## Trazabilidad

[Base académica](AUTORIA.md) · [Correcciones v1.1](FASE_1_BDG2.md) · [Fuentes v1.2](VALIDACION_FASE_2.md) · [Modelos v1.3](INTEGRACION_37.md) · [Código de la interfaz 2.0](../frontend/src)

El proyecto original de DataMakers en el IOC conserva sus [créditos y reparto de responsabilidades](AUTORIA.md). Tanto en la fase académica como en mi desarrollo posterior se utilizaron herramientas de asistencia con IA.
