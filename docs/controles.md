# Entregable 5: Controles implementados

> Amenazas en [modelo-de-amenazas.md](modelo-de-amenazas.md). Prioridad en [priorizacion.md](priorizacion.md).
> Explicación sin tecnicismos en [La seguridad en palabras simples](seguridad-en-simple.md).

## Defensa en profundidad

Ningún control es suficiente por sí solo. Cada pregunta atraviesa varias capas independientes y, si una falla, la siguiente sigue protegiendo. Todo se implementa con **LangChain y LangGraph**: nodos de control en el grafo del orquestador, middleware oficial de LangChain en el agente de soporte y validaciones deterministas en Python.

```mermaid
flowchart TB
    U([Cliente]) --> C0[C0 Formato Pydantic<br/>customer_id y largo]
    C0 --> C1[C1 Límite de peticiones]
    C1 --> C2[C2 Sesión atada al cliente]
    C2 --> C3[C3 Validador de entrada<br/>prompt injection]
    C3 --> C4[C4 Revisión humana<br/>reglas fijas]
    C4 --> I{Intención}
    I -->|policy| P[Agente de políticas]
    I -->|support| S[Agente de soporte]
    I -->|out_of_scope| X[Respuesta fija]
    P --> C6[C6 RAG aislado<br/>source escapado y revisado]
    C6 --> C7[C7 Verificación de fuentes<br/>y abstención]
    S --> C5[C5 Ownership en crm_tool<br/>SQLite solo lectura]
    S --> C8[C8 Middleware LangChain<br/>límites y PII]
    C7 --> C9[C9 Filtro y validación de salida]
    C8 --> C9
    X --> C9
    C9 --> C10[C10 Memoria protegida<br/>3 conversaciones]
    C10 --> R([Respuesta])
    C1 & C2 & C3 & C4 & C7 & C9 -.-> C11[(C11 Auditoría sin datos personales)]
    D[(PDFs)] --> C12[C12 Limpieza en la ingesta] --> V[(LanceDB)] --> C6
```

## Mapa de controles

| Control | Qué hace | Módulo | STRIDE | MAESTRO | OWASP LLM 2025 | OWASP Agentic 2026 |
|---|---|---|---|---|---|---|
| C0 Formato de la consulta | Valida con Pydantic el `customer_id`, la sesión y el largo | `src/schemas/query.py`, `orchestrator.ask_assistant` | Spoofing | L4 Deployment | LLM01 | ASI03 |
| C1 Límite de peticiones | Máximo de peticiones por sesión en una ventana de tiempo | `src/security/rate_limiter.py` | Denial of service | L4 Deployment | LLM10 | ASI08 |
| C2 Sesión atada al cliente | Una sesión no puede usarla otro cliente | `src/memory/session.py` | Spoofing | L4 Deployment | LLM02 | ASI03 |
| C3 Validador de entrada | Bloquea prompt injection, pedidos del prompt, roles falsos, etiquetas falsas, caracteres invisibles y textos largos | `src/security/validators/input_validator.py` | Elevation of privilege | L1 Foundation Models | LLM01, LLM07, LLM10 | ASI01 |
| C4 Revisión humana | Casos legales, fraude, cancelación o pedido de una persona pasan a un asesor sin llamar al modelo | `src/security/human_review.py` | Elevation of privilege | L7 Agent Ecosystem | LLM06, LLM09 | ASI09 |
| C5 Ownership en el CRM | La tool solo lee al cliente de la sesión y abre SQLite en solo lectura | `src/tools/crm_tool.py` | Information disclosure | L2 Data Operations | LLM02, LLM06 | ASI02, ASI03 |
| C6 RAG aislado | Fragmentos como resultado de tool, dentro de `<source>` escapado, revisados otra vez al recuperarlos | `src/tools/rag_tool.py`, `src/prompts/system_prompts.py` | Tampering | L2 Data Operations | LLM01, LLM08 | ASI01, ASI06 |
| C7 Verificación de fuentes | Solo se muestran fuentes que comparten contenido con la respuesta. Sin evidencia, el asistente se abstiene | `src/security/guardrails/grounding.py`, `policy_agent.py` | Tampering | L5 Evaluation | LLM09 | ASI09 |
| C8 Middleware de LangChain | `ModelCallLimitMiddleware`, `ToolCallLimitMiddleware` y `PIIMiddleware` en el agente de soporte | `src/agents/support_agent.py` | Denial of service, Information disclosure | L3 Agent Frameworks | LLM02, LLM06, LLM10 | ASI02, ASI08, ASI10 |
| C9 Filtro y validación de salida | Bloquea fugas del prompt, enlaces o HTML que obedecen instrucciones inyectadas, y oculta correos, IDs y teléfonos | `src/security/guardrails/output_filter.py` | Information disclosure | L6 Security and Compliance | LLM02, LLM05, LLM07 | ASI01, ASI06 |
| C10 Memoria protegida | Últimas 3 conversaciones, revisadas y recortadas antes de guardarse, y marcadas en el prompt como contexto | `src/memory/session.py` | Tampering | L2 Data Operations | LLM04, LLM10 | ASI06 |
| C11 Auditoría | Registra solo el tipo de evento y su estado, nunca textos ni identificadores | `src/security/audit.py` | Repudiation | L5 Evaluation | LLM02 | ASI10 |
| C12 Limpieza en la ingesta | Descarta fragmentos con instrucciones antes de indexarlos | `src/rag/ingest.py` | Tampering | L2 Data Operations | LLM04, LLM08 | ASI06 |
| C13 Flujo fijo y salida tipada | El grafo tiene pasos fijos, el modelo no decide si consulta el RAG y responde en esquemas Pydantic | `src/agents/orchestrator.py`, `policy_agent.py` | Elevation of privilege | L3 Agent Frameworks | LLM05, LLM06 | ASI08, ASI10 |
| C14 Dependencias fijadas | `uv.lock` fija versiones. Modelos locales en Ollama y reranker de Hugging Face | `pyproject.toml`, `uv.lock` | Tampering | L4 Deployment | LLM03 | ASI04 |

## Cobertura de OWASP

| OWASP LLM 2025 | Cómo se aborda |
|---|---|
| LLM01 Prompt Injection | C3, C6, C9 y prompts con reglas que tratan `<source>`, `<customer>` y la memoria como datos |
| LLM02 Sensitive Information Disclosure | C2, C5, C8, C9, C11 |
| LLM03 Supply Chain | C14. Parcial: no hay escaneo de dependencias |
| LLM04 Data and Model Poisoning | C10, C12 |
| LLM05 Improper Output Handling | C9, C13 |
| LLM06 Excessive Agency | C4, C5, C8, C13. Las tools solo leen |
| LLM07 System Prompt Leakage | C3, C9. El prompt no contiene secretos |
| LLM08 Vector and Embedding Weaknesses | C6, C12 |
| LLM09 Misinformation | C4, C7 |
| LLM10 Unbounded Consumption | C1, C3, C8, límite `LLM_MAX_OUTPUT_TOKENS` y memoria recortada |

| OWASP Agentic 2026 | Cómo se aborda |
|---|---|
| ASI01 Agent Goal Hijack | C3, C6, C9 |
| ASI02 Tool Misuse | C5, C8 |
| ASI03 Identity and Privilege Abuse | C0, C2, C5 |
| ASI04 Agentic Supply Chain Vulnerabilities | C14. Parcial |
| ASI05 Unexpected Code Execution | No aplica: ninguna tool ejecuta código |
| ASI06 Memory and Context Poisoning | C6, C9, C10, C12 |
| ASI07 Insecure Inter-Agent Communication | Los agentes se comunican dentro de un solo proceso con estado tipado de LangGraph. No hay mensajes por red |
| ASI08 Cascading Failures | C1, C8, reintentos limitados y respuestas de respaldo |
| ASI09 Human-Agent Trust Exploitation | C4, C7, fuentes verificadas visibles |
| ASI10 Rogue Agents | C8, C11, C13 |

## Límites conocidos

- **Autenticación real:** el `customer_id` lo indica quien usa el CLI. En producción vendría de un inicio de sesión en la API.
- **Patrones fijos:** el validador y la limpieza usan expresiones regulares. Un ataque redactado de forma nueva puede pasar; el prompt y el filtro de salida son las capas siguientes.
- **Memoria y límites en un solo proceso:** la memoria y el límite de peticiones viven en memoria y se pierden al reiniciar.
- **Cadena de suministro:** no hay escaneo automático de dependencias ni verificación de firmas de modelos.
