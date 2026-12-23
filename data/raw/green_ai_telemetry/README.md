# data/raw/green_ai_telemetry (Bronze — Green AI Data Center Telemetry)

Descarga de Fase 1 (PoC Motor 2). **Sin validar:** todo pasa por
`ml-engine/scripts/silverize_green_ai.py` antes de llegar a `data/silver/`.

| Campo | Valor |
|-------|-------|
| Fuente | Kaggle — `deeplumiere/green-ai-data-center-telemetry-dataset` |
| URL | https://www.kaggle.com/datasets/deeplumiere/green-ai-data-center-telemetry-dataset |
| Licencia | MIT (gate `productivo` en `core/licenses.json` → `green_ai_telemetry`) |
| Atribución requerida | Sí — copyright del dataset original + aviso de licencia MIT en el producto/repositorio |
| Descarga | `kaggle datasets download -d deeplumiere/green-ai-data-center-telemetry-dataset -p data/raw/green_ai_telemetry` (requiere `~/.kaggle/kaggle.json`) |
| Archivos | `green_ai_datacenter.csv` (10 000 × 15), `dataset_metadata.json`, `dataset_summary.txt`, `correlation_matrix.csv`, `.zip` original |

Notas de lectura:

- `datacenter_region` incluye el valor literal `NA` (North America): leer con
  `keep_default_na=False` o pandas lo convierte en NaN (lo hace el loader de
  silverize).
- El dataset **no trae** humedad, temperatura exterior ni punto de rocío, y su
  propia metadata lo describe como sintético: no sirve para el MAE de punto de
  rocío del gate de Fase 1 (ver `ml-engine/PHASE1_REPORT.md`).

Los archivos de este directorio quedan sin trackear (son data descargable con
el comando de arriba); el Parquet validado en `data/silver/` sí se versiona.
