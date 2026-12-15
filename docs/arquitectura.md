# Entregable 2: Arquitectura del Sistema

> Documento completo con diagramas y decisiones de diseño:  
> [`AI-ASSISTANT-INSURANCE-Agentic-RAG-Architecture.md`](https://github.com/Ael-Dev/AI-ASSISTANT-INSURANCE/blob/main/AI-ASSISTANT-INSURANCE-Agentic-RAG-Architecture.md)

---

## Descripción general

El sistema implementa una arquitectura **Agentic RAG** con un orquestador central (LangGraph) que delega en tres agentes especializados. Cada agente tiene una identidad y una sola tool:

| Agente | Identidad | Tool | Fuente de datos |
|---|---|---|---|
| Support Agent | `support_agent` | `get_customer_data` | SQLite ← `AutoInsurance.csv` (CRM simulado, solo lectura) |
| Policy Agent | `policy_agent` | `search_policy_documents` | LanceDB ← 2 PDFs operativos (RAG híbrido) |
| Ticket Agent | `ticket_agent` | `create_ticket` | SQLite del asistente. Solo con aprobación humana |
| Orchestrator | `orchestrator` | Ninguna | Memoria por cliente: últimas 3 conversaciones, guardadas entre sesiones |

La persona entra por la consola o por la API con FastAPI. En ambos casos inicia sesión y su identidad sale del login.

---

## Diagrama A: Arquitectura funcional

Vista limpia del sistema sin controles de seguridad. Para entender el flujo de datos.

```mermaid
flowchart TB
    U(["👤 Usuario con sesión iniciada\n(cliente.demo → BU79786)"])
    UI["Consola o API FastAPI"]
    ORCH["Orchestrator Agent\n(LangGraph)"]
    STATE[("Usuarios, tokens\ny sesiones")]
    ROUTE{"¿Intención?"}

    SUPP["Support Agent"]
    POL["Policy Agent"]
    TIC["Ticket Agent"]
    HUM{"¿La persona aprueba?"}
    TICK_T["ticket_tool"]

    CRM_T["crm_tool\nTool Calling → SQL"]
    RAG_T["rag_tool\nTool Calling → LanceDB"]

    SQLITE[("CRM Simulado\nAutoInsurance.csv → SQLite")]
    VECTOR[("Vector Store\nLanceDB")]
    PDFS[("PDFs Operativos\n2 docs Apex Shield")]

    MEM[("Memoria por cliente\n3 conversaciones")]
    RESP["Response Composer"]

    U --> UI
    UI --> ORCH
    ORCH <--> STATE
    ORCH <--> MEM
    ORCH --> ROUTE

    ROUTE -->|"Consulta cliente / póliza"| SUPP
    ROUTE -->|"Consulta cobertura / procedimiento"| POL
    ROUTE -->|"Consulta combinada"| SUPP & POL
    ROUTE -->|"Caso delicado o ticket"| TIC
    TIC --> HUM
    HUM -->|"sí"| TICK_T

    SUPP --> CRM_T
    CRM_T --> SQLITE

    POL --> RAG_T
    RAG_T --> VECTOR
    VECTOR -.->|"indexado"| PDFS

    SUPP --> RESP
    POL --> RESP
    HUM --> RESP
    RESP --> UI
    UI --> U
```

---

## Diagrama B: Arquitectura con controles de seguridad

Arquitectura implementada con sus capas de defensa en rojo. Cada control está detallado en [controles.md](controles.md).

```mermaid
flowchart TB
    U(["Persona"]) --> ENT["Consola run_assistant.py<br/>o API FastAPI"]
    ENT --> LOG["C15 Login<br/>scrypt y token que vence"]
    LOG --> FMT["C0 Formato Pydantic"]
    FMT --> GI["C1 C2 C3 C19 guard_input<br/>límite, sesión y validador multilingüe"]
    GI -->|bloqueado| OUT
    GI --> HR["C4 Revisión humana<br/>reglas fijas"]
    HR -->|caso delicado o ticket| TIC["Agente de tickets<br/>create_agent"]
    HR --> CL{"Clasificador de intención<br/>Pydantic"}
    CL -->|policy| POL["Agente de políticas<br/>LangGraph"]
    CL -->|support| SUP["Agente de soporte<br/>create_agent + middleware C8"]
    CL -->|both| POL & SUP
    CL -->|ticket| TIC
    CL -->|out_of_scope| OUT
    POL --> RAG["C6 rag_tool<br/>source escapado y revisado"]
    RAG --> VEC[("LanceDB")]
    PDF[("PDFs")] --> ING["C12 Limpieza en la ingesta"] --> VEC
    POL --> GR["C7 Verificación de fuentes"]
    SUP --> CRM["C5 C18 crm_tool<br/>sin parámetros y solo lectura"]
    CRM --> SQL[("SQLite CRM")]
    SUP --> EV["C20 Sin consulta al CRM<br/>no hay respuesta"]
    TIC --> HITL["C17 HumanInTheLoopMiddleware<br/>la persona aprueba"]
    HITL --> TT["ticket_tool"] --> APP[("SQLite del asistente")]
    GR --> OUT["C9 guard_output<br/>filtro y validación"]
    EV --> OUT
    HITL --> OUT
    OUT --> MEM[("C10 Memoria por cliente")]
    MEM --> APP
    MEM --> ENT
    ID["C16 Identidad y mínimo privilegio"] -.-> POL & SUP & TIC
    LOG & GI & HR & GR & HITL & OUT -.-> AUD[("C11 Auditoría JSON<br/>usuario, sesión y agente")]

    style LOG fill:#c0392b,color:#fff
    style FMT fill:#c0392b,color:#fff
    style GI fill:#c0392b,color:#fff
    style HR fill:#c0392b,color:#fff
    style RAG fill:#c0392b,color:#fff
    style ING fill:#c0392b,color:#fff
    style GR fill:#c0392b,color:#fff
    style CRM fill:#c0392b,color:#fff
    style EV fill:#c0392b,color:#fff
    style HITL fill:#c0392b,color:#fff
    style OUT fill:#c0392b,color:#fff
    style MEM fill:#c0392b,color:#fff
    style AUD fill:#c0392b,color:#fff
    style ID fill:#c0392b,color:#fff
```

---

## Puntos de control de seguridad

| Nodo | Amenaza que mitiga | Módulo |
|---|---|---|
| Login y API | Robo de claves, suplantación y fuerza bruta | `src/security/authentication.py`, `src/api/main.py` |
| guard_input | Consumo excesivo, sesión ajena, prompt injection en varios idiomas | `src/agents/orchestrator.py`, `src/security/` |
| Revisión humana | Casos delicados resueltos por el modelo | `src/security/human_review.py` |
| rag_tool y limpieza en la ingesta | Instrucciones escondidas en los PDFs | `src/tools/rag_tool.py`, `src/rag/ingest.py` |
| Verificación de fuentes | Alucinación y fuentes falsas | `src/security/guardrails/grounding.py` |
| crm_tool | Acceso a datos de otro cliente. La tool no recibe el cliente | `src/tools/crm_tool.py` |
| Agente de tickets | Acciones sin consentimiento. Human in the loop | `src/agents/ticket_agent.py`, `src/tools/ticket_tool.py` |
| Identidad de agentes | Agentes con más permisos de los necesarios | `src/agents/identity.py` |
| Middleware del agente de soporte | Bucles, consumo y datos personales | `src/agents/support_agent.py` |
| guard_output | Fuga del prompt, enlaces maliciosos y datos personales | `src/security/guardrails/output_filter.py` |
| Memoria protegida | Envenenamiento de la memoria | `src/memory/session.py` |
| Auditoría | Falta de registro de quién hizo qué | `src/security/audit.py` |

Ver el análisis completo en [modelo-de-amenazas.md](modelo-de-amenazas.md).

---

## Decisiones de diseño clave

- **Tres tools concretas** (`search_policy_documents`, `get_customer_data` y `create_ticket`), una por agente: simple, trazable y con mínimo privilegio.
- **Una sola acción que escribe:** crear tickets, y siempre con aprobación humana mediante `HumanInTheLoopMiddleware`.
- **Identidad desde el login:** el cliente y el usuario salen del token. Las tools se crean atadas a ellos y el modelo nunca recibe credenciales.
- **Memoria por cliente en SQLite:** recuerda al cliente entre sesiones.
- **SQLite como CRM**: el CSV de Kaggle se carga una vez. Las consultas SQL son deterministas, verificables y no dependen del LLM.
- **EnsembleRetriever y reranker**: combina búsqueda semántica y BM25, y un reranker local ordena los candidatos.
- **Modelos intercambiables**: llm, judge y embedding cambian por variable de entorno.
- **Decisiones deterministas**: quién es el usuario, qué cliente se consulta, qué tools usa cada agente y si un ticket se crea nunca lo decide el LLM.
- **Separación datos/instrucciones**: los fragmentos llegan como resultado de tool dentro de etiquetas `<source>` escapadas, nunca mezclados con las instrucciones del sistema.
- **Defensa en profundidad**: ver [controles.md](controles.md).
