**PMF/MVP/MMP El Proyecto: *"EcoGrid DC Argentina"* (Orquestador Inteligente de Cargas y Refrigeración)**

El problema real en Argentina es doble: **el costo creciente de la energía industrial (tarifas CAMMESA / GUMA)** y la **exigencia de reportes ESG (huella de carbono)** para empresas que exportan servicios de software o IA.

Tu solución unifica todo en tres motores de decisión automatizados:

**1. Motor de *Carbon-Aware & Cost-Aware Workload Shifting* (Desplazamiento inteligente de cargas)**

- **Qué hace:** Cruza los pronósticos de generación renovable de **CAMMESA** y las bandas tarifarias de **GUMA** con la cola de tareas pesadas de un data center (entrenamiento de modelos IA, renders, procesos *batch*).
- **Decisión de arquitectura:** Si el sistema detecta que a las 14:00 hs hay pico solar/eólico y tarifa valle, dispara automáticamente los *jobs* pesados. Si a las 20:00 hs sube la generación térmica (cara y contaminante), pausa tareas no críticas.
- **Valor de negocio:** Reduce la factura eléctrica entre un **12% y 20%** y baja las emisiones de Scope 2 sin comprar hardware nuevo.

**2. Motor de *Free Cooling* Predictivo por Región (Clima vs. Hardware)**

- **Qué hace:** Cruza la telemetría interna del data center (**Green AI Telemetry Dataset**) con los datos horarios del **SMN** para distintas zonas de Argentina (ej. Nodo Patagonia/Neuquén vs. Nodo Litoral/Rosario vs. Buenos Aires).
- **Decisión de arquitectura:** Calcula en tiempo real el punto de rocío y la entalpía exterior para decidir cuándo apagar los *chillers* mecánicos y abrir compuertas de aire exterior (*economizers*), optimizando el **PUE** (*Power Usage Effectiveness*).

**3. Simulador de *Site Selection* & FinOps (Toma de decisiones ejecutivas)**

- **Qué hace:** Un módulo de simulación donde un inversor o CTO ingresa el tamaño de su data center (ej. 5 MW) y la plataforma compara el **TCO (Costo Total de Propiedad)** y la huella de carbono anual entre instalarlo en distintas provincias argentinas.

---

**Por qué este diseño te posiciona como Arquitecto de Soluciones**

Para que se note el nivel de arquitectura en la documentación y en el código del superproyecto en Orca, tenés que incluir estas **4 decisiones estructurales**:


| **Pilar de Arquitectura**                          | **Qué implementás en el Superproyecto**                                                                                      | **Qué demuestra en una entrevista o cliente**                                                    |
| -------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| **1. Arquitectura Medallion + Contratos de Datos** | Capas *Bronze / Silver / Gold* en Parquet/DuckDB validadas con **Pydantic/Pandera** en `core/`.                              | Que sabés evitar que un cambio en la API del SMN o CAMMESA rompa el modelo de producción.        |
| **2. FinOps y Eficiencia de Costos**               | Procesamiento *local-first* con DuckDB y reglas de ingesta incremental (solo baja deltas horarios, no reprocesa históricos). | Que diseñás sistemas baratos de mantener en la nube, evitando facturas innecesarias de cómputo.  |
| **3. Gobernanza y Cumplimiento Legal**             | Registro automático de trazabilidad (*Data Lineage*) que etiqueta cada tabla con su licencia (**CC BY 4.0** / **MIT**).      | Que entendés los riesgos legales y corporativos de usar datos abiertos en productos comerciales. |
| **4. Desacoplamiento por Eventos / APIs**          | El motor de ML no habla directo con las APIs externas; todo pasa por un **API Gateway (FastAPI)** y colas de tareas.         | Que la solución escala de 1 data center a 50 clientes distintos sin reescribir el núcleo.        |



| **Fuente / Dataset**                                                                                                | **Qué datos trae**                                                                                                                      | **Formato y Acceso**                                                       | **Uso comercial gratuito**                             |
| ------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------- | ------------------------------------------------------ |
| [**++Sistema Nacional de Información Hídrica (SNIH)++**](https://snih.hidricosargentina.gob.ar/)                    | Caudales, niveles hidrométricos, temperatura y **calidad del agua** de ríos y cuencas de todo el país (históricos y tiempo cuasi real). | Descarga directa (CSV/tablas) desde la Subsecretaría de Recursos Hídricos. | **Sí** (Licencia Creative Commons, citando la fuente). |
| [**++Alerta Hidrológico - INA (SIyAH)++**](https://alerta.ina.gob.ar/)                                              | Niveles hidrométricos, caudales y pronósticos en tiempo real (especialmente Cuenca del Plata / Río Paraná).                             | API / Servicios Web interoperables (GeoServer, GeoJSON, CSV).              | **Sí** (Datos públicos estatales con atribución).      |
| [**++Disponibilidad de Agua (Datos Argentina)++**](https://datos.gob.ar/es_AR/dataset/ambiente-disponibilidad-agua) | Mapa y catálogo de cuencas hidrográficas, vertientes y disponibilidad hídrica superficial por región.                                   | CSV / Geoespacial.                                                         | **Sí** (Licencia abierta estatal **CC BY 4.0**).       |
| **Portal Público BINAS**                                                                                            | Infraestructura hídrica, plantas potabilizadoras, cobertura e indicadores de agua y saneamiento por localidad.                          | Web / Series temporales.                                                   | **Sí** (Datos abiertos de infraestructura nacional).   |


**Cómo integrarlo a tu arquitectura en Orca**

Sumar una dimensión de agua eleva muchísimo el proyecto, porque los data centers modernos no solo se miden por energía (**PUE**), sino también por consumo hídrico (**WUE**):

- **Cruzar temperatura y caudal.** Usando los datos del **SNIH** o del **INA** (por ejemplo, estaciones sobre el Río Paraná en Rosario o Santa Fe), tu sistema puede verificar si la temperatura del agua del río y su caudal permiten **refrigeración líquida de circuito abierto o evaporativa** sin generar impacto térmico ni competir con el consumo humano en épocas de bajante o sequía.
- **Penalización por estrés hídrico.** En zonas áridas (como Cuyo o partes de la Patagonia), el motor de *Site Selection* puede penalizar automáticamente las torres de enfriamiento evaporativas y recomendar sistemas *free cooling* seco basados en los datos de disponibilidad de cuenca. [[1](https://datos.gob.ar/es_AR/dataset/ambiente-disponibilidad-agua)]
