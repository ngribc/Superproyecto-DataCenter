# Fase 1 (PoC Motor 2 — ML) — Informe de terminado (wt-ml, `feat/ml-models`)

## 1. Evidencia: pytest en verde

```
$ python -m venv .venv
$ .venv/Scripts/python -m pytest tests -q
82 passed in 46.45s      (exit code 0)
```

> Nota de entorno: el Python global de la máquina lo comparten los tres
> worktrees y quedó con `pytest 7.4.3` incompatible con `pytest-asyncio 0.24`
> (`ImportError: cannot import name 'FixtureDef'`), así que el gate se corre en
> el venv aislado `.venv/` (pytest 8.3.5, pandas 3.1.2, pandera 0.37.1,
> scikit-learn 1.10.0, joblib 1.6.0, pyarrow 27.0.0; `.venv/` está en
> `.gitignore`). Los artefactos de `artifacts/0.1.0/` se regeneraron con ese
> venv para que el `model.joblib` sea descargable en él.

Desglose: 32 tests de contratos/licencias de Fase 0 (`tests/contracts_test.py`,
ahora con la muestra y el registro del contrato real) + 32 tests de Fase 1 sobre
fixtures (`tests/ml_physics_test.py`, `tests/ml_economizer_test.py`,
`tests/ml_pue_test.py`, `tests/ml_pipeline_test.py`) + 7 tests del dataset real
en Silver (`tests/ml_green_ai_silver_test.py`) + 11 tests de los dos contratos
de Green AI (`tests/green_ai_contract_test.py`).

## 2. Archivos creados

| Archivo | Qué hace |
|---------|----------|
| `ml-engine/ml_engine/physics.py` | Punto de rocío Magnus/Tetens, vapor saturado/real, razón de humedad y entalpía (ASHRAE) |
| `ml-engine/ml_engine/zones.py` | Zonas Neuquén/Patagonia, Rosario/Litoral, Buenos Aires + entalpía exterior por zona (diseño verano/invierno) |
| `ml-engine/ml_engine/economizer.py` | Ventana de economizer: `free_cooling` / `mixed` / `mechanical`, con histesis, permanencia mínima y guardas (punto de rocío alto, congelación, calor extremo) |
| `ml-engine/ml_engine/pue.py` | PUE estimado por modo + temperatura exterior (COP degradado), series y resumen |
| `ml-engine/ml_engine/schemas.py` | Contratos Pandera de clima y telemetría (Silver), estrictos |
| `ml-engine/ml_engine/loaders.py` | Interfaz de carga única: `data/silver/` primero, fixtures solo con `allow_synthetic=True`, **niega `data/raw/`** |
| `ml-engine/ml_engine/synthetic.py` | Generador determinista de fixtures (semilla fija) |
| `ml-engine/ml_engine/train.py` | CV temporal, modelo de residuos, export de artefactos, CLI `python -m ml_engine.train` |
| `ml-engine/scripts/make_fixtures.py` | Regenera `tests/fixtures/*.csv` |
| `ml-engine/artifacts/0.1.0/{metrics.json,model.joblib,manifest.json}` | Métricas y modelo versionados |
| `tests/fixtures/synthetic_climate_3zones.csv` (26 280 filas) | Fixture de clima horario 2025, 3 zonas, **marcada `synthetic=True`** |
| `tests/fixtures/synthetic_dc_telemetry.csv` (2 160 filas) | Fixture de telemetría DC Q1-2025, **marcada `synthetic=True`** |
| `tests/fixtures/README.md` | Deja explícito que nada de ese directorio es data productiva |
| `tests/ml_physics_test.py`, `tests/ml_economizer_test.py`, `tests/ml_pue_test.py`, `tests/ml_pipeline_test.py` | Tests de Fase 1 |
| `tests/conftest.py` (editado) | Agrega `ml-engine/` al `sys.path` |
| `ml-engine/README.md` (editado) | Documentación de la Fase 1 |

Segundo pase (cierre de gate con datos reales):

| Archivo | Qué hace |
|---------|----------|
| `ml-engine/scripts/silverize_green_ai.py` | Único punto que toca `data/raw/`: valida el CSV de Kaggle con Pandera y escribe Silver + sidecar de lineage MIT |
| `ml-engine/ml_engine/schemas.py` (editado) | `GreenAiTelemetrySilverSchema` (esquema real medido, 15 columnas, estricto) |
| `ml-engine/ml_engine/loaders.py` (editado) | `load_green_ai_telemetry()` desde Silver; `data/raw/` sigue prohibido |
| `ml-engine/ml_engine/train.py` (editado) | Nota de `gate_fase1.pending` actualizada con la ruta real (SMN observado) |
| `data/silver/green_ai_dc_energy_efficiency.parquet` + `.parquet.meta.json` | 10 000 filas validadas + lineage (`source`, `license: MIT`, `attribution_required`, `ingested_at`) |
| `data/raw/green_ai_telemetry/README.md` | Procedencia, licencia MIT, comando de descarga y gotcha de la región `NA` (archivos de datos sin trackear) |
| `tests/ml_green_ai_silver_test.py` | 7 tests: validación Silver, lineage MIT, protección de `raw`, hallazgos de esquema |

Merge de Fase 0 hecho en local (`git merge N2026-2027/wt-fase0`, fast-forward a
`0fd21b9`). Docs base (`README.md`, `DataCenterDatasets.MD`,
`VariablesProjectManagent.md`, `prompt.md`, `.kilo/`) copiados desde el repo
principal y **dejados sin trackear** (les corresponde al Arquitecto/Integrador).

## 3. Cómo funciona la validación cruzada temporal

`ml_engine.train.TimeSeriesCV(n_splits=5, min_train_frac=0.4)`:

- las muestras se ordenan por `timestamp` (**sin shuffle**, jamás se mezcla
  futuro con pasado);
- el primer 40 % de la serie es la ventana inicial de entrenamiento y nunca
  se testea;
- el restante se parte en 5 **bloques contiguos**; el fold *i* entrena con
  todo el pasado (ventana **expansiva**) y evalúa solo el bloque siguiente;
- se verifica en test que `max(train) < min(test)`, que los bloques de test
  son contiguos y cubren todo el futuro, y que el train crece fold a fold.

Se compara el baseline físico Magnus/Tetens contra un GradientBoosting que
aprende el **residuo** sobre Magnus (features: T, HR, hora y mes cíclicos).
Métrica reportada: MAE de punto de rocío en °C — global, por fold y por zona.

Resultado con fixtures: **MAE aprendido 0.1192 °C vs. baseline Magnus
0.1188 °C** (umbral del gate: 0.5 °C → pasa, `status = provisional_synthetic`).
Con ground truth sintético = Magnus + ruido blanco, no hay señal que el modelo
aprenda por sobre la física: el valor real del modelo aprendido se mide recién
con telemetría real.

## 4. Métricas y modelo versionados

`ml-engine/artifacts/0.1.0/`:

- `metrics.json` — validación (estrategia, `shuffle: false`, 5 folds), métricas
  por modelo/fold/zona, **ventana de economizer por zona** (p. ej. Neuquén:
  48.7 % free cooling / 31.7 % mixed / 19.5 % mechanical; Buenos Aires:
  26.2 % / 9.3 % / 64.4 %), PUE medio estimado (Neuquén 1.147, Rosario 1.223,
  Buenos Aires 1.228), `gate_fase1` y `confidence` (`flag: low`,
  `domain_shift: true` con motivos).
- `model.joblib` — pipeline + metadata (versión, fuente de datos, MAE, flag).
- `manifest.json` — SHA-256 de los archivos + notas de licencia/atribución
  (Green AI MIT, SMN CC BY 4.0).

Reproducción: `cd ml-engine && python -m ml_engine.train` (determinista).

## 5. Cierre del gate con datos reales (Fase 1)

**Estado: NO CERRADO — bloqueado por falta de datos observados, no por
credenciales ni por código.** (Cierre aprobado por el coordinador: opción A.)

Qué se hizo en este segundo pase:

1. **Credenciales Kaggle presentes** (`~/.kaggle/kaggle.json` + CLI `kaggle`):
   no hizo falta inventar nada. Dataset descargado a
   `data/raw/green_ai_telemetry/` (procedencia y atribución MIT en el README
   de ese directorio; los archivos quedan sin trackear, se regeneran con el
   comando indicado).
2. **Cargado validado a Silver**: `ml-engine/scripts/silverize_green_ai.py`
   (único punto de `ml-engine` que toca `data/raw/`) valida con
   `GreenAiTelemetrySilverSchema` (Pandera, estricto) y escribe
   `data/silver/green_ai_dc_energy_efficiency.parquet` (10 000 filas, 0 nulos)
   + `...parquet.meta.json` con los tags de lineage (`source`, `license: MIT`,
   `attribution_required: true`, `ingested_at`, `lineage`). Lectura posterior
   solo por `load_green_ai_telemetry()` desde Silver.
3. **Intento de entrenamiento real**: `train_and_export(allow_synthetic=False)`
   → `NoValidatedDataError`: no hay clima observado (temperatura/humedad/punto
   de rocío) en `data/silver/`, así que **el MAE real de punto de rocío no es
   computable** y los artefactos siguen en `0.1.0` sobre fixtures sintéticas
   (`gate_fase1.status = provisional_synthetic`).
4. **Tests**: `68 passed` en verde, incluidos 7 tests nuevos que fijan el
   hallazgo (esquema real vs contrato v1, región `NA` no perdida como NaN,
   atribución MIT, `ml-engine` sin tocar `data/raw/` en el loader).

### Por qué el gate no se puede cerrar con Green AI tal cual

| Problema | Detalle |
|----------|---------|
| Sin columnas de clima observado | Las 15 columnas son `server_type, cooling_type, datacenter_region, time_of_day, workload_intensity, cpu_utilization, memory_utilization, network_throughput_gbps, inlet_temperature_c, cooling_efficiency, power_consumption_kw, carbon_emission_kg, compute_cost_usd, pue, energy_efficiency_class`: **no hay humedad, ni temperatura exterior, ni punto de rocío, ni timestamp**. Hay temperatura *interior* (`inlet_temperature_c`), que no es la entrada del modelo. |
| Metadata del propio dataset | `dataset_metadata.json`: *"Synthetic dataset for data center energy efficiency experiments"* — no es telemetría observada. |
| Sin ground truth de rocío | Ningún dataset Kaggle del registro trae punto de rocío medido, así que un MAE contra fórmula de referencia no sería una medición independiente (opción B descartada por el coordinador). |
| Contrato Fase 0 no coincide | `core.contracts.GreenAiTelemetryV1` espera `timestamp, pue, it_load_kw, cooling_power_kw, total_power_kw[, outdoor_temp_c, humidity_pct]` con `extra="forbid"`: el archivo real lo rechaza (ver `tests/ml_green_ai_silver_test.py::test_core_contract_v1_does_not_match_real_dataset`). |

### Definición del gate para cerrarlo con datos observados

Gate de Fase 1 (re-definido para poder medirlo):

1. **Fuente**: clima horario **observado** del SMN (CC BY 4.0) — temperatura y
   humedad relativa observadas por estación/hora; punto de rocío observado si
   la fuente lo trae (el contrato `SmnClimaHorarioV1` ya prevé
   `punto_rocio_c` opcional).
2. **Ruta**: `ingestion-api/` (wt-ingestion) → `data/raw/` → validación
   Pandera en `batch-pipelines/` (wt-batch) → **`data/silver/`** con columnas
   `timestamp, zone, temp_c, rh_pct[, dew_point_c]` (esquema
   `ClimateSilverSchema`, ya implementado). *Esa ingesta la pide el
   coordinador a Data Center Ingesta.*
3. **Ejecución**: `cd ml-engine && python -m ml_engine.train` con
   `allow_synthetic=False` → CV temporal sin shuffle (5 folds, ventana
   expansiva) sobre datos reales.
4. **Umbral**: MAE de punto de rocío **≤ 0.5 °C** (`MAE_THRESHOLD_C`) en el
   conjunto de test temporal. Si `dew_point_c` observado no viene en la fuente,
   el MAE se mide contra el punto de rocío de referencia de la estación o se
   usa el baseline Magnus como truth solo si hay una segunda fuente
   independiente; sin eso, el gate queda **pendiente de medición**, no por
   defecto en verde.
5. **Artefactos**: re-versionar `ml-engine/artifacts/<version>/` con las
   métricas reales, `data.source = silver`, `confidence.flag` subido a
   `medium` y `domain_shift` recalibrado (los datos siguen siendo de EEUU/SMN,
   no de un design partner).

### Cambio de contrato (APLICADO en este worker — ver commit de Fase 1)

Aplicado en `core/contracts.py` sin romper el v1 (regla de versionado de
`CONTEXT.md`: sin breaking changes sin migración explícita):

- **Nuevo contrato `GreenAiTelemetryRealV1`** (clave
  `green_ai_telemetry_real`) con el esquema medido: `server_type,
  cooling_type, datacenter_region, time_of_day` (categóricos con `Literal`) y
  `workload_intensity, cpu_utilization, memory_utilization,
  network_throughput_gbps, inlet_temperature_c, cooling_efficiency,
  power_consumption_kw, carbon_emission_kg, compute_cost_usd, pue,
  energy_efficiency_class` con rangos.
- **`GreenAiTelemetryV1` queda intacto** (misma clave, mismos campos, mismo
  comportamiento): sigue describiendo la telemetría de DC con clima exterior
  que necesitará el Motor 2 en MMP/PMF. Las dos claves coexisten en
  `CONTRACTS` / `CONTRACT_VERSIONS`, ambas en `schema_version = "1"` (contrato
  nuevo, no V2: no hay payload previo que dejar de aceptar).
- **Cobertura de tests**: `tests/contracts_test.py` (registro y muestras de
  ambos), `tests/green_ai_contract_test.py` (acepta/rechaza cruzado, rangos,
  alineación con el esquema Pandera de Silver y las 10 000 filas reales
  validadas contra el contrato) y `tests/ml_green_ai_silver_test.py`.
- Ojo con la región `NA` (North America): cualquier conector debe leer el CSV
  con `keep_default_na=False`, o `NA` se pierde como NaN (3 990 filas).

