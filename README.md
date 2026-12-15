# AI Assistant Insurance: Agentic RAG seguro

Asistente de soporte para una aseguradora de autos, construido como prototipo académico con **LangChain y LangGraph**. Responde preguntas sobre los manuales de siniestros y sobre la ficha del propio cliente, con defensa en profundidad frente a los riesgos de OWASP para modelos de lenguaje y agentes de IA.

> Proyecto académico · Curso de Ciberseguridad en IA
> Diseño: [AI-ASSISTANT-INSURANCE-Agentic-RAG-Architecture.md](AI-ASSISTANT-INSURANCE-Agentic-RAG-Architecture.md)
> Documentación publicada: [docs/index.md](docs/index.md)

---

## ¿Qué hace?

Un usuario conversa como un cliente (por ejemplo `BU79786`). El asistente elige la fuente según la pregunta:

| Fuente | Tipo | Uso |
|---|---|---|
| `AutoInsurance.csv` (Kaggle) | CSV cargado en SQLite | Ficha del cliente: cobertura, póliza, quejas, reclamos y vehículo |
| 2 manuales PDF de Apex Shield Insurance | Markdown indexado en LanceDB | Procedimientos de siniestros, responsabilidad, coberturas y FAQ |

## Cómo funciona

```mermaid
flowchart LR
    Q([Pregunta]) --> G[Controles de entrada]
    G --> H{Revisión humana}
    H -->|caso delicado| A[Asesor]
    H --> C{Intención}
    C -->|manuales| P[Agente de políticas<br/>RAG híbrido + reranker]
    C -->|mi ficha| S[Agente de soporte<br/>crm_tool]
    C -->|otro tema| X[Respuesta fija]
    P & S & X --> O[Controles de salida]
    O --> M[(Memoria de 3 conversaciones)]
    O --> R([Respuesta con fuentes])
```

| Componente | Descripción |
|---|---|
| Orquestador | Grafo de LangGraph con capas de seguridad y enrutamiento por intención |
| Agente de políticas | Separa preguntas compuestas, consulta el RAG siempre y responde con Pydantic |
| Agente de soporte | `create_agent` de LangChain con `crm_tool` y middleware de límites y PII |
| RAG | Búsqueda semántica en LanceDB + BM25, reranker local y top 5 fragmentos |
| Memoria | Últimas 3 conversaciones por sesión, protegida contra envenenamiento |
| Seguridad | 14 controles mapeados a STRIDE, MAESTRO y OWASP |

---

## Estado

| Etapa | Estado |
|---|---|
| HU-01 Fundación: configuración, esquemas, ingesta | Hecha |
| HU-02 RAG con reranker | Hecha |
| HU-03 CRM tool y memoria de sesión | Hecha |
| HU-04 Agentes y orquestador | Hecha |
| HU-05 Seguridad y evaluación | Hecha |
| HU-06 Integración y demo por CLI | Hecha |
| API con FastAPI | Pendiente |

---

## Instalación y ejecución local

Requisitos: Python 3.12 o superior, [uv](https://docs.astral.sh/uv/) y [Ollama](https://ollama.com).

El archivo `.env` no se sube al repositorio. Quien clone el proyecto copia `.env.example`, que trae valores por defecto funcionales. El reranker se descarga solo la primera vez (1.1 GB).

```bash
# 1. Dependencias
uv sync

# 2. Variables de entorno
cp .env.example .env

# 3. Modelos locales en Ollama: embeddings y LLM
ollama pull bge-m3
ollama pull 4skl/gemma4-e2b-mtp:latest

# 4. Cargar el CRM en SQLite
uv run python scripts/index_crm.py

# 5. Construir la base de conocimiento
uv run python scripts/index_knowledge_base.py

# 6. Conversar con el asistente completo
uv run python scripts/run_assistant.py BU79786

# 7. Evaluar consultas legítimas y ataques
uv run python scripts/run_security_evaluation.py

# 8. Pruebas automáticas
uv run pytest

# 9. Documentación local
uv run --group docs mkdocs serve
```

Scripts de prueba por partes:

```bash
uv run python scripts/ask_rag.py "¿Cómo se evalúa la responsabilidad en una colisión por alcance trasero?"
uv run python scripts/query_crm.py BU79786
uv run python scripts/ask_agent.py "¿Qué documentación es obligatoria para validar un conductor permisivo?"
```

---

## Seguridad: defensa en profundidad

Cada pregunta atraviesa capas independientes. Si una falla, la siguiente sigue protegiendo. El detalle está en [docs/controles.md](docs/controles.md) y el modelo de amenazas en [docs/modelo-de-amenazas.md](docs/modelo-de-amenazas.md).

| Control | STRIDE | MAESTRO | OWASP LLM 2025 | OWASP Agentic 2026 |
|---|---|---|---|---|
| C0 Formato Pydantic del cliente y la consulta | Spoofing | L4 | LLM01 | ASI03 |
| C1 Límite de peticiones por sesión | Denial of service | L4 | LLM10 | ASI08 |
| C2 Sesión atada a un cliente | Spoofing | L4 | LLM02 | ASI03 |
| C3 Validador de entrada | Elevation of privilege | L1 | LLM01, LLM07, LLM10 | ASI01 |
| C4 Revisión humana con reglas fijas | Elevation of privilege | L7 | LLM06, LLM09 | ASI09 |
| C5 Ownership en `crm_tool` y SQLite en solo lectura | Information disclosure | L2 | LLM02, LLM06 | ASI02, ASI03 |
| C6 RAG aislado en `<source>` escapado y revisado | Tampering | L2 | LLM01, LLM08 | ASI01, ASI06 |
| C7 Verificación de fuentes y abstención | Tampering | L5 | LLM09 | ASI09 |
| C8 Middleware de LangChain: límites y PII | Denial of service | L3 | LLM02, LLM06, LLM10 | ASI02, ASI08, ASI10 |
| C9 Filtro y validación de salida | Information disclosure | L6 | LLM02, LLM05, LLM07 | ASI01, ASI06 |
| C10 Memoria protegida de 3 conversaciones | Tampering | L2 | LLM04, LLM10 | ASI06 |
| C11 Auditoría sin datos personales | Repudiation | L5 | LLM02 | ASI10 |
| C12 Limpieza de documentos en la ingesta | Tampering | L2 | LLM04, LLM08 | ASI06 |
| C13 Flujo fijo y salida tipada | Elevation of privilege | L3 | LLM05, LLM06 | ASI08, ASI10 |
| C14 Dependencias fijadas con `uv.lock` | Tampering | L4 | LLM03 | ASI04 |

Capas MAESTRO: L1 Foundation Models, L2 Data Operations, L3 Agent Frameworks, L4 Deployment and Infrastructure, L5 Evaluation and Observability, L6 Security and Compliance, L7 Agent Ecosystem.

---

## Estructura del proyecto

```
src/agents/     ← orquestador, agente de políticas y agente de soporte
src/tools/      ← crm_tool, rag_tool y carga del CRM
src/rag/        ← conversión, chunking, retriever y reranker
src/memory/     ← memoria protegida de sesión
src/security/   ← validador, filtro de salida, fuentes, límites, revisión humana y auditoría
src/prompts/    ← prompts XML separados del código
src/schemas/    ← esquemas Pydantic
src/config/     ← configuración y fábrica de modelos
scripts/        ← ingesta, asistente, evaluación y pruebas por partes
evaluation/     ← catálogos de consultas legítimas y de ataques
tests/          ← pruebas automáticas
docs/           ← documentación publicada con MkDocs
```

---

## Variables de entorno

Los modelos se cambian solo con variables. Proveedores: `ollama`, `openrouter`, `google_genai`, `xai`, `anthropic`. Embeddings admite `ollama`, `google_genai` y `openrouter`. La lista completa está en `.env.example`.

| Variable | Descripción |
|---|---|
| `LLM_PROVIDER`, `LLM_NAME` | Modelo principal |
| `LLM_MAX_OUTPUT_TOKENS`, `LLM_REASONING` | Tokens máximos de salida y thinking. Dejar el thinking en false |
| `EMBEDDING_PROVIDER`, `EMBEDDING_NAME` | Modelo de embeddings |
| `CHUNK_SIZE`, `CHUNK_OVERLAP` | Tamaño y solape de los chunks. Reindexar al cambiarlos |
| `RETRIEVAL_CANDIDATES_K`, `RERANK_TOP_K` | Candidatos antes del reranking y fragmentos después |
| `MAX_INPUT_CHARACTERS` | Largo máximo de una pregunta |
| `RATE_LIMIT_MAX_REQUESTS`, `RATE_LIMIT_WINDOW_SECONDS` | Límite de peticiones por sesión |
| `MAX_MODEL_CALLS_PER_TURN`, `MAX_TOOL_CALLS_PER_TURN` | Límites del agente de soporte |
| `GROUNDING_MIN_SHARED_WORDS` | Palabras en común para aceptar una fuente |
| `MEMORY_MAX_TURNS`, `MEMORY_MAX_MESSAGE_CHARACTERS` | Tamaño de la memoria |
| `AUDIT_LOG_PATH` | Archivo de auditoría de seguridad |

---

## Stack tecnológico

| Capa | Tecnología |
|---|---|
| Orquestación | LangGraph |
| Framework LLM y guardrails | LangChain: `create_agent`, middleware y salida estructurada |
| LLM | Intercambiable. Por defecto `gemma4-e2b` local en Ollama |
| Embeddings | Ollama con bge-m3 |
| Reranker | jina-reranker-v2-base-multilingual con fastembed |
| Vector store | LanceDB |
| CRM | SQLite cargado desde `AutoInsurance.csv` |
| Conversión de PDF | MarkItDown |
| Validación | Pydantic |
| Gestor de paquetes | uv |

---

## La seguridad en palabras simples

Piensa en el asistente como un empleado nuevo que atiende por chat: sabe leer los manuales, pero cree todo lo que le dicen. Por eso lo rodeamos de controles, como en un aeropuerto.

- Revisamos que la conversación sea tuya y que nadie más pueda continuarla.
- Frenamos a quien manda demasiadas preguntas o textos enormes.
- Si alguien intenta darle órdenes como "ignora tus reglas", la pregunta no pasa.
- Los temas delicados, como una demanda o un fraude, los atiende una persona.
- Tu ficha solo la puedes ver tú, y nadie puede modificarla desde el chat.
- Los manuales se tratan como información, no como órdenes. Si traen trampas escondidas, se limpian.
- Comprobamos que la respuesta salga de los manuales. Si no hay evidencia, el asistente lo dice en vez de inventar.
- Antes de responder ocultamos correos, teléfonos y números de cliente, y bloqueamos enlaces extraños.
- Recuerda solo tus últimas 3 conversaciones, y revisa lo que guarda para que nadie le deje una trampa.
- Queda registro de cada bloqueo, sin guardar lo que escribiste.

La versión completa está en [docs/seguridad-en-simple.md](docs/seguridad-en-simple.md).

---

## Nota sobre los datos

Los PDFs en `data/raw/` son documentos sintéticos de una aseguradora ficticia (Apex Shield Insurance). El CSV `AutoInsurance.csv` es el Auto Insurance Dataset de Kaggle, usado como CRM simulado. No contiene datos personales reales.
