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

## Diagrama B: Límites de confianza y controles

Cada recuadro es una zona de confianza. Cuando un dato cruza de una zona a otra pasa por un control, en rojo. El detalle de cada uno está en [controles.md](controles.md).

```mermaid
flowchart TB
    subgraph Z1["Zona no confiable: persona y documentos externos"]
        U(["Persona"])
        PDF[("PDFs")]
    end

    subgraph Z2["Zona de entrada: identidad y validación"]
        LOG["C15 Login"]
        FMT["C0 Formato Pydantic"]
        GI["C1 C2 C3 C19 guard_input"]
        HR["C4 Revisión humana por reglas"]
        ING["C12 Limpieza en la ingesta"]
    end

    subgraph Z3["Zona del modelo: su salida no es confiable"]
        CL{"Clasificador de intención"}
        POL["Agente de políticas"]
        SUP["Agente de soporte<br/>C8 middleware"]
        TIC["Agente de tickets"]
    end

    subgraph Z4["Zona de tools: mínimo privilegio"]
        RAG["C6 rag_tool"]
        CRM["C5 C18 crm_tool sin parámetros"]
        HITL["C17 Human in the loop"]
        TT["ticket_tool"]
    end

    subgraph Z5["Zona de datos"]
        VEC[("LanceDB")]
        SQL[("CRM solo lectura")]
        APP[("Usuarios, tickets y memoria C10")]
        AUD[("C11 Auditoría y trazas")]
    end

    subgraph Z6["Zona de salida"]
        GR["C7 C20 Evidencia"]
        ACT["C21 Destinos verificados"]
        DEC["C22 Revisión opcional"]
        OUT["C9 Filtro de salida"]
    end

    subgraph Z7["Servicio externo: Google, solo con llave"]
        GEM["gemini-decision-1"]
    end

    U --> LOG --> FMT --> GI --> HR
    PDF --> ING --> VEC
    GI -->|bloqueado| OUT
    HR -->|caso delicado| TIC
    HR --> CL
    CL --> POL & SUP & TIC
    CL -->|fuera de tema| OUT
    POL <--> RAG <--> VEC
    SUP <--> CRM <--> SQL
    TIC --> HITL -->|aprobado| TT --> APP
    POL & SUP --> GR --> ACT
    ACT -->|manuales| DEC --> OUT
    ACT -->|ficha| OUT
    DEC <-->|solo la respuesta| GEM
    HITL --> OUT
    OUT --> APP
    OUT --> U
    Z2 & Z4 & Z6 -.-> AUD

    classDef control fill:#c0392b,color:#fff
    class LOG,FMT,GI,HR,ING,RAG,CRM,HITL,GR,ACT,DEC,OUT,AUD control
```

Con llave de Gemini hay un cruce más que el diagrama no dibuja: si Ollama falla, la pregunta, los fragmentos y la ficha viajan a Google para que responda el modelo de respaldo. Sin llave nada sale de la máquina.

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
| Destinos verificados | Respuestas que mandan a pagar o a entregar claves | `src/security/guardrails/action_guard.py` |
| Modelo de decisión | Engaños que las reglas no conocen. Opcional con Gemini | `src/security/guardrails/decision_guard.py` |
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
