# Fase 1 (PoC Motor 2 — ML) — Informe de terminado (wt-ml, `feat/ml-models`)

## 1. Evidencia: pytest en verde

```
$ python -m pytest tests -q
61 passed in 59.04s      (exit code 0)
```

Incluye los 29 tests de contratos de Fase 0 (`tests/contracts_test.py`) + 32
tests nuevos de Fase 1 (`tests/ml_physics_test.py`, `tests/ml_economizer_test.py`,
`tests/ml_pue_test.py`, `tests/ml_pipeline_test.py`).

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

## 5. Qué falta para correr con datos reales (gate Fase 1)

1. Que wt-ingestion baje SMN (CC BY 4.0) y Green AI Telemetry (MIT) y wt-batch
   deje tablas validadas en `data/silver/` con columnas
   `timestamp/zone/temp_c/rh_pct` (clima) y
   `timestamp/zone/it_load_kw/cooling_power_kw/outdoor_temp_c/rh_pct` (telemetría):
   `load_climate(allow_synthetic=False)` ya las toma sin cambiar el pipeline.
2. Cargar Green AI Telemetry en silver y re-correr `python -m ml_engine.train`
   para cerrar el gate: **MAE de punto de rocío dentro de umbral con ese
   dataset** (hoy queda `pending`, umbral provisorio 0.5 °C).
3. Recalcular el umbral y el flag de confianza contra datos argentinos reales
   para bajar `domain_shift` (Green AI es de EEUU; falta telemetría del design
   partner en MMP/PMF).
4. Validar el PUE estimado contra `pue` medido de la telemetría real y
   re-calibrar `PUEConfig` (COP, overhead, fracciones de ventiladores).
