# From the original capstone to EnerSight 2.0

[Back to EnerSight](../README.en.md) · [Español](EVOLUCION_20.md)

**Arnau Guerra i González** · Data engineering, machine learning and platform development

In the [original project](AUTORIA.md), I turned meter readings, weather and calendar data into reliable model features. I also handled exploratory analysis, testing and continuous integration. From v1.1 onwards, I pursued two questions. How much does better input data improve consumption estimates? What evidence helps someone decide whether to investigate an alert?

## What I changed

| Area | Original project · v1.0 | My work through 2.0 |
|---|---|---|
| Data | BDG2, 30 buildings from 2016–2017, and a synthetic demo | Added 40 Helsinki buildings covering 2024–2026. Kept each source’s models and results separate. |
| Quality | Cleaning and hourly feature validation | Detected changes in meter frequency and reconciled aggregated energy with daily totals before computing lagged features. |
| Features | 21 calendar, weather and historical features | Tested feature groups. Helsinki uses 26 features for education buildings and 25 for offices, with a fallback for missing weekly readings. |
| Models | Time-based comparison of a seasonal baseline, Ridge, Random Forest, XGBoost and Prophet | Tuned XGBoost for Helsinki on quarterly splits, tested sensitivity to random seeds and added TreeSHAP explanations. |
| Alerts | Thresholds by building and day type | Corrected the error scale when switching models. Added seasonal calibration, review indicators and threshold simulation for Helsinki. |
| Application | Streamlit, Plotly and a key-protected REST API | Built API v2 and a React client with six sections, three languages, keyboard navigation and CSV export. |
| Operations | Docker Compose, Nginx and Python tests | Integrated both interfaces over HTTPS and added checks for API contracts, browser behaviour, accessibility and the latest pipeline run. |

## Three decisions I tested

### 1. Correcting alert thresholds before tuning the models

The dashboard reused the winning model’s error standard deviation even when the user selected another model. I held **450,421 validation and test predictions** fixed on BDG2. Using XGBoost’s own error scale changed its alert count from 285 to 248. Ridge, the original winner, retained all 256 episodes. [Model comparison](FASE_1_BDG2.md)

### 2. Separating the effect of cleaning from changes in the sample

Excluding disputed days can also remove difficult hours from the evaluation. To isolate the impact, I compared XGBoost on **284,101 matched Helsinki observations** on Windows. Median CV(RMSE) fell from 19.07% to 18.34%, with improvements in 34 of 40 buildings. This experiment used its own sample and environment. [Quality control](CONTROL_HELSINKI.md)

### 3. Investigating one large error and measuring the overall result

At 11:00 on 18 November 2026, ED-018 used **79.61 kWh**. With the previous week’s reading missing, XGBoost estimated 189.13 kWh. Substituting the available median for the same weekday and hour over the previous four weeks produced an estimate of **87.33 kWh**. This comparison changes one input while holding the model fixed. [ED-018 analysis](EXPLICABILIDAD_35.md)

For the integrated Docker evaluation, I compared the same **284,392 Helsinki observations** across [v1.2](VALIDACION_FASE_2.md) and [v1.3](INTEGRACION_37.md). With revised features, model tuning and the weekly fallback, median CV(RMSE) fell from 18.04% to 15.83%, a **2.21 percentage point** reduction. Recalibration and updated residuals yielded 912 alerts compared with 1,184 previously. Measuring false positives would require labelled incidents.

## What version 2.0 adds

The platform preserves the v1.3 estimates. For ED-005, a user can open an episode from the overview, inspect the calendar contribution and review hourly residuals. Threshold simulation shows how a different setting would affect alerts while keeping the official record intact. [Architecture](img/architecture-en.png) · [Local validation and performance](INTEGRACION_410.md)

## Project history

[Original capstone](AUTORIA.md) · [Corrections in v1.1](FASE_1_BDG2.md) · [Data sources in v1.2](VALIDACION_FASE_2.md) · [Models in v1.3](INTEGRACION_37.md) · [2.0 client code](../frontend/src)

The [original credits](AUTORIA.md) document each DataMakers contributor’s role at Institut Obert de Catalunya. Both the capstone and my subsequent development used AI-assisted tools.
