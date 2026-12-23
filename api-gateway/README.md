# api-gateway

FastAPI + colas de tareas. Única puerta de salida hacia afuera del núcleo:

- Expone los 3 motores (advisory en MVP/MMP): ventanas de economizer + PUE, shifting de cargas, site selection.
- Adaptadores de actuation del Motor 2 solo en MMP, con modos dry-run → canary → kill-switch y human-in-the-loop.
- Prohibido hasta PMF con design partner firmado: actuation directa a un DC ajeno.

Reglas (ver `CONTEXT.md`): el ML no llama APIs externas ni expone datasets directamente; las tablas Gold se exponen con sus tags de licencia y atribución.
