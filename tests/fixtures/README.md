# tests/fixtures — datos SINTETICOS de desarrollo

**Ningun archivo de este directorio es data productiva.** Son series sinteticas
generadas con semilla fija por `ml_engine.synthetic` (ver
`ml-engine/scripts/make_fixtures.py`) para desarrollar y testear `ml-engine/`
mientras no existan tablas validadas en `data/silver/`.

| Archivo | Contenido | Marca |
|---------|-----------|-------|
| `synthetic_climate_3zones.csv` | Serie horaria sintetica 2025 (temp, HR, punto de rocio) de las 3 zonas del plan | columna `synthetic=True` |
| `synthetic_dc_telemetry.csv` | Telemetria DC sintetica 2025-Q1 (carga IT, potencia de frio, clima exterior) | columna `synthetic=True` |

Reglas:

- `ml-engine` **no** lee `data/raw/`; la fuente productiva es `data/silver/`
  (contratos Pandera / `core/`), validada por `ml-engine.ml_engine.loaders`.
- Cuando exista data real en `data/silver/`, los tests de pipeline pasan a usarla
  (`load_climate(allow_synthetic=False)`); la interfaz de carga no cambia.
- El ground truth de punto de rocio es Magnus/Tetens + ruido gaussiano
  (sigma = 0.15 K): sirve para validar la CV temporal, no para afirmar precision
  real. El gate definitivo de Fase 1 se mide con Green AI Telemetry (MIT).
