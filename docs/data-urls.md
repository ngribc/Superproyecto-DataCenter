# Auditoría de URLs de datos — Fase 0

Registro de las URLs de datos citadas en `README.md`, `DataCenterDatasets.MD` y en el plan `.kilo/plans/1797978537939-ecogrid-pmf-mmp-trl.md`.

> **Estado: solo registro.** En Fase 0 no se descargó ningún dataset (sin descargas masivas, sin `data/` productiva). El campo "estado" es **hipotético**: la verificación HTTP real y la primera ingesta de deltas horarios corresponden a la Fase 1 (`ingestion-api/`).

## datos.gob.ar (Argentina Datos)

| Dataset | URL | Licencia (declarada) | Estado |
|---------|-----|----------------------|--------|
| Matriz energética CAMMESA | https://datos.gob.ar/dataset?tags=CAMMESA | CC BY 4.0 | No descargado — verificar recurso concreto + formato (CSV/JSON) en Fase 1 |
| Clima horario SMN | https://www.datos.gob.ar/dataset?tags=humedad | CC BY 4.0 | No descargado — identificar el recurso horario por estación; fallback a snapshot CSV |
| Demanda GUMA (Sec. Energía) | https://www.datos.gob.ar/sq/dataset?groups=ener&tags=CAMMESA | CC BY 4.0 | No descargado — la URL usa la forma `/sq/` citada en el dataset doc; confirmar redirección en Fase 1 |
| Disponibilidad de Agua | https://datos.gob.ar/es_AR/dataset/ambiente-disponibilidad-agua | CC BY 4.0 | No descargado — CSV/geoespacial, uso en Gold (Motor 3) |

## Agua / hidrología (sitios oficiales)

| Dataset | URL | Licencia (declarada) | Estado |
|---------|-----|----------------------|--------|
| SNIH — Sistema Nacional de Información Hídrica | https://snih.hidricosargentina.gob.ar/ | CC (atribución) | No descargado — descarga directa (CSV/tablas) desde la Subsecretaría de Recursos Hídricos; confirmar endpoint en Fase 1 |
| Alerta Hidrológica INA (SIyAH) | https://alerta.ina.gob.ar/ | Público estatal + atribución | No descargado — API/servicios interoperables (GeoServer, GeoJSON, CSV); verificar endpoint en Fase 1 |
| Portal BINAS | https://www.argentina.gob.ar/servicios/binas | Público nacional | No descargado — URL de referencia asumida (el README no incluye enlace); verificar en Fase 1 |

## Kaggle

| Dataset | URL | Licencia (declarada) | Estado |
|---------|-----|----------------------|--------|
| Green AI Data Center Telemetry (DeepLumiere) | https://www.kaggle.com/datasets/deeplumiere/green-ai-data-center-telemetry-dataset | MIT | No descargado — productivo (PoC Motor 2 / ML); incluir copyright + MIT en el producto |
| Global Data Centre Energy Footprints (TheDevastator) | https://www.kaggle.com/datasets/thedevastator/global-data-centre-energy-footprints | CC0 1.0 | No descargado — productivo (benchmark TCO/carbono) |
| Cooling Tower Optimization (Ziya07) | https://www.kaggle.com/datasets/ziya07/cooling-tower-optimization-dataset | No especificada / mixta | **CUARENTENA** — `data/experimental/` hasta revisar la Data Card; sin descarga autorizada para producto |
| Data Center Cold Source Control (Programmer3) | (Kaggle, Programer3 — sin URL en los docs) | No especificada / mixta | **CUARENTENA** — `data/experimental/`; la URL del dataset falta en los docs originales, hay que ubicarla antes de cualquier uso |

## Notas de auditoría

- Ninguna URL fue descargada ni verificada en Fase 0; el estado de cada fila es hipotético y debe confirmarse (HTTP + formato + licencia efectiva) antes de escribir un conector.
- Todo conector de Fase 1 debe respetar `core/licenses.json`: solo datasets con `gate: productivo` llegan a `data/raw/`; los dos Kaggle en cuarentena quedan fuera de rutas productivas.
- La ingestión es por deltas horarios (no históricos completos) y con fallback a snapshot CSV si la API institucional cambia.
