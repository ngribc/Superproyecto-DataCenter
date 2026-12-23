# ml-engine

Worktree: `wt-ml` (agente OpenCode). Modelos y simuladores:

- Motor 2 (beachhead): punto de rocío y entalpía exterior por zona (Neuquén/Patagonia, Rosario/Litoral, Buenos Aires), ventana de economizer, PUE estimado.
- Motor 1 (advisory): reglas de shifting de cargas contra CAMMESA + GUMA sobre cola sintética/mock.
- Motor 3 (advisory): simulador de Site Selection & FinOps (TCO, huella, WUE con SNIH/INA).

Reglas (ver `CONTEXT.md`):

- Lee de `data/gold/` (o `data/silver/` como mínimo), nunca de `data/raw/` ni de APIs externas: todo lo externo pasa por `api-gateway/`.
- Entrena con datasets de licencia productiva; los datasets en cuarentena (`data/experimental/`) no entrenan modelos del producto comercial.
- Flag de confianza en modelos entrenados con Green AI Telemetry (datos de EEUU, shift de dominio).

---

## Fase 1 (PoC Motor 2, TRL 3) — implementado en `ml_engine/`

```
ml-engine/
  ml_engine/
    physics.py      Magnus/Tetens: punto de rocío, vapor, razón de humedad, entalpía
    zones.py        3 zonas del plan + entalpía exterior por zona
    economizer.py   ventana de economizer (free_cooling / mixed / mechanical) con
                    histesis, permanencia mínima y guardas de seguridad
    pue.py          PUE estimado en función del modo y la temperatura exterior
    schemas.py      contratos Pandera de las tablas validadas (Silver)
    loaders.py      única interfaz de carga: data/silver/ primero; fixtures solo
                    con allow_synthetic=True; niega data/raw/
    synthetic.py    generador determinista de las fixtures (semilla fija)
    train.py        CV temporal + modelo de residuos + export de artefactos
  scripts/make_fixtures.py   regenera tests/fixtures/*.csv
  artifacts/<version>/       metrics.json + model.joblib + manifest.json
```

### Cómo funciona la validación cruzada temporal

`ml_engine.train.TimeSeriesCV`: **ventana expansiva, bloques contiguos, sin
shuffle** (nunca se mezcla futuro con pasado). Sobre n muestras ordenadas por
`timestamp`: el primer 40 % entrena siempre; el resto se divide en 5 bloques
contiguos; cada fold entrena con todo el pasado y testea el bloque siguiente.
Se reporta el MAE de punto de rocío (°C) del baseline Magnus/Tetens y del
modelo aprendido (GradientBoosting sobre el residuo de Magnus, features de
clima + hora/mes cíclicos), global, por fold y por zona.

### Artefactos versionados

`ml-engine/artifacts/0.1.0/`:

- `metrics.json` — métricas de CV, resumen de ventanas de economizer y PUE por
  zona, `gate_fase1` (umbral MAE 0.5 °C) y `confidence` (flag + `domain_shift`).
- `model.joblib` — pipeline entrenado + metadata (versión, fuente de datos, MAE).
- `manifest.json` — hashes SHA-256 de los archivos y notas de licencia/atribución.

Regenerar: `cd ml-engine && python -m ml_engine.train` (determinista, semilla 0).

### Estado de datos

Hoy todo el entrenamiento sale de **fixtures sintéticas** (`tests/fixtures/`,
marcadas con columna `synthetic` y su propio README): `data/silver/` está vacío.
La interfaz `load_climate()/load_telemetry()` ya está preparada para enchufar
las tablas validadas de wt-batch en `data/silver/` sin cambiar el pipeline.

**Gate Fase 1 pendiente:** MAE dentro de umbral con el dataset productivo
*Green AI Data Center Telemetry* (MIT) cargado en `data/silver/`; el gate actual
es `provisional_synthetic` con `confidence.flag = low` y `domain_shift = true`.
