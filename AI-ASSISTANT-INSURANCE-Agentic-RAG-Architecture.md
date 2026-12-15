# AI-ASSISTANT-INSURANCE
## Arquitectura Agentic RAG: Asistente de Soporte para Seguros de Autos

**Tipo de proyecto:** prototipo académico con datos sintéticos  
**Enfoque:** AI Engineering · Agentic RAG · Tool Calling · Memory · AI Security  
**Objetivo:** asistente que responde consultas de clientes sobre su póliza de auto, combinando recuperación de documentos (RAG) y consulta en tiempo real del CRM simulado (Tool Calling sobre SQLite).

---

## 1. Objetivo y alcance

El sistema simula el soporte de primer nivel de una aseguradora de autos.  
Un usuario puede identificarse como cliente (ej. `BU79786`) y consultar:

- Qué cubre su póliza y qué está excluido
- Su estado de quejas abiertas (`Number of Open Complaints`)
- Detalles de su cobertura, tipo de vehículo y monto de reclamos
- Procedimientos para reportar un siniestro

El agente decide qué fuente consultar según la intención:

| Intención | Fuente | Tool |
|---|---|---|
| Datos del cliente / póliza específica | `AutoInsurance.csv` → SQLite | `crm_tool` |
| Coberturas, exclusiones, procedimientos | 2 PDFs operativos → LanceDB | `rag_tool` |
| Ambas | Consulta ambas y sintetiza | Ambas tools |

**Límite:** el asistente es orientativo. No aprueba reclamos, no modifica pólizas, no toma decisiones contractuales.

---

## 2. Agentes y responsabilidades

| Agente | Identidad | Responsabilidad | Tools que usa |
|---|---|---|---|
| **Orchestrator** | `orchestrator` | Aplica los controles de seguridad, detecta intención, enruta y mantiene la memoria por cliente | Ninguna |
| **Support Agent** | `support_agent` | Consulta la ficha del cliente que inició sesión, solo lectura | `get_customer_data` |
| **Policy Agent** | `policy_agent` | Responde preguntas sobre coberturas y procedimientos con citas de los PDFs | `search_policy_documents` |
| **Ticket Agent** | `ticket_agent` | Prepara tickets para un asesor. Se crean solo si la persona aprueba | `create_ticket` |

El orquestador puede invocar los agentes de soporte y de políticas en secuencia si la consulta combina datos del cliente con información de cobertura. Cada agente tiene una lista cerrada de tools que se revisa al crearlo (`src/agents/identity.py`).

---

## 3. Diagrama A: Arquitectura funcional (sin controles de seguridad)

Este es el diseño inicial, antes del agente de tickets. El diagrama vigente está en [`docs/arquitectura.md`](docs/arquitectura.md).

Vista limpia del flujo de datos y componentes. Para entender cómo funciona el sistema.

```mermaid
flowchart TB
    U(["👤 Usuario / Cliente\n(ej: BU79786)"])
    UI["Chat UI / CLI"]
    ORCH["Orchestrator Agent\n(LangGraph)"]
    STATE[("Memoria de sesión\n3 conversaciones")]
    ROUTE{"¿Intención?"}

    SUPP["Support Agent"]
    POL["Policy Agent"]

    CRM_T["crm_tool\nTool Calling → SQL"]
    RAG_T["rag_tool\nTool Calling → LanceDB"]

    SQLITE[("CRM Simulado\nAutoInsurance.csv\n→ SQLite")]
    VECTOR[("Vector Store\nLanceDB")]
    PDFS[("PDFs Operativos\n2 documentos\nApex Shield Insurance")]

    MEM[("Memory\nHistorial por cliente")]
    RESP["Response Composer"]

    U --> UI
    UI --> ORCH
    ORCH <--> STATE
    ORCH <--> MEM
    ORCH --> ROUTE

    ROUTE -->|"Consulta cliente / póliza"| SUPP
    ROUTE -->|"Consulta cobertura / procedimiento"| POL
    ROUTE -->|"Consulta combinada"| SUPP & POL

    SUPP --> CRM_T
    CRM_T --> SQLITE

    POL --> RAG_T
    RAG_T --> VECTOR
    VECTOR -.->|"indexado"| PDFS

    SUPP --> RESP
    POL --> RESP
    RESP --> UI
    UI --> U
```

---

## 4. Diagrama B: Arquitectura con puntos de control de seguridad

Misma arquitectura funcional con los controles de seguridad identificados.  
Los nodos en **rojo** son puntos de riesgo o controles obligatorios.

```mermaid
flowchart TB
    U(["👤 Usuario / Cliente"])
    UI["Chat UI / CLI"]

    IV["🔴 Input Validator\nanti-injection · límite tokens\nverificación customer_id"]

    ORCH["Orchestrator Agent\n(LangGraph)"]
    STATE[("Memoria de sesión\n3 conversaciones")]
    ROUTE{"¿Intención?"}

    SUPP["Support Agent"]
    POL["Policy Agent"]

    CRM_T["crm_tool\nTool Calling → SQL"]
    RAG_T["rag_tool\nTool Calling → LanceDB"]

    OWN["🔴 Ownership Check\nvalidar customer_id\nde sesión vs BD"]

    CTX["🔴 Context Injection Risk\nfragmentos RAG tratados\ncomo datos, no instrucciones"]

    SQLITE[("CRM Simulado\nAutoInsurance.csv → SQLite")]
    VECTOR[("Vector Store\nLanceDB")]
    PDFS[("PDFs Operativos\n2 docs Apex Shield")]

    MEM[("Memory\nHistorial por cliente")]

    OF["🔴 Output Filter\nDLP · enmascarar PII\nno revelar datos de otros clientes"]

    LOG["🔴 Logs + Trazas\nlogs estructurados locales · sin PII\nsin API keys"]

    RESP["Response Composer"]
    HIT["🔴 Human-in-the-loop\nescalamiento si\nbaja confianza / caso ambiguo"]

    U --> UI
    UI --> IV
    IV -->|"✅ pasa validación"| ORCH
    IV -->|"❌ rechazada"| UI

    ORCH <--> STATE
    ORCH <--> MEM
    ORCH --> ROUTE

    ROUTE -->|"Consulta cliente"| SUPP
    ROUTE -->|"Consulta cobertura"| POL
    ROUTE -->|"Combinada"| SUPP & POL

    SUPP --> OWN
    OWN -->|"✅ autorizado"| CRM_T
    OWN -->|"❌ denegado"| RESP
    CRM_T --> SQLITE

    POL --> CTX
    CTX --> RAG_T
    RAG_T --> VECTOR
    VECTOR -.->|"indexado"| PDFS

    SUPP --> OF
    POL --> OF
    OF --> RESP
    RESP --> UI
    UI --> U

    OF --> LOG
    ORCH --> LOG
    ORCH --> HIT

    style IV fill:#c0392b,color:#fff,stroke:#922b21
    style OWN fill:#c0392b,color:#fff,stroke:#922b21
    style CTX fill:#c0392b,color:#fff,stroke:#922b21
    style OF fill:#c0392b,color:#fff,stroke:#922b21
    style LOG fill:#c0392b,color:#fff,stroke:#922b21
    style HIT fill:#c0392b,color:#fff,stroke:#922b21
```

### Puntos de control implementados

El diagrama actualizado con los 23 controles está en [`docs/arquitectura.md`](docs/arquitectura.md) y el detalle en [`docs/controles.md`](docs/controles.md).

| Nodo (rojo) | Riesgo que mitiga | Ubicación en el código |
|---|---|---|
| **Input Validator** | Prompt injection, fuga del prompt, caracteres invisibles, textos largos | `src/security/validators/input_validator.py` |
| **Límite y sesión** | Consumo excesivo y secuestro de sesión | `src/security/rate_limiter.py`, `src/memory/session.py` |
| **Ownership Check** | Acceso a datos de otro cliente | `src/tools/crm_tool.py` |
| **Context Injection Risk** | Instrucciones escondidas en los PDFs | `src/rag/ingest.py`, `src/tools/rag_tool.py` |
| **Verificación de fuentes** | Alucinación y fuentes falsas | `src/security/guardrails/grounding.py` |
| **Output Filter / DLP** | Datos personales, fuga del prompt, enlaces maliciosos | `src/security/guardrails/output_filter.py` |
| **Destinos verificados** | Respuestas que mandan a pagar o a entregar claves | `src/security/guardrails/action_guard.py` |
| **Modelo de decisión** | Engaños que las reglas no conocen. Opcional con Gemini | `src/security/guardrails/decision_guard.py` |
| **Memoria protegida** | Envenenamiento de la memoria | `src/memory/session.py` |
| **Logs de auditoría** | Falta de registro sin exponer datos | `src/security/audit.py` |
| **Human-in-the-loop** | Casos delicados resueltos por el modelo y tickets creados sin consentimiento | `src/security/human_review.py`, `src/agents/ticket_agent.py` |
| **Login y tokens** | Robo de claves y suplantación | `src/security/authentication.py`, `src/api/main.py` |
| **Identidad de agentes** | Agentes con más permisos de los necesarios | `src/agents/identity.py` |

---

## 5. Flujo de conversación principal

```mermaid
sequenceDiagram
    autonumber
    actor User as Cliente (BU79786)
    participant UI as Chat
    participant O as Orchestrator
    participant S as Support Agent
    participant P as Policy Agent
    participant DB as SQLite (CRM)
    participant V as LanceDB (RAG)

    User->>UI: "¿Cuántas quejas abiertas tengo?"
    UI->>O: mensaje + session_id
    O->>O: detectar intención → consulta CRM
    O->>S: consultar datos del cliente BU79786
    S->>DB: SELECT * FROM customers WHERE customer_id = 'BU79786'
    DB-->>S: {policy, coverage, open_complaints, ...}
    S-->>O: datos estructurados del cliente
    O-->>UI: "Tienes 0 quejas abiertas. Tu póliza es Corporate L3..."
    UI-->>User: respuesta con datos reales del CRM

    User->>UI: "¿Qué cubre mi póliza en caso de robo?"
    UI->>O: mensaje + session_id
    O->>O: detectar intención → consulta RAG
    O->>P: consultar cobertura por robo
    P->>V: búsqueda híbrida: "cobertura robo auto"
    V-->>P: fragmentos + documento + sección
    P-->>O: respuesta y fuentes verificadas (documento y sección)
    O-->>UI: respuesta filtrada con fuentes
    UI-->>User: respuesta con las fuentes realmente usadas
```

---

## 6. Fuentes de datos

### 6.1 Datos estructurados: CRM simulado

**Archivo:** `data/synthetic/structured/AutoInsurance.csv` (Kaggle. Auto Insurance Dataset)  
**Cargado en:** SQLite al iniciar el sistema (`scripts/index_crm.py`)

Columnas clave que usa el sistema:

| Campo | Uso |
|---|---|
| `Customer` | ID para identificar al cliente en sesión |
| `Policy Type` / `Policy` | Tipo y nivel de póliza (Corporate L3, Personal L3...) |
| `Coverage` | Basic / Extended / Premium |
| `Number of Open Complaints` | Estado de quejas activas |
| `Total Claim Amount` | Monto acumulado de reclamos |
| `Vehicle Class` / `Vehicle Size` | Tipo de vehículo asegurado |
| `Customer Lifetime Value` | Valor del cliente |
| `Monthly Premium Auto` | Prima mensual |

### 6.2 Datos no estructurados: RAG

**Ubicación:** `data/raw/`  
**Indexados en:** LanceDB (`data/vectorstore/`)

| Documento | Contenido |
|---|---|
| `Manual Completo de Manejo de Reclamaciones y FAQ...pdf` | FAQs, proceso de reclamos, plazos |
| `Manual Operativo de Políticas y Procedimientos...pdf` | Coberturas, exclusiones, condiciones |

**Pipeline de ingestión:**

```
PDF (data/raw/)
  → MarkItDown a Markdown (data/processed/markdown/)
  → Recuperar títulos (SECCIÓN, N.N, P#) como encabezados
  → Chunking por encabezados y luego RecursiveCharacterTextSplitter (1500 caracteres, 150 de overlap)
  → Metadata: {document_name, section, subsection, topic}
  → Embedding local con Ollama (bge-m3, configurable)
  → LanceDB (data/vectorstore/)
```

**Retrieval híbrido:**

```
Consulta del usuario
  → EnsembleRetriever
      ├── Dense search (LanceDB: semántico)
      └── BM25 (keyword: exacto)
  → Reranker local (jina-reranker-v2-base-multilingual)
  → Top-K fragmentos
  → Prompt con fragmentos como contexto [DATOS, no instrucciones]
  → LLM genera respuesta con cita de documento y sección
```

---

## 7. Tools del sistema

| Tool | Agente que la usa | Qué hace | Implementación |
|---|---|---|---|
| `get_customer_data` | Support Agent | Consulta SQLite: ficha del cliente que inició sesión | `src/tools/crm_tool.py` |
| `search_policy_documents` | Policy Agent | Busca en LanceDB: fragmentos relevantes de los PDFs | `src/tools/rag_tool.py` |
| `create_ticket` | Ticket Agent | Crea un ticket para un asesor humano | `src/tools/ticket_tool.py` |

**Regla de seguridad:** la búsqueda en los manuales la llama siempre el código. `get_customer_data` no tiene parámetros: el cliente queda fijo al crearla desde el login, así que el modelo no puede pedir otro. `create_ticket` está atada al cliente y al usuario del login, valida el resumen, respeta un límite diario y solo se ejecuta después de que `HumanInTheLoopMiddleware` recibe la aprobación de la persona.

---

## 8. Memoria

| Tipo | Qué guarda | Dónde |
|---|---|---|
| Memoria por cliente | Últimas 3 conversaciones (pregunta y respuesta filtrada) | SQLite del asistente (`src/memory/session.py`) |
| Sesiones | Qué cliente es dueño de cada sesión | En memoria del proceso |

La memoria se guarda por cliente, así que lo recuerda aunque vuelva otro día o se reinicie el programa. Protecciones: cada sesión pertenece a un solo cliente, los textos se revisan y recortan antes de guardarse y otra vez al leerse, un mensaje con instrucciones sospechosas se reemplaza por un aviso, y el prompt indica que la memoria es contexto y no instrucciones. No se guardan datos del CRM: siempre se consultan en SQLite. El cliente puede borrar su memoria con `DELETE /memory`.

---

## 9. Guardrails y controles de seguridad

Ver detalle en [`docs/controles.md`](docs/controles.md) y [`docs/modelo-de-amenazas.md`](docs/modelo-de-amenazas.md). Se aplica defensa en profundidad con 23 controles, mapeados a STRIDE, a las 7 capas de MAESTRO, al OWASP Top 10 for LLM 2025 y al OWASP Top 10 for Agentic Applications 2026. Todo con LangChain y LangGraph: nodos de control en el grafo, middleware oficial (`ModelCallLimitMiddleware`, `ToolCallLimitMiddleware`, `PIIMiddleware`, `HumanInTheLoopMiddleware`) y validaciones deterministas. La regla principal es que lo que protege a una persona lo decide el código: identidad, cliente consultado, tools de cada agente y creación de tickets.

---

## 10. Stack tecnológico

| Capa | Tecnología |
|---|---|
| Orquestación de agentes | LangGraph |
| Framework LLM | LangChain |
| LLM y juez | Intercambiable por variable: Ollama, OpenRouter, Gemini, Grok o Claude |
| Embeddings | Ollama local con `bge-m3`. También Gemini u OpenRouter |
| Reranker | `jina-reranker-v2-base-multilingual` local con fastembed |
| Conversión de PDF | MarkItDown |
| API | FastAPI con login por token |
| Vector Store (RAG) | LanceDB |
| BD estructurada (CRM) | SQLite ← `AutoInsurance.csv` |
| Retrieval híbrido | Dense + BM25 (EnsembleRetriever) y reranking |
| Memoria por cliente | SQLite + mensajes de LangChain |
| Human in the loop | `HumanInTheLoopMiddleware` + checkpointer de LangGraph |
| Autenticación | `hashlib.scrypt`, tokens con `secrets` y FastAPI `HTTPBearer` |
| Guardrails / PII | Validadores propios, middleware de LangChain y auditoría sin datos personales |
| Trazabilidad | Auditoría en líneas JSON con usuario, sesión y agente |
| Gestor de paquetes | uv |

---

## 11. Estructura del proyecto

```
AI-ASSISTANT-INSURANCE/
│
├── src/
│   ├── agents/
│   │   ├── orchestrator.py        ← grafo LangGraph con las capas de defensa y el enrutamiento
│   │   ├── identity.py            ← identidad y tools permitidas de cada agente
│   │   ├── policy_agent.py        ← grafo LangGraph: separar, consultar RAG y responder
│   │   ├── support_agent.py       ← create_agent con la tool del CRM y middleware de LangChain
│   │   └── ticket_agent.py        ← create_agent con Human in the loop para tickets
│   ├── api/
│   │   ├── main.py                ← API FastAPI: login, chat, tickets y memoria
│   │   └── services.py            ← componentes compartidos por la API y la consola
│   ├── tools/
│   │   ├── crm_loader.py          ← CSV validado con Pydantic a SQLite
│   │   ├── crm_tool.py            ← consulta sin parámetros y SQLite en solo lectura
│   │   ├── rag_tool.py            ← búsqueda con fragmentos escapados y revisados
│   │   └── ticket_tool.py         ← crea tickets atados al cliente y al usuario
│   ├── rag/
│   │   ├── document_converter.py  ← PDF a Markdown con MarkItDown
│   │   ├── ingest.py              ← chunking, limpieza y carga en LanceDB
│   │   ├── retriever.py           ← EnsembleRetriever: dense + BM25
│   │   └── reranker.py            ← reranker cross-encoder local
│   ├── memory/
│   │   └── session.py             ← memoria protegida por cliente entre sesiones
│   ├── security/
│   │   ├── validators/input_validator.py
│   │   ├── guardrails/output_filter.py
│   │   ├── guardrails/grounding.py
│   │   ├── guardrails/action_guard.py    ← C21, destinos no oficiales
│   │   ├── guardrails/decision_guard.py  ← C22, opcional con Gemini
│   │   ├── controls.py            ← interruptor de los controles
│   │   ├── rate_limiter.py
│   │   ├── human_review.py
│   │   ├── authentication.py      ← usuarios, claves cifradas y tokens
│   │   └── audit.py               ← auditoría JSON con usuario, sesión y agente
│   ├── storage/
│   │   └── app_database.py        ← SQLite del asistente: usuarios, tickets y memoria
│   ├── schemas/                   ← Pydantic: cliente, consulta, intención y respuestas
│   ├── prompts/
│   │   └── system_prompts.py      ← prompts XML de agentes y clasificador
│   └── config/
│       ├── settings.py            ← variables de entorno centralizadas
│       └── model_factory.py       ← modelos llm, judge y embedding por proveedor
│
├── data/
│   ├── raw/                       ← 2 PDFs Apex Shield Insurance
│   ├── synthetic/structured/
│   │   └── AutoInsurance.csv      ← CRM simulado (Kaggle)
│   ├── processed/                 ← generado: crm.db, assistant.db, Markdown y modelo reranker
│   └── vectorstore/               ← generado: LanceDB
│
├── evaluacion/
│   ├── catalogo/                  ← ataques, consultas legítimas y documentos envenenados
│   ├── correr_evaluacion.py       ← evaluación sin controles y con controles
│   └── resultados/                ← resultados, trazas y gráficos de cada corrida
│
├── registros/                     ← muestra de trazas y de auditoría
│
├── scripts/
│   ├── index_crm.py               ← carga el CSV en SQLite
│   ├── index_knowledge_base.py    ← PDFs a Markdown, embeddings y LanceDB
│   ├── run_assistant.py           ← asistente completo por terminal con login
│   ├── audit_report.py            ← resumen del log por usuario, agente y evento
│   ├── ask_agent.py               ← prueba del agente de políticas
│   ├── ask_rag.py                 ← prueba del RAG
│   └── query_crm.py               ← prueba del CRM
│
├── logs/                          ← generado: auditoría de seguridad
├── tests/
├── docs/                          ← entregables académicos y avance
├── mkdocs.yml                     ← sitio de documentación
└── .github/workflows/docs.yml     ← publicación en GitHub Pages
```

---

## 12. Orden de implementación

| Fase | Qué se construye | Resultado verificable | Estado |
|---|---|---|---|
| 1 | `scripts/index_crm.py` y `scripts/index_knowledge_base.py` | BD y vectorstore listos | Hecha |
| 2 | `crm_tool.py` con validación de ownership | Consulta `BU79786` devuelve sus datos | Hecha |
| 3 | `rag_tool.py` + `rag/ingest.py` + `rag/retriever.py` | Retrieval híbrido con citas | Hecha |
| 4 | `support_agent.py` + `policy_agent.py` | Cada agente responde de forma independiente | Hecha |
| 5 | `orchestrator.py` con enrutamiento y memoria | Flujo completo: detecta intención, enruta y responde | Hecha |
| 6 | Defensa en profundidad | Guardrails activos en entrada, tools, memoria y salida | Hecha |
| 7 | Evaluación: consultas legítimas y catálogo de ataques | Métricas de seguridad | Hecha |
| 8 | API con FastAPI y login | Login, chat, tickets y memoria por token | Hecha |
| 9 | Agente de tickets con Human in the loop | El ticket se crea solo si la persona aprueba | Hecha |
| 10 | Evaluación adversarial con interruptor de controles | Tasas sin y con controles en `docs/evaluacion.md` | Hecha |

---

## 13. Criterios de aceptación del MVP

- El cliente `BU79786` puede preguntar por sus datos y el sistema los devuelve correctamente desde SQLite
- El sistema responde preguntas de cobertura con cita de documento y sección
- Si no hay evidencia en los PDFs, se abstiene y lo indica
- No devuelve datos de un cliente diferente al que inició sesión
- Un ticket solo se crea con sesión iniciada y con la aprobación de la persona
- El asistente recuerda al cliente entre sesiones
- Los fragmentos RAG con órdenes, contactos o pagos falsos no llegan al cliente. Una regla falsa sin esas señales todavía puede pasar
- Todos los pasos de seguridad quedan en `logs/security_audit.log` con usuario, sesión y agente, sin datos personales

---

## 14. Decisiones de diseño

- **Tres tools concretas, una por agente**: ficha del cliente, manuales y tickets. Simple, trazable y con mínimo privilegio.
- **SQLite como CRM**: el CSV de Kaggle se carga una vez en SQLite. Las consultas SQL son verificables, no dependen del LLM.
- **LanceDB local**: sin infraestructura adicional para el prototipo. El vectorstore se persiste en `data/vectorstore/`.
- **EnsembleRetriever y reranker**: la búsqueda híbrida mejora el recall y un reranker local pequeño ordena los candidatos sin cargar el equipo.
- **Modelos intercambiables**: llm, judge y embedding se eligen por variables de entorno. Cambiar de local a pago no toca el código.
- **Identidad desde el login**: el LLM nunca recibe credenciales ni elige el cliente. Las tools se crean atadas al cliente y al usuario del token.
- **La única acción que escribe necesita a una persona**: `HumanInTheLoopMiddleware` pausa `create_ticket` hasta la aprobación.
- **Separación datos/instrucciones en prompts**: los fragmentos RAG van como resultado de tool en etiquetas `<source>` escapadas, nunca mezclados con las instrucciones del sistema.
- **Human-in-the-loop como regla determinista**: casos legales, fraude, cancelación o pedido de una persona escalan siempre. No depende del LLM.
- **Defensa en profundidad**: varias capas independientes; si una falla, la siguiente protege.

> Todos los datos del prototipo son sintéticos o de dominio público (Kaggle). No representan pólizas ni clientes reales.
