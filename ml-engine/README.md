# ml-engine

Worktree: `wt-ml` (agente OpenCode). Modelos y simuladores:

- Motor 2 (beachhead): punto de rocío y entalpía exterior por zona (Neuquén/Patagonia, Rosario/Litoral, Buenos Aires), ventana de economizer, PUE estimado.
- Motor 1 (advisory): reglas de shifting de cargas contra CAMMESA + GUMA sobre cola sintética/mock.
- Motor 3 (advisory): simulador de Site Selection & FinOps (TCO, huella, WUE con SNIH/INA).

Reglas (ver `CONTEXT.md`):

- Lee de `data/gold/` (o `data/silver/` como mínimo), nunca de `data/raw/` ni de APIs externas: todo lo externo pasa por `api-gateway/`.
- Entrena con datasets de licencia productiva; los datasets en cuarentena (`data/experimental/`) no entrenan modelos del producto comercial.
- Flag de confianza en modelos entrenados con Green AI Telemetry (datos de EEUU, shift de dominio).
