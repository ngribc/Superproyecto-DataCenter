# batch-pipelines

Worktree: `wt-batch` (agente Cline). Procesamiento medallion Bronze → Silver → Gold:

- `data/raw/` (Bronze, Parquet): solo checks de tipo.
- `data/silver/` (DuckDB/Parquet): limpieza, deduplicación, timestamps UTC, validación con Pandera contra `core/contracts.py`.
- `data/gold/` (features de negocio): generación CAMMESA, tarifas GUMA por banda, PUE/WUE agregados, score de site selection — cada tabla con tags `source`, `license`, `attribution_required`, `ingested_at`.

Reglas (ver `CONTEXT.md`):

- Los datos con licencia desconocida/mixta nunca entran en estas rutas: solo `data/experimental/`.
- Cada dataset bronze llega con su tag de licencia y su contrato v1 de fuente antes de pasar a Silver.
