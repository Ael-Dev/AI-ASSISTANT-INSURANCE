# Entregable 2: Arquitectura del Sistema

> Documento completo con diagramas y decisiones de diseño:  
> [`AI-ASSISTANT-INSURANCE-Agentic-RAG-Architecture.md`](https://github.com/Ael-Dev/AI-ASSISTANT-INSURANCE/blob/main/AI-ASSISTANT-INSURANCE-Agentic-RAG-Architecture.md)

---

## Descripción general

El sistema implementa una arquitectura **Agentic RAG** con un orquestador central (LangGraph) y dos agentes especializados, cada uno con su propia tool de acceso a datos:

| Agente | Tool | Fuente de datos |
|---|---|---|
| Support Agent | `crm_tool` | SQLite ← `AutoInsurance.csv` (CRM simulado) |
| Policy Agent | `rag_tool` | LanceDB ← 2 PDFs operativos (RAG híbrido) |
| Orchestrator | Memoria protegida | Últimas 3 conversaciones por sesión, en memoria |

---

## Diagrama A: Arquitectura funcional

Vista limpia del sistema sin controles de seguridad. Para entender el flujo de datos.

```mermaid
flowchart TB
    U(["👤 Usuario / Cliente\n(ej: BU79786)"])
    UI["Chat UI / CLI"]
    ORCH["Orchestrator Agent\n(LangGraph)"]
    STATE[("Session State\nen memoria")]
    ROUTE{"¿Intención?"}

    SUPP["Support Agent"]
    POL["Policy Agent"]

    CRM_T["crm_tool\nTool Calling → SQL"]
    RAG_T["rag_tool\nTool Calling → LanceDB"]

    SQLITE[("CRM Simulado\nAutoInsurance.csv → SQLite")]
    VECTOR[("Vector Store\nLanceDB")]
    PDFS[("PDFs Operativos\n2 docs Apex Shield")]

    MEM[("Memoria protegida\n3 conversaciones")]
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

## Diagrama B: Arquitectura con controles de seguridad

Arquitectura implementada con sus capas de defensa en rojo. Cada control está detallado en [controles.md](controles.md).

```mermaid
flowchart TB
    U(["Cliente"]) --> CLI["CLI run_assistant.py"]
    CLI --> FMT["C0 Formato Pydantic"]
    FMT --> GI["C1 C2 C3 guard_input<br/>límite, sesión y validador"]
    GI -->|bloqueado| OUT
    GI --> HR["C4 Revisión humana"]
    HR -->|escala| OUT
    HR --> CL{"Clasificador de intención<br/>Pydantic"}
    CL -->|policy| POL["Agente de políticas<br/>LangGraph"]
    CL -->|support| SUP["Agente de soporte<br/>create_agent + middleware C8"]
    CL -->|both| POL & SUP
    CL -->|out_of_scope| OUT
    POL --> RAG["C6 rag_tool<br/>source escapado y revisado"]
    RAG --> VEC[("LanceDB")]
    PDF[("PDFs")] --> ING["C12 Limpieza en la ingesta"] --> VEC
    POL --> GR["C7 Verificación de fuentes"]
    SUP --> CRM["C5 crm_tool<br/>ownership y solo lectura"]
    CRM --> SQL[("SQLite")]
    GR --> OUT["C9 guard_output<br/>filtro y validación"]
    SUP --> OUT
    OUT --> MEM[("C10 Memoria protegida")]
    MEM --> CLI
    GI & HR & GR & OUT -.-> AUD[("C11 Auditoría")]

    style FMT fill:#c0392b,color:#fff
    style GI fill:#c0392b,color:#fff
    style HR fill:#c0392b,color:#fff
    style RAG fill:#c0392b,color:#fff
    style ING fill:#c0392b,color:#fff
    style GR fill:#c0392b,color:#fff
    style CRM fill:#c0392b,color:#fff
    style OUT fill:#c0392b,color:#fff
    style MEM fill:#c0392b,color:#fff
    style AUD fill:#c0392b,color:#fff
    style SUP fill:#c0392b,color:#fff
```

---

## Puntos de control de seguridad

| Nodo | Amenaza que mitiga | Módulo |
|---|---|---|
| guard_input | Consumo excesivo, sesión ajena, prompt injection | `src/agents/orchestrator.py`, `src/security/` |
| Revisión humana | Casos delicados resueltos por el modelo | `src/security/human_review.py` |
| rag_tool y limpieza en la ingesta | Instrucciones escondidas en los PDFs | `src/tools/rag_tool.py`, `src/rag/ingest.py` |
| Verificación de fuentes | Alucinación y fuentes falsas | `src/security/guardrails/grounding.py` |
| crm_tool | Acceso a datos de otro cliente | `src/tools/crm_tool.py` |
| Middleware del agente de soporte | Bucles, consumo y datos personales | `src/agents/support_agent.py` |
| guard_output | Fuga del prompt, enlaces maliciosos y datos personales | `src/security/guardrails/output_filter.py` |
| Memoria protegida | Envenenamiento de la memoria | `src/memory/session.py` |
| Auditoría | Falta de registro | `src/security/audit.py` |

Ver el análisis completo en [modelo-de-amenazas.md](modelo-de-amenazas.md).

---

## Decisiones de diseño clave

- **Dos tools concretas** (`crm_tool` + `rag_tool`) en lugar de múltiples agentes complejos: simple, trazable y suficiente para el scope del proyecto.
- **SQLite como CRM**: el CSV de Kaggle se carga una vez. Las consultas SQL son deterministas, verificables y no dependen del LLM.
- **EnsembleRetriever y reranker**: combina búsqueda semántica y BM25, y un reranker local ordena los candidatos.
- **Modelos intercambiables**: llm, judge y embedding cambian por variable de entorno.
- **Ownership check en el backend**: la validación de pertenencia de recursos nunca la hace el LLM.
- **Separación datos/instrucciones**: los fragmentos llegan como resultado de tool dentro de etiquetas `<source>` escapadas, nunca mezclados con las instrucciones del sistema.
- **Defensa en profundidad**: ver [controles.md](controles.md).
