# Plan de implementación — EcoGrid DC Argentina

Objetivo: llevar el superproyecto de "EcoGrid DC Argentina" (orquestador inteligente de cargas y refrigeración de data centers en Argentina) de concepto (TRL 1-2) a PMF, aplicando el framework PMF/MVP/MMP, TRL/MRL y la gobernanza de datasets del repositorio. El plan es el insumo de ejecución para los tres worktrees de prompt.md (kilo: ingesta, cline: batch, opencode: ML).

## Estado actual

- El workspace contiene solo documentación: `README.md`, `DataCenterDatasets.MD`, `VariablesProjectManagent.md`, `prompt.md`.
- No existe código: no hay `CONTEXT.md`, `core/`, `ingestion-api/`, `batch-pipelines/`, `ml-engine/` ni `api-gateway/`.
- Todo el sistema está hoy en TRL 1-2 (principios básicos observados + concepto formulado).

## Decisiones resueltas

| Decisión | Opción seleccionada | Razonamiento |
|----------|---------------------|--------------|
| Beachhead del MVP | **Motor 2: Free Cooling Predictivo por Región** | Solo usa datos abiertos estáticos (CC BY 4.0/CC0): SMN (hora), Green AI Telemetry (MIT). Sin dependencias tiempo real, TTM más corto, buyer claro (CTO/inversor que evalúa dónde instalar DC). |
| Motores 1 y 3 en MVP | Modo advisory/simulación | Sin actuation; sirven de demo de portfolio y validan la arquitectura medallion sin riesgo operativo. |
| Capa Quantum (prompt.md) | Solo visión/roadmap | Sección "quantum-ready" en documentación + narrativa en Site Selection (sinergias criogénicas). Sin código en MVP/MMP (TRL 1-2). |
| Actuación real | Solo en MMP, acotada al *design partner* y al beachhead (Motor 2) | Se habilita solo tras dry-run + canary + kill-switch. Motores 1 y 3 siguen advisory hasta PMF (liability: no pausar jobs de DCs ajenos sin piloto real firmado). |
| Alcance del plan | Roadmap estratégico + tareas de scaffold de repo | Tasks accionables para wt-ingestion (kilo), wt-batch (cline), wt-ml (opencode) siguiendo prompt.md. |

## Marco de madurez: TRL / MRL

TRL (tecnología): 1-2 concepto → 3 PoC → 4-5 MVP/advisory → 6-7 MMP/con usuario real → 8-9 PMF/probado en operación.
MRL (despliegue repetible): MMP debe alcanzar MRL ≥ 6 (onboarding de cliente nuevo ≤ 15 min, plantilla multi-tenant, CI/CD mínimo); PMF ≥ 7-8.

Gates por fase:
- PoC = TRL 3 (valida en laboratorio con datos abiertos).
- MVP = TRL 4-5 (advisory, demo de portfolio, sin actuation).
- MMP = TRL 6-7 (actuation real sobre design partner; MRL ≥ 6).
- PMF = TRL 8-9 (clientes pagando recurrente, ahorro medido, churn < 2 %/mes).

## Roadmap por fases

### Fase 0 — Base y scaffold (TRL 1-2, MRL 1-3)
TTM: 1-2 semanas.
Tareas:
1. Escribir `CONTEXT.md` (contexto de arquitectura para los worktrees de prompt.md) con este plan como anexo.
2. Scaffold del repo (estructuras abajo en "Estructura del repositorio").
3. Registro de licencias y `core/licenses.json`: mapa dataset → origen → licencia → atribución requerida → gate comercial (ver sección 6).
4. Auditoría rápida de URLs de datos (datos.gob.ar CAMMESA/SMN/GUMA; SNIH snih.hidricosargentina.gob.ar; INA alerta.ina.gob.ar; datasets de Kaggle) — solo registro, sin descarga masiva.
5. `tests/contracts_test.py`: esquemas Pydantic versionados para cada fuente (versión 1, sin breaking changes sin migración explícita).
Gate Fase 0: `CONTEXT.md` existe, `core/` compila/importa, tests de contratos verdes, registro de licencias cubre todos los datasets del README.

### Fase 1 — PoC Motor 2: Free Cooling (TRL 3)
TTM: 2-4 semanas.
Tareas:
- `ingestion-api/` (wt-ingestion, Kilo): conectores a SMN (clima horario, datos.gob.ar) y Green AI Telemetry (Kaggle MIT); descarga por delta horario, no reprocesar históricos.
- `batch-pipelines/` (wt-batch, Cline): Bronze→Silver (limpieza, deduplicación, timestamps UTC, validación con Pandera).
- `ml-engine/` (wt-ml, OpenCode): modelo de punto de rocío y entalpía exterior por zona (Neuquén/Patagonia, Rosario/Litoral, Buenos Aires); ventana de economizer (cuándo apagar chiller mecánico, abrir compuertas); métrica PUE estimado.
- Demo PoC: "dada una zona y un rango horario, ventana de free-cooling recomendada vs. decisión manual".
Gate Fase 1: MAE de punto de rocío dentro de umbral definido con el dataset Green AI; tests de datos verdes; ventana de economizer reproducible para las 3 zonas.

### Fase 2 — MVP (TRL 4-5, advisory-only; portfolio-grade)
TTM: 4-8 semanas desde Fase 0.
Tareas:
- Completar capas medallion: Bronze (raw Parquet, checks de tipo solo) → Silver (contratos Pandera) → Gold (features de negocio: generación CAMMESA, tarifas GUMA por banda, PUE/WUE agregados, score de site selection).
- `api-gateway/` (FastAPI): todo el ML y el ML no llama a APIs externas directamente; todo pasa por gateway + colas de tareas.
- Motor 1 (advisory): reglas de desplazamiento de cargas contra CAMMESA + GUMA sobre cola de jobs *sintética/mock* (sin cliente real). Recomendación: "a las 14 hs hay pico solar + tarifa valle → lanzar jobs pesados; a las 20 hs térmica → pausar no críticos". Sin actuation real.
- Motor 3 (advisory): simulador de Site Selection & FinOps: entrada 5 MW, compara TCO y huella anual entre provincias argentinas; dimensión agua (WUE) con SNIH/INA (penalizar torres evaporativas en zonas áridas: Cuyo, partes de Patagonia; favorecer free cooling seco por disponibilidad de cuenca).
- Motor 2: exposición por API de ventanas de economizer + PUE optimizado.
- Dashboard de portfolio (una página, Streamlit/estático) con los 3 motores — "UNICO proyecto destacable" del portfolio.
- Integración: medallion end-to-end, ingest incremental (solo deltas), data lineage por tabla (origen, licencia, atribución).
Gate Fase 2: los 3 motores responden por API; ingest del nuevo delta pasa sin reprocesar histórico; lineage y atribución de licencias automatizados; demo de portfolio grabado (video para las 10 primeras prospecciones).

### Fase 3 — MMP (TRL 6-7, actuación real en design partner, MRL ≥ 6)
TTM: 6-10 semanas desde MVP.
Tareas:
- Dry-run de actuation del Motor 2 contra el *design partner* (1 DC real, carta de intención sin costo o costo simbólico): compuertas de economizer / chiller, con dry-run primero, luego canary con kill-switch y human-in-the-loop.
- Endurecimiento MMP: multi-tenant (onboarding cliente nuevo ≤ 15 min = meta MRL), export de reportes PDF ESG (alcance de reducción 12-20 % de factura eléctrica y Scope 2 estimado), cumplimiento de licencias automatizado (atribución en cada reporte).
- Testeo de actuation en ventana baja-riesgo (no críticas), con rollback manual documentado.
Gate Fase 3: design partner firma y paga (diseño partner mensual), actuation del Motor 2 activa con guardrails, MRL ≥ 6 demostrado (onboarding plantilla), churn < 2 %/mes.

### Fase 4 — PMF (TRL 8-9, MRL ≥ 7-8)
TTM: continuo.
Tareas:
- Pilotos con 2-3 DCs reales (modelos entrenados con telemetría real del cliente en lugar de solo el dataset Kaggle de EEUU; mitigar shift de dominio).
- Métricas de negocio: reducción de factura eléctrica (objetivo 12-20 % prometida), huella Scope 2 bajada, WUE/PUE reportados, MRR/ARR de suscripción mensual por DC gestionado, LTV ≥ 3×CAC, churn < 2 %/mes.
- GTM: video de demo → 10 decisores (CTO/CIO de DCs, colocation, render farms, centros HPC/universitarios e inversores de sitio) → design partner pagante → auto-servicio plantilla.
- Extensión opcional de actuation a Motores 1 y 3 solo post-PMF con múltiples design partners.
Gate PMF: al menos 2 clientes pagando recurrente, uso diario, ahorro validado en factura real, churn controlado.

## Matriz de datasets y gobernanza de licencias

| Dataset | Origen | Licencia | Uso comercial | Gate en este proyecto |
|---------|--------|----------|---------------|-----------------------|
| Matriz energética CAMMESA | datos.gob.ar | CC BY 4.0 | Sí (atribución) | Productivo (Bronze/Gold) |
| Clima horario SMN | datos.gob.ar | CC BY 4.0 | Sí (atribución) | Productivo (Bronze/Gold) |
| Demanda GUMA | datos.gob.ar (Sec. Energía) | CC BY 4.0 | Sí (atribución) | Productivo (Motor 1 advisory) |
| Green AI Data Center Telemetry | Kaggle (DeepLumiere) | MIT | Sí (incluir copyright/licencia en producto) | Productivo (PoC Motor 2; ML) |
| Global Data Centre Energy Footprints | Kaggle (TheDevastator) | CC0 1.0 | Sí, sin restricciones | Productivo (benchmark TCO/carbono) |
| SNIH (hidrosargentina) | snih.hidricosargentina.gob.ar | CC (atribución) | Sí | Gold (dimensión agua/WUE) |
| Alerta Hidrológica INA | alerta.ina.gob.ar | Público estatal + atribución | Sí | Gold (WUE, cuencas) |
| Disponibilidad de Agua | datos.gob.ar | CC BY 4.0 | Sí | Gold (penalización zonas áridas) |
| Portal BINAS | datos abiertos | Público nacional | Sí | Gold (referencia) |
| Cooling Tower Optimization | Kaggle (Ziya07) | No especificada / mixta | Precaución | **CUARTENA** — experimental/ solo, excluido del producto comercial hasta revisar Data Card |
| Data Center Cold Source Control | Kaggle (Programmer3) | No especificada / mixta | Precaución | **CUARTENA** — experimental/ solo, excluido del producto comercial |

Regla de gobernanza: ningún dataset de licencia "no especificada/mixta" entra en rutas de datos del MVP/MMP; se queda en `data/experimental/` sin exponer por API. Cada tabla en Gold lleva tags: `source`, `license`, `attribution_required: true/false`, `ingested_at`. Data lineage automático: cada tabla Gold referencia sus tablas Silver/Bronce y fuente externa.

## Estructura del repositorio (a generar en Fase 0)

```
Superproyecto Data Center/
  README.md                 (portfolio, único proyecto destacable)
  CONTEXT.md                (para los 3 worktrees de prompt.md)
  core/                     contratos Pydantic versionados, medallion layers, lineage registry, licenses.json
  ingestion-api/            wt-ingestion (kilo): conectores CAMMESA, SMN, GUMA, SNIH, INA; deltas horarios
  batch-pipelines/          wt-batch (cline): Bronze→Silver→Gold, validación Pandera
  ml-engine/                wt-ml (opencode): PUE/WUE, economizer windows, reglas de shifting, site selection
  api-gateway/              FastAPI + colas de tareas; adaptadores de actuation (dry-run/canary/kill-switch)
  data/
    raw/                    Parquet raw (bronze)
    silver/                 DuckDB/Parquet validados
    gold/                   features de negocio + lineage tags
    experimental/           datasets de licencia desconocida (no tocan el producto)
  tests/                    contratos, ingestión idempotente, golden datasets
  docs/                     roadmap, arquitectura, sección quantum-ready
```

## Dependencias entre ramas del diseño (árbol resuelto)

1. **Datos → ML**: `ml-engine` no lee `raw/` directamente; lee `gold/` (medallion cumplido). Si falta Gold, el MVP no tiene modelo.
2. **Ingesta → API**: el ML engine no habla con APIs externas; todo pasa por `api-gateway` (FastAPI) + colas (principio de desacoplamiento del README).
3. **Actuación → API**: actuation del Motor 2 en MMP pasa por adaptadores en el gateway con modo dry-run/canary; actuation directa a un DC ajeno queda prohibida hasta PMF con design partner firmado.
4. **Licencias → datos**: registro de licencias es requisito previo a que `ingestion-api` baje datos; cualquier fuente "precuación" va a `data/experimental/` y no a `raw/` productivo.
5. **Portfolio → MVP**: el dashboard de las 3 motores es requisito de aceptación del MVP (unique portfolio project).

## Variables de negocio (PMF/MMP)

- **ICP**: operadores de data center / colocation en Argentina (1-10 MW inicial), empresas con cargas IA/render/batch pesadas (ISP, hosting, agencias de IA), centros HPC universitarios e inversores de site selection.
- **GTM**: video demo de portfolio → 10 decisores (CTO/CIO/inversores) → design partner pagante (costo simbólico) → plantilla multi-tenant auto-servicio.
- **CAC**: costo de prospección + herramientas + video demo; medido por cliente nuevo.
- **LTV**: suscripción mensual por DC gestionado (modelo sugerido: base por DC + variable por MW gestionado); regla de oro LTV ≥ 3×CAC.
- **Churn**: meta < 2 %/mes en primeros 12 meses; si sube, problema de confianza en recomendaciones (arreglar con reporte de ahorro medido).
- **MRR/ARR**: métrica reina; objetivo PMF: diseño partners pagando mensualmente sin rogar.
- **TTM**: Fase 0 a MVP objetivo ≤ 8 semanas.

## Plan de validación (checks por fase)

- Fase 0: tests de contratos pasan; `core/` importa; registro de licencias cubre 100 % de datasets del README.
- Fase 1: PoC de punto de rocío/entalpia por las 3 zonas con MAE dentro de umbral; ventana de economizer reproducible; ingest delta de SMN funciona sin reprocesar histórico.
- Fase 2: medallion Bronze→Silver→Gold end-to-end; 3 motores responden por API; lineage + atribución en cada tabla Gold; dashboard de portfolio funcional; video de demo grabado.
- Fase 3: dry-run de actuation (sin efectos), canary con kill-switch, human-in-the-loop; design partner paga mensual; onboarding plantilla ≤ 15 min.
- Fase 4: ≥ 2 clientes pagando recurrente; ahorro validado en factura real (target 12-20 %); Scope 2 y WUE reportados; LTV ≥ 3×CAC; churn < 2 %/mes.

## Riesgos y mitigaciones

| Riesgo | Mitigación |
|--------|------------|
| API institucional cambia (SMN/CAMMESA/GUMA rompe el modelo) | Contratos versionados en `core/`, fallback a snapshot CSV, quarantine en ingestión si el esquema falla |
| Datos faltantes (horas missing) | Reglas de calidad en Silver; no bloquear ingestión; backfill opcional de SMN |
| Shift de dominio (Green AI Telemetry es de EEUU; DCs argentinos no iguales) | Flag de confianza en modelos; validar con telemetría real del design partner en MMP/PMF; benchmarks contra Global DC Energy Footprints (CC0) |
| Actuation perjudica operación de un DC cliente | Actuación solo en MMP con design partner firmado; dry-run → canary → kill-switch; human-in-the-loop; solo Motor 2 en MMP |
| Licencia desconocida de 2 datasets Kaggle | Cuarentena en `data/experimental/`; excluidos del producto comercial; no exponer por API |
| PMF no llega (clientes no pagan) | Motor 3 como advisory de decisión ejecutiva (alto valor percibido), video de demo, design partner antes de escala |

## Decisiones abiertas (confirmar con el usuario antes de empezar código)

1. Modelo de precios exacto (sugerido: fijo por DC + variable por MW gestionado; definir con el design partner en Fase 3).
2. Lista concreta de design partners potenciales (¿quiénes son los 10 destinatarios del video de demo?).
3. ¿Dashboard de portfolio en Streamlit o estático? (sugerido: Streamlit para demo rápido; estático si el despliegue debe ser trivial).

Fin del plan. Este plan es el documento de referencia para ejecutar el scaffold y los tres worktrees de prompt.md.