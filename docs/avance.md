# Avance del proyecto

Estado de la implementación por etapas del plan.

| Etapa | Contenido | Estado |
|---|---|---|
| 1 Fundación | Configuración, esquemas, ingesta de CRM y base de conocimiento | Hecha |
| 2 RAG y CRM | Retriever híbrido con reranker, rag_tool, crm_tool y memoria de sesión | Hecha |
| 3 Agentes y seguridad | Orquestador, agentes de políticas y soporte, 14 controles de seguridad y evaluación | Hecha |
| 4 Integración | Asistente completo por terminal con run_assistant.py | Hecha |
| 5 API | Endpoint con FastAPI | Pendiente |

## Etapa 1 Fundación

### Modelos intercambiables

Cada rol tiene su propio modelo y se cambia solo por variables de entorno. Los roles son llm, judge y embedding.

| Proveedor | Chat | Embeddings |
|---|---|---|
| ollama | Si | Si |
| openrouter | Si | Si |
| google_genai | Si | Si |
| xai | Si | No |
| anthropic | Si | No |

```bash
# Local
LLM_PROVIDER=ollama
LLM_NAME=4skl/gemma4-e2b-mtp:latest

# De pago
LLM_PROVIDER=anthropic
LLM_NAME=claude-sonnet-5-5
```

### Flujo de ingesta

Son dos scripts independientes. index_crm.py carga SQLite e index_knowledge_base.py construye los embeddings.

```mermaid
flowchart LR
    CSV[AutoInsurance.csv] --> VAL[Validación Pydantic] --> SQL[(SQLite CRM)]
    PDF[PDFs Apex Shield] --> MD[MarkItDown a Markdown] --> CH[Chunks] --> EMB[Embeddings] --> VEC[(LanceDB)]
```

### Cómo ejecutarlo

```bash
uv sync
cp .env.example .env
ollama pull bge-m3
uv run python scripts/index_crm.py
uv run python scripts/index_knowledge_base.py
uv run pytest
```

### Resultados de la primera ejecución

| Medida | Valor |
|---|---|
| Clientes cargados en SQLite | 9133 |
| Filas descartadas por validación | 2 |
| PDFs convertidos a Markdown | 2 |
| Chunks indexados en LanceDB | 227 |
| Pruebas automáticas | 10 aprobadas |

## Etapa 2 RAG

La base vectorial es LanceDB, local y sin servidor. Todo vive en las carpetas originales del proyecto.

| Archivo | Función |
|---|---|
| src/rag/ingest.py | Chunking y carga en LanceDB |
| src/rag/retriever.py | EnsembleRetriever con búsqueda semántica y BM25 |
| src/rag/reranker.py | Reranker local que ordena los candidatos |
| src/tools/rag_tool.py | Tool que devuelve fragmentos con la fuente para citar |

```mermaid
flowchart LR
    Q[Pregunta] --> D[Semántica LanceDB]
    Q --> B[BM25]
    D --> E[EnsembleRetriever]
    B --> E
    E --> R[Reranker]
    R --> T[rag_tool con citas]
```

Los pesos y la cantidad de fragmentos se cambian con DENSE_WEIGHT y BM25_WEIGHT. Los candidatos antes del reranking se definen con RETRIEVAL_CANDIDATES_K y los que se devuelven después con RERANK_TOP_K.

Reranker: jina-reranker-v2-base-multilingual, local, con 4 hilos de CPU para no competir con el LLM. Se eligió frente a bge-reranker-v2-m3 porque acertó igual en las pruebas y fue el doble de rápido.

Chunking: los títulos de los PDFs se recuperan como encabezados para que cada pregunta o subsección quede completa en un fragmento.

Nota técnica: la librería langchain-lancedb sobrescribe el metadato source, por eso el nombre del documento se guarda como document_name.

## Agente de políticas

Grafo de LangGraph con tres pasos fijos. El modelo no decide si consulta el RAG.

```mermaid
flowchart LR
    Q[Pregunta] --> R[Separar solo si es compuesta]
    R --> T[Consultar el RAG siempre]
    T --> G[Responder con Pydantic]
    G --> S[Validar fuentes usadas]
```

| Paso | Detalle |
|---|---|
| Separar | La pregunta va tal cual al RAG. Solo si es compuesta, el modelo la separa en máximo 2 consultas con un SearchPlan |
| Consultar | La tool reparte los lugares por turnos entre las consultas, entrega 5 fragmentos sin repetir como resultado de tool en etiquetas source con id |
| Responder | El modelo devuelve un PolicyAnswer con la respuesta y los ids de las fuentes que usó |
| Validar | El sistema descarta los ids que no existen y muestra solo las fuentes declaradas y válidas |

Archivos: src/agents/policy_agent.py, src/prompts/system_prompts.py, src/schemas/query.py y scripts/ask_agent.py.

El system prompt lleva solo reglas. El usuario envía solo la pregunta. El contenido de cada fragmento se escapa para que no pueda cerrar la etiqueta ni inyectar instrucciones.

## Etapa 3 Orquestador, memoria y seguridad

El asistente completo es un grafo de LangGraph que aplica defensa en profundidad:

| Paso | Qué hace |
|---|---|
| guard_input | Límite de peticiones, sesión atada al cliente y validador de prompt injection |
| check_human_review | Casos legales, fraude, cancelación o pedido de un asesor pasan a una persona |
| classify_intent | El modelo elige una intención cerrada con Pydantic: support, policy, both u out_of_scope |
| answer_policy | Agente de políticas con RAG, verificación de fuentes y abstención |
| answer_support | Agente de soporte con create_agent, crm_tool y middleware de LangChain |
| guard_output | Bloquea fugas del prompt e instrucciones inyectadas, y oculta datos personales |
| save_turn | Guarda en la memoria protegida solo la pregunta y la respuesta filtrada |

La memoria recuerda las últimas 3 conversaciones de cada sesión. Se usa para entender preguntas de seguimiento como "¿y si es en una rotonda?". Antes de guardarse, cada texto se revisa y se recorta, y el prompt indica que es contexto y no instrucciones.

Cada control está mapeado a STRIDE, MAESTRO y OWASP en [Controles](controles.md). La explicación sin tecnicismos está en [La seguridad en palabras simples](seguridad-en-simple.md).

Cómo probarlo:

```bash
uv run python scripts/run_assistant.py BU79786
uv run python scripts/run_security_evaluation.py
```
