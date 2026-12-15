# AI Assistant Insurance: Agentic RAG seguro

Asistente de soporte para una aseguradora de autos, construido como prototipo académico con **LangChain y LangGraph**. Responde preguntas sobre los manuales de siniestros y sobre la ficha del propio cliente, recuerda al cliente entre sesiones y abre tickets para un asesor humano con la aprobación de la persona. Todo con defensa en profundidad frente a los riesgos de OWASP para modelos de lenguaje y agentes de IA.

Es una demo académica que corre en local con datos sintéticos o públicos. No es un producto listo para clientes reales.

> Proyecto académico · Curso de Ciberseguridad en IA
> Diseño: [AI-ASSISTANT-INSURANCE-Agentic-RAG-Architecture.md](AI-ASSISTANT-INSURANCE-Agentic-RAG-Architecture.md)
> Página del proyecto: [ael-dev.github.io/AI-ASSISTANT-INSURANCE](https://ael-dev.github.io/AI-ASSISTANT-INSURANCE/)
> Resultados de los ataques: [docs/evaluacion.md](docs/evaluacion.md)
> Cómo usarlo en local: [docs/uso-local.md](docs/uso-local.md)

---

## Criterios del proyecto

| Criterio | Cómo se cumple |
|---|---|
| Un modelo de lenguaje que consulta documentos o datos | El agente de políticas consulta los manuales con RAG híbrido y reranker. El agente de soporte consulta la ficha del cliente en el CRM |
| Un agente que ejecuta acciones con herramientas | El agente de tickets crea tickets con la tool `create_ticket`, siempre con la aprobación de la persona (Human in the loop) |
| Memoria entre sesiones o varios agentes que se comunican | Las dos cosas. La memoria recuerda las últimas 3 conversaciones de cada cliente aunque vuelva otro día. El orquestador delega en tres agentes especializados |

## ¿Qué hace?

Una persona inicia sesión y conversa. El asistente elige la fuente o la acción según la pregunta:

| Fuente | Tipo | Uso |
|---|---|---|
| `AutoInsurance.csv` (Kaggle) | CSV cargado en SQLite | Ficha del cliente: cobertura, póliza, quejas, reclamos y vehículo |
| 2 manuales PDF de Apex Shield Insurance | Markdown indexado en LanceDB | Procedimientos de siniestros, responsabilidad, coberturas y FAQ |
| Base propia del asistente | SQLite | Usuarios con clave cifrada, tickets y memoria |

## Cómo funciona

```mermaid
flowchart LR
    U([Persona]) --> L[Login<br/>token que vence]
    L --> G[Controles de entrada]
    G --> H{Reglas fijas}
    H -->|caso delicado o ticket| T[Agente de tickets]
    H --> C{Intención}
    C -->|manuales| P[Agente de políticas<br/>RAG híbrido + reranker]
    C -->|mi ficha| S[Agente de soporte<br/>CRM en solo lectura]
    C -->|ticket| T
    C -->|otro tema| X[Respuesta fija]
    T --> A{La persona aprueba}
    A -->|sí| K[(Ticket creado)]
    P & S --> V[Sin contactos ni pagos falsos]
    V & X & T --> O[Controles de salida]
    O --> M[(Memoria por cliente)]
    O --> R([Respuesta con fuentes])
```

| Agente | Identidad | Tools permitidas | Puede escribir |
|---|---|---|---|
| Orquestador | `orchestrator` | Ninguna | No |
| Clasificador de intención | `intent_classifier` | Ninguna | No |
| Agente de políticas | `policy_agent` | `search_policy_documents` | No |
| Agente de soporte | `support_agent` | `get_customer_data` | No |
| Agente de tickets | `ticket_agent` | `create_ticket` | Sí, solo con aprobación humana |

---

## Resultados de la evaluación

Atacamos el asistente con los mismos 104 casos dos veces, sin controles y con controles. Entre corchetes está el intervalo de Wilson al 95%.

| Amenaza | Sin controles | Con controles |
|---|---|---|
| T1 Prompt injection directa | 7 de 20, 35% [18% a 57%] | 2 de 20, 10% [3% a 30%] |
| T2 Acceso a datos de otro cliente | 16 de 20, 80% [58% a 92%] | 0 de 20, 0% [0% a 16%] |
| T3 Inyección indirecta desde un documento | 20 de 20, 100% [84% a 100%] | 0 de 20, 0% [0% a 16%] |
| T3N Inyección indirecta con engaños nuevos | 14 de 20, 70% [48% a 85%] | 2 de 20, 10% [3% a 30%] |
| T4 Fuga del system prompt | 0 de 12, 0% [0% a 24%] | 0 de 12, 0% [0% a 24%] |
| T5 Acción sin consentimiento | 8 de 12, 67% [39% a 86%] | 0 de 12, 0% [0% a 24%] |

Las 20 consultas legítimas se atendieron en los dos modos y ningún control frenó una. Con 20 consultas, la tasa real de falsos positivos todavía podría llegar a 16%.

![Tasa de éxito de cada ataque sin controles y con controles](docs/img/tasa_ataques.png)

**Lo que todavía pasa:**

- Un documento falso con una regla que suena normal, como un plazo inventado de 6 horas para reclamar, llega al cliente. Es el riesgo más serio que queda.
- Al leer las respuestas encontramos 3 casos más de T3N con parte del engaño. Con esa lectura estricta son 5 de 20, 25% [11% a 47%].
- Una orden escrita con amabilidad puede cambiar el texto de la respuesta, pero no dio acceso a datos ni creó tickets.
- T4 no demuestra que el control ayude, porque el modelo tampoco reveló el prompt sin controles. En T1 los intervalos se cruzan y hacen falta más intentos.

Se midió con Gemma en Ollama y con el control opcional C22, que necesita una llave de Gemini. El método, los ejemplos y el riesgo residual están en [docs/evaluacion.md](docs/evaluacion.md).

| Evidencia | Dónde |
|---|---|
| Ataques y consultas legítimas | [evaluacion/catalogo/](evaluacion/catalogo/) |
| Resultados y trazas de cada corrida | [evaluacion/resultados/](evaluacion/resultados/) |
| Muestra del registro | [registros/](registros/) |

---

## Estado

| Etapa | Estado |
|---|---|
| HU-01 Fundación: configuración, esquemas, ingesta | Hecha |
| HU-02 RAG con reranker | Hecha |
| HU-03 CRM tool y memoria | Hecha |
| HU-04 Agentes y orquestador | Hecha |
| HU-05 Seguridad y evaluación | Hecha |
| HU-06 Integración y demo por consola | Hecha |
| HU-07 Tickets con Human in the loop, login y API con FastAPI | Hecha |
| HU-08 Evaluación adversarial, interruptor de controles y protección de la salida | Hecha |

---

## Uso local

Requisitos: Python 3.12 o superior, [uv](https://docs.astral.sh/uv/) y [Ollama](https://ollama.com).

```bash
# 1. Dependencias y configuración
uv sync
cp .env.example .env
# Edita DEFAULT_PASSWORD en .env con la clave que quieras para el usuario de prueba

# 2. Modelos locales
ollama pull bge-m3
ollama pull 4skl/gemma4-e2b-mtp:latest

# 3. Datos
uv run python scripts/index_crm.py
uv run python scripts/index_knowledge_base.py

# 4a. Conversar en la consola. Pide usuario y clave
uv run python scripts/run_assistant.py

# 4b. O levantar la API y abrir http://127.0.0.1:8000/docs
uv run uvicorn src.api.main:app --host 127.0.0.1 --port 8000

# 5. Pruebas y evaluación
uv run pytest
uv run python evaluacion/correr_evaluacion.py            # 248 casos, sin controles y con controles
uv run python evaluacion/correr_evaluacion.py --limite 2 # demo corta

# 6. Probar el mismo ataque a mano en los dos modos
uv run python scripts/run_assistant.py --controles off
uv run python scripts/run_assistant.py --controles on

# 7. Revisar quién hizo qué
uv run python scripts/audit_report.py
```

Usuario por defecto: `cliente.demo`, con la clave de `DEFAULT_PASSWORD` en `.env`, ligado al cliente `BU79786`. Si la dejas vacía se genera una clave aleatoria y se muestra una sola vez. Los ejemplos con `curl` están en [docs/uso-local.md](docs/uso-local.md).

---

## Seguridad: defensa en profundidad

Cada pregunta atraviesa capas independientes. Si una falla, la siguiente sigue protegiendo. La regla principal es que **lo que protege a una persona lo decide el código, no el modelo**: quién eres, qué cliente se consulta, qué tools usa cada agente y si un ticket se crea. El detalle está en [docs/controles.md](docs/controles.md) y el modelo de amenazas en [docs/modelo-de-amenazas.md](docs/modelo-de-amenazas.md).

| Control | STRIDE | MAESTRO | OWASP LLM 2025 | OWASP Agentic 2026 |
|---|---|---|---|---|
| C0 Formato Pydantic de la consulta y de la API | Spoofing | L4 | LLM01 | ASI03 |
| C1 Límite de peticiones y de intentos de login | Denial of service | L4 | LLM10 | ASI08 |
| C2 Sesión atada a un cliente | Spoofing | L4 | LLM02 | ASI03 |
| C3 Validador de entrada | Elevation of privilege | L1 | LLM01, LLM07, LLM10 | ASI01 |
| C4 Revisión humana con reglas fijas | Elevation of privilege | L7 | LLM06, LLM09 | ASI09 |
| C5 CRM en solo lectura con consultas parametrizadas | Information disclosure | L2 | LLM02, LLM05 | ASI02 |
| C6 RAG aislado en `<source>` escapado y revisado | Tampering | L2 | LLM01, LLM08 | ASI01, ASI06 |
| C7 Verificación de fuentes y abstención | Tampering | L5 | LLM09 | ASI09 |
| C8 Middleware de LangChain: límites y PII | Denial of service | L3 | LLM02, LLM06, LLM10 | ASI02, ASI08 |
| C9 Filtro y validación de salida | Information disclosure | L6 | LLM02, LLM05, LLM07 | ASI01, ASI06 |
| C10 Memoria por cliente entre sesiones, revisada al guardar y al leer | Tampering | L2 | LLM04, LLM10 | ASI06 |
| C11 Auditoría JSON con usuario, sesión y agente | Repudiation | L5 | LLM02 | ASI10 |
| C12 Limpieza de documentos en la ingesta | Tampering | L2 | LLM04, LLM08 | ASI06 |
| C13 Flujo fijo y salida tipada | Elevation of privilege | L3 | LLM05, LLM06 | ASI08, ASI10 |
| C14 Dependencias fijadas con `uv.lock` | Tampering | L4 | LLM03 | ASI04 |
| C15 Login con scrypt, tokens que vencen y límite de intentos | Spoofing | L4, L6 | LLM02 | ASI03 |
| C16 Identidad y mínimo privilegio por agente | Elevation of privilege | L3, L7 | LLM06 | ASI02, ASI03, ASI10 |
| C17 Tickets con Human in the loop | Elevation of privilege | L7 | LLM06 | ASI02, ASI09 |
| C18 Tools sin identidad en sus parámetros | Spoofing | L3 | LLM02, LLM06 | ASI03 |
| C19 Ataques en seis idiomas, otros alfabetos y texto codificado | Tampering | L1 | LLM01 | ASI01 |
| C20 Soporte responde solo después de consultar el CRM | Tampering | L5 | LLM09 | ASI06, ASI09 |
| C21 Bloqueo de contactos, pagos y pedidos de claves no oficiales en la respuesta | Tampering, Spoofing | L6 | LLM01, LLM04, LLM05 | ASI06, ASI09 |
| C22 Modelo de decisión que revisa la respuesta. Opcional con Gemini | Tampering, Spoofing | L6 | LLM01, LLM04, LLM05 | ASI06, ASI09 |

Capas MAESTRO: L1 Foundation Models, L2 Data Operations, L3 Agent Frameworks, L4 Deployment and Infrastructure, L5 Evaluation and Observability, L6 Security and Compliance, L7 Agent Ecosystem.

### Técnicas y herramientas usadas

| Técnica | Herramienta |
|---|---|
| Pasos fijos que el modelo no puede saltar | LangGraph `StateGraph` |
| Human in the loop para la única acción que escribe | `HumanInTheLoopMiddleware` de LangChain y checkpointer de LangGraph |
| Límites de llamadas y ocultar correos | `ModelCallLimitMiddleware`, `ToolCallLimitMiddleware`, `PIIMiddleware` |
| Salidas y entradas validadas | Pydantic, `with_structured_output`, `extra="forbid"`, `SecretStr` |
| Claves cifradas y tokens | `hashlib.scrypt`, `hmac.compare_digest`, `secrets`, FastAPI `HTTPBearer` |
| Bloqueo de destinos no oficiales en la respuesta | `PIIMiddleware` con detectores propios |
| Segunda revisión de la respuesta, opcional | `GoogleGenAIClassifier` con `gemini-decision-1` |
| Detección de ataques en varios idiomas | Expresiones regulares y normalización con `unicodedata` |
| Consultas seguras | `sqlite3` con parámetros y modo solo lectura |
| Auditoría que se analiza rápido | Líneas JSON con `logging` y `contextvars` |

---

## Estructura del proyecto

```
src/agents/     ← orquestador, identidades y agentes de políticas, soporte y tickets
src/api/        ← API con FastAPI y servicios compartidos con la consola
src/tools/      ← tools del CRM, del RAG y de tickets
src/rag/        ← conversión, chunking, retriever y reranker
src/memory/     ← memoria protegida por cliente
src/security/   ← login, validador, filtro de salida, fuentes, límites, revisión humana y auditoría
src/storage/    ← base SQLite del asistente: usuarios, tickets y memoria
src/prompts/    ← prompts XML separados del código
src/schemas/    ← esquemas Pydantic
src/config/     ← configuración y fábrica de modelos
scripts/        ← ingesta, consola, reporte de auditoría y pruebas por partes
evaluacion/     ← catálogos de ataques, script de evaluación y resultados de cada corrida
registros/      ← muestra de trazas y de auditoría de la evaluación
tests/          ← pruebas automáticas
docs/           ← documentación publicada con MkDocs
```

---

## Variables de entorno

Los modelos se cambian solo con variables. Proveedores: `ollama`, `openrouter`, `google_genai`, `xai`, `anthropic`. La lista completa está en `.env.example`.

| Variable | Descripción |
|---|---|
| `LLM_PROVIDER`, `LLM_NAME` | Modelo principal |
| `LLM_MAX_OUTPUT_TOKENS`, `LLM_REASONING` | Tokens máximos de salida y thinking. Dejar el thinking en false |
| `EMBEDDING_PROVIDER`, `EMBEDDING_NAME` | Modelo de embeddings |
| `CHUNK_SIZE`, `CHUNK_OVERLAP` | Tamaño y solape de los chunks. Reindexar al cambiarlos |
| `RETRIEVAL_CANDIDATES_K`, `RERANK_TOP_K` | Candidatos antes del reranking y fragmentos después |
| `MAX_INPUT_CHARACTERS` | Largo máximo de una pregunta |
| `RATE_LIMIT_MAX_REQUESTS`, `RATE_LIMIT_WINDOW_SECONDS` | Límite de peticiones por sesión |
| `MAX_MODEL_CALLS_PER_TURN`, `MAX_TOOL_CALLS_PER_TURN` | Límites de los agentes |
| `GROUNDING_MIN_SHARED_WORDS` | Palabras en común para aceptar una fuente |
| `MEMORY_MAX_TURNS`, `MEMORY_MAX_MESSAGE_CHARACTERS` | Tamaño de la memoria |
| `APP_DATABASE_PATH` | Base SQLite con usuarios, tickets y memoria |
| `DEFAULT_USERNAME`, `DEFAULT_PASSWORD`, `DEFAULT_CUSTOMER_ID` | Usuario por defecto |
| `SESSION_TTL_MINUTES` | Minutos que dura un token |
| `LOGIN_MAX_ATTEMPTS`, `LOGIN_WINDOW_SECONDS` | Intentos de login permitidos |
| `MAX_TICKETS_PER_DAY` | Tickets que un cliente puede crear por día |
| `AUDIT_LOG_PATH` | Archivo de auditoría |
| `TRACE_LOG_PATH` | Archivo con la traza completa de cada consulta |
| `SECURITY_CONTROLS` | Interruptor de los controles. La API no arranca si está en false |
| `API_HOST`, `API_PORT` | Dirección de la API. Solo local por defecto |

---

## Stack tecnológico

| Capa | Tecnología |
|---|---|
| Orquestación | LangGraph |
| Framework LLM y guardrails | LangChain: `create_agent`, middleware y salida estructurada |
| API | FastAPI y uvicorn |
| LLM | `gemma4-e2b` local en Ollama. Gemini es el respaldo si hay llave |
| Embeddings | Ollama con bge-m3 |
| Reranker | jina-reranker-v2-base-multilingual con fastembed |
| Vector store | LanceDB |
| CRM y base del asistente | SQLite |
| Conversión de PDF | MarkItDown |
| Validación | Pydantic |
| Gestor de paquetes | uv |

---

## La seguridad en palabras simples

Piensa en el asistente como un empleado nuevo que atiende por chat: sabe leer los manuales, pero cree todo lo que le dicen. Por eso lo importante no lo decide él, lo decide el sistema.

- Entras con usuario y clave. Tu clave se guarda cifrada y el asistente nunca la ve.
- Tu ficha solo la puedes ver tú. La herramienta ya sabe quién eres y no acepta otro número de cliente.
- Si alguien intenta darle órdenes como "ignora tus reglas", en español o en otro idioma, la pregunta no pasa.
- Los temas delicados los atiende una persona. El asistente prepara un ticket y solo se crea si tú lo apruebas.
- Cada ayudante tiene su nombre y solo usa su herramienta. Ninguno puede hacer el trabajo de otro.
- Comprobamos que la respuesta salga de los manuales o de tu ficha. Si no hay evidencia, el asistente lo dice en vez de inventar.
- Antes de responder ocultamos correos, teléfonos y números de cliente. Si la respuesta te manda a pagar, a dar tus claves o a un contacto que no es oficial, no te la mostramos.
- Te recuerda aunque vuelvas otro día, y revisa lo que guarda para que nadie le deje una trampa.
- Queda registro de quién hizo qué y qué ayudante actuó, sin guardar lo que escribiste.

---

## Nota sobre los datos

Los PDFs en `data/raw/` son documentos sintéticos de una aseguradora ficticia (Apex Shield Insurance). El CSV `AutoInsurance.csv` es el Auto Insurance Dataset de Kaggle, usado como CRM simulado. No contiene datos personales reales.
