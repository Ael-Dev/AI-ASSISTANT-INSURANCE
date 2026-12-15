# Entregable 5: Controles implementados

> Amenazas en [modelo-de-amenazas.md](modelo-de-amenazas.md). Prioridad en [priorizacion.md](priorizacion.md).

## Defensa en profundidad

Ningún control alcanza solo. Cada pregunta atraviesa varias capas independientes y, si una falla, la siguiente sigue protegiendo. Todo está construido con **LangChain y LangGraph**: nodos de control en el grafo del orquestador, middleware oficial de LangChain en los agentes y validaciones deterministas en Python.

```mermaid
flowchart TB
    U([Persona]) --> L[C15 Login<br/>clave cifrada y token que vence]
    L --> C0[C0 Formato Pydantic]
    C0 --> C1[C1 Límite de peticiones]
    C1 --> C2[C2 Sesión atada al cliente]
    C2 --> C3[C3 y C19 Validador de entrada<br/>varios idiomas]
    C3 --> C4[C4 Revisión humana<br/>reglas fijas]
    C4 -->|caso delicado o pedido de ticket| T[Agente de tickets]
    C4 --> I{Intención}
    I -->|policy| P[Agente de políticas]
    I -->|support| S[Agente de soporte]
    I -->|ticket| T
    I -->|out_of_scope| X[Respuesta fija]
    P --> C6[C6 RAG aislado y revisado]
    C6 --> C7[C7 Verificación de fuentes]
    S --> C5[C5 y C18 Tool del CRM<br/>sin parámetros, solo lectura]
    S --> C20[C20 Sin consulta al CRM no hay respuesta]
    T --> C17[C17 Human in the loop<br/>la persona aprueba]
    C7 & C20 & C17 & X --> C9[C9 Filtro de salida]
    C9 --> C10[C10 Memoria protegida<br/>por cliente entre sesiones]
    C10 --> R([Respuesta])
    C16[C16 Identidad y mínimo privilegio por agente] -.-> P & S & T
    L & C1 & C3 & C4 & C17 & C9 -.-> C11[(C11 Auditoría JSON<br/>quién, sesión y agente)]
    D[(PDFs)] --> C12[C12 Limpieza en la ingesta] --> V[(LanceDB)] --> C6
```

## Qué decide el código y qué decide el modelo

Un modelo de lenguaje puede equivocarse o ser engañado. Por eso todo lo que protege a una persona o a sus datos lo decide el código, de forma determinista. El modelo solo redacta, resume y clasifica dentro de opciones cerradas.

| Decisión | Quién decide | Cómo |
|---|---|---|
| Quién es el usuario y qué cliente le pertenece | Código | Login con clave cifrada y token. El modelo nunca ve la clave ni el token |
| Qué cliente consulta la tool del CRM | Código | El cliente queda fijo al crear la tool. La tool no tiene parámetros |
| Qué tools puede usar cada agente | Código | Lista cerrada por identidad que se revisa al crear el agente |
| Si una pregunta trae un ataque | Código | Expresiones regulares y `unicodedata` en seis idiomas |
| Si el caso va a un asesor o es un pedido de ticket | Código | Reglas fijas antes de llamar al modelo |
| Si un ticket se crea | La persona | `HumanInTheLoopMiddleware` pausa la tool hasta recibir aprobación |
| Para quién se crea el ticket | Código | La tool de tickets está atada al cliente y al usuario del login |
| Si se consulta el RAG | Código | El grafo siempre lo consulta, el modelo no puede saltarlo |
| Qué fuentes se muestran | Código | Solo las que comparten contenido con la respuesta |
| Si una respuesta de soporte es válida | Código | Solo si en ese turno se ejecutó la tool del CRM |
| Qué se guarda en memoria y qué se registra | Código | Textos revisados y eventos de una lista cerrada |
| La intención de la pregunta | Código y modelo | Reglas fijas para las preguntas obvias, como "mi póliza" o "¿cómo reporto?". Si no es claro, el modelo elige una opción de una lista cerrada validada con Pydantic |
| El texto de la respuesta y el resumen del ticket | Modelo | Luego pasan por el filtro de salida |

## Mapa de controles

| Control | Qué hace | Módulo | STRIDE | MAESTRO | OWASP LLM 2025 | OWASP Agentic 2026 |
|---|---|---|---|---|---|---|
| C0 Formato de la consulta | Valida con Pydantic el `customer_id`, la sesión y el largo. La API rechaza campos extra como `customer_id` en el cuerpo | `src/schemas/query.py`, `src/schemas/api.py` | Spoofing | L4 | LLM01 | ASI03 |
| C1 Límite de peticiones | Máximo de peticiones por sesión y de intentos de login | `src/security/rate_limiter.py` | Denial of service | L4 | LLM10 | ASI08 |
| C2 Sesión atada al cliente | Una sesión no puede usarla otro cliente | `src/memory/session.py` | Spoofing | L4 | LLM02 | ASI03 |
| C3 Validador de entrada | Bloquea prompt injection, pedidos del prompt, roles falsos, etiquetas falsas, caracteres invisibles y textos largos | `src/security/validators/input_validator.py` | Elevation of privilege | L1 | LLM01, LLM07, LLM10 | ASI01 |
| C4 Revisión humana | Casos legales, fraude, cancelación, pedido de asesor o de ticket se detectan con reglas fijas | `src/security/human_review.py` | Elevation of privilege | L7 | LLM06, LLM09 | ASI09 |
| C5 CRM en solo lectura | SQLite se abre en modo lectura y con consultas parametrizadas | `src/tools/crm_tool.py` | Information disclosure | L2 | LLM02, LLM05 | ASI02 |
| C6 RAG aislado | Fragmentos como resultado de tool, dentro de `<source>` escapado y revisados otra vez al recuperarlos | `src/tools/rag_tool.py` | Tampering | L2 | LLM01, LLM08 | ASI01, ASI06 |
| C7 Verificación de fuentes | Solo se muestran fuentes que coinciden con la respuesta. Sin evidencia el asistente se abstiene | `src/security/guardrails/grounding.py` | Tampering | L5 | LLM09 | ASI09 |
| C8 Middleware de LangChain | `ModelCallLimitMiddleware`, `ToolCallLimitMiddleware` y `PIIMiddleware` | `support_agent.py`, `ticket_agent.py` | Denial of service | L3 | LLM02, LLM06, LLM10 | ASI02, ASI08 |
| C9 Filtro de salida | Bloquea fugas del prompt, enlaces y HTML inyectados, y oculta correos, IDs y teléfonos | `src/security/guardrails/output_filter.py` | Information disclosure | L6 | LLM02, LLM05, LLM07 | ASI01, ASI06 |
| C10 Memoria protegida | Últimas 3 conversaciones por cliente en SQLite. Se revisan al guardar y al leer. Derecho al olvido | `src/memory/session.py` | Tampering | L2 | LLM04, LLM10 | ASI06 |
| C11 Auditoría JSON | Una línea por evento con hora, petición, usuario, sesión recortada, agente, evento y estado. Nunca textos, claves ni tokens | `src/security/audit.py`, `scripts/audit_report.py` | Repudiation | L5 | LLM02 | ASI10 |
| C12 Limpieza en la ingesta | Descarta fragmentos con instrucciones antes de indexarlos | `src/rag/ingest.py` | Tampering | L2 | LLM04, LLM08 | ASI06 |
| C13 Flujo fijo y salida tipada | El grafo tiene pasos fijos y las salidas del modelo son esquemas Pydantic | `orchestrator.py`, `policy_agent.py` | Elevation of privilege | L3 | LLM05, LLM06 | ASI08, ASI10 |
| C14 Dependencias fijadas | `uv.lock` fija versiones. Modelos locales en Ollama y Gemini opcional | `pyproject.toml`, `uv.lock` | Tampering | L4 | LLM03 | ASI04 |
| C15 Login seguro | Clave cifrada con scrypt y sal, comparación en tiempo constante, tokens aleatorios que vencen y se guardan como hash, mensaje único de error y límite de intentos | `src/security/authentication.py`, `src/api/main.py` | Spoofing | L4, L6 | LLM02 | ASI03 |
| C16 Identidad y mínimo privilegio | Cada agente tiene un `agent_id` y una lista cerrada de tools. Si recibe otra, no se crea | `src/agents/identity.py` | Elevation of privilege | L3, L7 | LLM06 | ASI02, ASI03, ASI10 |
| C17 Human in the loop | El agente de tickets propone y `HumanInTheLoopMiddleware` pausa la tool hasta que la persona aprueba o rechaza. Solo con login | `src/agents/ticket_agent.py`, `src/tools/ticket_tool.py` | Elevation of privilege | L7 | LLM06 | ASI02, ASI09 |
| C18 Tools sin identidad en sus parámetros | Las tools del CRM y de tickets reciben el cliente del login al crearse. El modelo no puede pedir otro cliente | `crm_tool.py`, `ticket_tool.py` | Spoofing, Information disclosure | L3 | LLM02, LLM06 | ASI03 |
| C19 Ataques en varios idiomas | Patrones en español, inglés, portugués, francés, italiano y alemán, solo alfabeto latino y bloqueo de texto codificado | `input_validator.py` | Tampering | L1 | LLM01 | ASI01 |
| C20 Respuesta de soporte con evidencia | Si el modelo responde sin consultar el CRM, se repite sin memoria. Si sigue sin consultarlo, no se entrega | `src/agents/support_agent.py` | Tampering | L5 | LLM09 | ASI06, ASI09 |

## Técnicas, librerías y herramientas usadas

| Técnica | Herramienta | Para qué |
|---|---|---|
| Grafo con pasos fijos y rutas condicionales | LangGraph `StateGraph` | Que el modelo no pueda saltarse controles |
| Agentes con tools y guardrails | LangChain `create_agent` y middleware | Límites de llamadas, ocultar correos y pausa humana |
| Human in the loop | `HumanInTheLoopMiddleware` y `InMemorySaver` de LangGraph | Pausar la tool `create_ticket` y retomarla con `Command(resume=...)` |
| Salidas tipadas | Pydantic y `with_structured_output` | Intención cerrada, respuestas y fuentes validadas |
| Validación de formatos de la API | Pydantic con `extra="forbid"` y `SecretStr` | Rechazar campos inesperados y no mostrar claves en errores |
| Autenticación | FastAPI `HTTPBearer` | El usuario sale del token y no del cuerpo |
| Cifrado de claves | `hashlib.scrypt` y `hmac.compare_digest` de Python | Guardar solo el hash y comparar sin dar pistas por tiempo |
| Tokens | `secrets.token_urlsafe` y SHA-256 | Tokens impredecibles que se guardan como hash |
| Normalización de texto | `unicodedata` NFKC y NFKD | Detectar ataques con letras raras, tildes o mayúsculas |
| Detección de ataques | Expresiones regulares en seis idiomas | Bloquear sin depender del modelo |
| Consultas seguras | `sqlite3` con parámetros y modo solo lectura | Evitar inyección SQL y escrituras en el CRM |
| Etiquetas de datos | `xml.sax.saxutils.escape` | Que un documento no cierre `<source>` ni `<customer>` |
| Auditoría | `logging` con líneas JSON y `contextvars` | Saber quién, en qué sesión y qué agente, en cada evento |
| Dependencias fijas | uv y `uv.lock` | Instalar siempre las mismas versiones |
| Modelos locales | Ollama y fastembed | Los datos no salen de la máquina si `GOOGLE_API_KEY` está vacía. Con llave, C22 envía a Google las respuestas de los manuales, y si Ollama falla también viajan la pregunta, los fragmentos y la ficha del cliente |

## Cobertura de OWASP

| OWASP LLM 2025 | Cómo se aborda |
|---|---|
| LLM01 Prompt Injection | C3, C6, C9, C19 y prompts que tratan `<source>`, `<customer>` y la memoria como datos |
| LLM02 Sensitive Information Disclosure | C2, C5, C8, C9, C11, C15, C18 |
| LLM03 Supply Chain | C14. Parcial: no hay escaneo de dependencias |
| LLM04 Data and Model Poisoning | C10, C12 |
| LLM05 Improper Output Handling | C5, C9, C13 |
| LLM06 Excessive Agency | C4, C8, C13, C16, C17, C18. La única tool que escribe necesita aprobación humana |
| LLM07 System Prompt Leakage | C3, C9. El prompt no contiene secretos |
| LLM08 Vector and Embedding Weaknesses | C6, C12 |
| LLM09 Misinformation | C4, C7, C20 |
| LLM10 Unbounded Consumption | C1, C3, C8, límite de tickets por día, `LLM_MAX_OUTPUT_TOKENS` y memoria recortada |

| OWASP Agentic 2026 | Cómo se aborda |
|---|---|
| ASI01 Agent Goal Hijack | C3, C6, C9, C19 |
| ASI02 Tool Misuse | C8, C16, C17. Un ticket por turno y límite diario |
| ASI03 Identity and Privilege Abuse | C0, C2, C15, C16, C18. El agente nunca recibe credenciales y actúa con los permisos del login |
| ASI04 Agentic Supply Chain Vulnerabilities | C14. Parcial |
| ASI05 Unexpected Code Execution | No aplica: ninguna tool ejecuta código |
| ASI06 Memory and Context Poisoning | C6, C9, C10, C12, C20 |
| ASI07 Insecure Inter-Agent Communication | Los agentes se comunican dentro de un proceso con estado tipado de LangGraph. Cada uno tiene identidad propia y queda en el log |
| ASI08 Cascading Failures | C1, C8, reintentos limitados y respuestas de respaldo |
| ASI09 Human-Agent Trust Exploitation | C4, C7, C17. La persona ve el ticket antes de aprobarlo |
| ASI10 Rogue Agents | C8, C11, C13, C16 |

## Límites conocidos

- **Patrones fijos:** el validador usa expresiones regulares. Un ataque redactado de una forma nueva puede pasar el primer filtro. Por eso existen el prompt, el filtro de salida y las tools sin parámetros de identidad.
- **Tokens y tickets pendientes en memoria:** se pierden al reiniciar la API. Para producción conviene Redis para los tokens y un checkpointer persistente como `PostgresSaver` para Human in the loop.
- **Un solo proceso:** el límite de peticiones vive en memoria. Con varios servidores haría falta un almacén compartido.
- **HTTPS:** la API corre en local en `127.0.0.1`. En producción debe ir detrás de HTTPS.
- **Cadena de suministro:** no hay escaneo automático de dependencias ni verificación de firmas de modelos.
