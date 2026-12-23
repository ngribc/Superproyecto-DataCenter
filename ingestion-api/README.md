# ingestion-api

Worktree: `wt-ingestion` (agente Kilo). Conectores de fuentes externas:

- CAMMESA (matriz energética), SMN (clima horario), GUMA (demanda) — datos.gob.ar
- SNIH e INA (agua) — sitios oficiales

Reglas (ver `CONTEXT.md` y el plan en `.kilo/plans/`):

- Respetar los esquemas versionados de `core/contracts.py` (v1); si la fuente cambia, se versiona el contrato, no se rompe.
- Ingesta incremental: bajar solo deltas horarios, nunca reprocesar históricos.
- Sin registro de licencias en `core/licenses.json` no se baja nada; fuentes en cuarentena van a `data/experimental/`.
- Este módulo no habla con modelos ni con APIs externas de negocio: todo lo consume `api-gateway/` vía colas.
