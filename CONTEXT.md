# CONTEXT.md — EcoGrid DC Argentina

Contexto de arquitectura compartido por los tres worktrees de `prompt.md`:

| Worktree | Agente | Alcance |
|----------|--------|---------|
| `wt-ingestion` | Kilo Code | Conectores en `ingestion-api/` (CAMMESA, SMN, GUMA, SNIH, INA) |
| `wt-batch` | Cline | `batch-pipelines/` Bronze → Silver → Gold con Pandera |
| `wt-ml` | OpenCode | `ml-engine/` PUE/WUE, economizer windows, shifting, site selection |

**Anexo de referencia (obligatorio):** el plan completo de implementación está en
[`.kilo/plans/1797978537939-ecogrid-pmf-mmp-trl.md`](.kilo/plans/1797978537939-ecogrid-pmf-mmp-trl.md).
Este documento resume lo que cada worktree necesita saber para no pisarse; ante cualquier
duda de alcance o de gobernanza, manda el plan (anexo) y luego este contexto.

Estado actual: **Fase 0 (base y scaffold), TRL 1-2, MRL 1-3**. Todo el sistema está en
concepto: la documentación existe, el scaffold recién se crea y no hay código productivo
ni datos descargados.

---

## 1. Qué es el producto

Orquestador inteligente de cargas y refrigeración de data centers en Argentina, con tres
motores de decisión:

1. **Motor 1 — Carbon-Aware & Cost-Aware Workload Shifting**: cruza generación CAMMESA y
   bandas tarifarias GUMA con la cola de jobs pesados (advisory en MVP; actuation solo en MMP).
2. **Motor 2 — Free Cooling Predictivo por Región** (beachhead del MVP): cruza telemetría
   del DC con clima horario del SMN para calcular punto de rocío/entalpía y ventanas de
   economizer por zona (Neuquén/Patagonia, Rosario/Litoral, Buenos Aires), optimizando PUE.
3. **Motor 3 — Site Selection & FinOps**: simulador de TCO, huella de carbono y WUE por
   provincia (con SNIH/INA/Disponibilidad de Agua para penalizar zonas áridas).

La capa **quantum-ready** de `prompt.md` es solo visión/roadmap (narrativa en Site
Selection): sin código en MVP/MMP.

## 2. Decisiones resueltas (del plan, no se renegocian en los worktrees)

| Decisión | Opción seleccionada |
|----------|---------------------|
| Beachhead del MVP | Motor 2: Free Cooling Predictivo (solo datos abiertos estáticos: SMN CC BY 4.0, Green AI MIT) |
| Motores 1 y 3 en MVP | Modo advisory/simulación, sin actuation |
| Capa quantum | Solo visión/roadmap, sin código |
| Actuación real | Solo MMP, design partner firmado, dry-run → canary → kill-switch, solo Motor 2 |
| Alcance | Roadmap estratégico + scaffold (Fase 0) + 3 worktrees siguiendo `prompt.md` |

Decisiones aún abiertas (no bloquean Fase 0): modelo de precios exacto, lista de design
partners, y dashboard en Streamlit vs. estático.

## 3. Estructura del repositorio

```
Superproyecto Data Center/
  README.md                 (portfolio, único proyecto destacable)
  CONTEXT.md                (este documento — para los 3 worktrees)
  core/                     contratos Pydantic versionados, licenses.json, lineage registry
  ingestion-api/            wt-ingestion (kilo): conectores + deltas horarios
  batch-pipelines/          wt-batch (cline): Bronze→Silver→Gold, validación Pandera
  ml-engine/                wt-ml (opencode): PUE/WUE, economizer, shifting, site selection
  api-gateway/              FastAPI + colas de tareas; adaptadores dry-run/canary/kill-switch
  data/
    raw/                    Parquet crudo (bronze)
    silver/                 DuckDB/Parquet validados
    gold/                   features de negocio + lineage tags
    experimental/           datasets de licencia desconocida (cuarentena)
  tests/                    contratos, ingestión idempotente, golden datasets
  docs/                     roadmap, arquitectura, sección quantum-ready, auditoría de URLs
```

Cada worktree trabaja en su rama (`feat/ingestion`, `feat/etl-batch`, `feat/ml-models`) y
mergea hacia `master` sin tocar los docs originales (`README.md`, `prompt.md`,
`DataCenterDatasets.MD`, `VariablesProjectManagent.md`).

## 4. Contratos de datos (`core/contracts.py`)

- Un modelo Pydantic **por fuente, versión 1**: `CammresaMatrizEnergeticaV1`,
  `SmnClimaHorarioV1`, `GumaDemandaV1`, `SniHEstacionV1`, `InaAlertaHidrologicaV1`,
  `GreenAiTelemetryV1`. Registro en `CONTRACTS` / `CONTRACT_VERSIONS`.
- Regla de versionado: **sin breaking changes sin migración explícita**. Cualquier cambio
  que rechace payloads válidos hasta hoy (renombrar/eliminar campos, volver obligatorio un
  campo opcional) requiere una clase `V2` + migración documentada; agregar un campo
  opcional con default es compatible.
- Los contratos son estrictos (`extra="forbid"`): un cambio inesperado de la API
  institucional falla el contrato y va a **cuarentena en ingestión**, no a romper el modelo.
- Gate Fase 0: `pytest tests/contracts_test.py` en verde y `import core` OK.

## 5. Gobernanza de licencias (`core/licenses.json`)

Registro maestro dataset → origen → licencia → uso comercial → atribución requerida →
gate. Cubre el 100 % de los datasets de `README.md` y de la matriz del plan.

| Gate | Significado |
|------|-------------|
| `productivo` | Entra a `data/raw` → `data/silver` → `data/gold`; expone por API con atribución |
| `cuarentena-experimental` | Solo `data/experimental/`; sin producto comercial, sin API, sin entrenar |

- **Cuarentena vigente:** *Cooling Tower Optimization* (Kaggle/Ziya07) y *Data Center Cold
  Source Control* (Kaggle/Programmer3), ambos con licencia no especificada/mixta.
- Atribución obligatoria salvo CC0: `Global Data Centre Energy Footprints` no la requiere;
  el resto sí (CC BY 4.0 → citar fuente e indicar cambios; MIT → incluir copyright y
  licencia en el producto).
- Cada tabla en Gold lleva los tags: `source`, `license`, `attribution_required`,
  `ingested_at`, y referencia a sus tablas Silver/Bronze (lineage automático).
- **El registro de licencias es requisito previo a que `ingestion-api` baje datos.**

## 6. Dependencias entre ramas del diseño (árbol resuelto)

1. **Datos → ML**: `ml-engine` lee `data/gold/` (medallion cumplido), nunca `data/raw/` directamente.
2. **Ingesta → API**: nada habla con APIs externas por su cuenta; todo pasa por `api-gateway/` (FastAPI) + colas de tareas.
3. **Actuación → API**: actuation del Motor 2 solo vía adaptadores del gateway con dry-run/canary; prohibida hasta PMF con design partner firmado.
4. **Licencias → datos**: sin `core/licenses.json` al día, no se ingiere; fuentes "precaución" → `data/experimental/`.
5. **Portfolio → MVP**: el dashboard de los 3 motores es requisito de aceptación del MVP.

## 7. Convenciones de trabajo

- **Ingesta incremental**: solo deltas horarios; nunca reprocesar históricos completos (fallback a snapshot CSV si la API cambia).
- **Timestamps UTC** en Silver; validación con Pandera contra los contratos v1.
- **No romper otros worktrees**: los docs originales son de solo lectura; el código nuevo vive en tu directorio asignado.
- **Sin datos productivos en Fase 0**: no descargar datasets masivos; `docs/data-urls.md` es solo un registro de URLs.
- **Tests**: `python -m pytest tests/contracts_test.py` desde la raíz (gate de Fase 0); luego tests de ingestión idempotente y golden datasets en fases siguientes.

## 8. Roadmap y gates (resumen)

| Fase | TRL/MRL | Entrega | Gate |
|------|---------|---------|------|
| 0 — Base y scaffold | 1-2 / 1-3 | `CONTEXT.md`, scaffold, `core/licenses.json`, `docs/data-urls.md`, contratos v1 | `core/` importa, tests de contratos verdes, licencias cubren 100 % del README |
| 1 — PoC Motor 2 | 3 | conectores SMN + Green AI, batch Bronze→Silver, modelo de rocío/entalpía | MAE dentro de umbral, ventana de economizer reproducible en 3 zonas |
| 2 — MVP advisory | 4-5 | medallion completo, 3 motores por API, dashboard portfolio | ingest de deltas sin reprocesar histórico, lineage + atribución automatizados |
| 3 — MMP | 6-7 / ≥6 | actuation Motor 2 con design partner (dry-run/canary/kill-switch), multi-tenant | design partner paga, onboarding ≤ 15 min, churn < 2 %/mes |
| 4 — PMF | 8-9 / ≥7-8 | pilotos reales, telemetría de clientes, GTM | ≥ 2 clientes pagando, ahorro validado 12-20 %, LTV ≥ 3×CAC |

Variables de negocio (detalle en `VariablesProjectManagent.md`): ICP = operadores de DC/
colocation en Argentina (1-10 MW), empresas de IA/render/batch, HPC universitarios e
inversores de site selection; GTM = video demo → 10 decisores → design partner →
auto-servicio; métricas reina MRR/ARR, churn < 2 %/mes, LTV ≥ 3×CAC, TTM Fase 0 → MVP ≤ 8 semanas.

## 9. Riesgos principales a tener en cuenta

- API institucional cambia → contratos versionados + fallback a snapshot CSV + cuarentena en ingestión.
- Datos faltantes (horas missing) → reglas de calidad en Silver; no bloquear ingestión.
- Shift de dominio (Green AI es de EEUU) → flag de confianza en modelos; validar con telemetría real del design partner en MMP/PMF.
- Licencias desconocidas → cuarentena en `data/experimental/` (ya aplicada, ver §5).
