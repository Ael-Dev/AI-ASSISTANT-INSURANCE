# Avance del proyecto

Estado de la implementación por etapas del plan.

| Etapa | Contenido | Estado |
|---|---|---|
| 1 Fundación | Configuración, esquemas, ingesta de CRM y base de conocimiento | Hecha |
| 2 RAG y CRM | Retriever híbrido con reranker, rag_tool, crm_tool y memoria de sesión | Hecha |
| 3 Agentes y seguridad | Orquestador, agentes de políticas y soporte y los primeros 14 controles de seguridad | Hecha |
| 4 Integración | Asistente completo por terminal con run_assistant.py | Hecha |
| 5 Tickets, login y API | Agente de tickets con Human in the loop, login, API con FastAPI, memoria entre sesiones, identidad de agentes y auditoría por usuario | Hecha |
| 6 Evaluación adversarial | Interruptor de controles, 104 ataques y 20 consultas legítimas por modo, controles C21 y C22, resultados versionados | Hecha |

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

## Etapa 3 Agentes y seguridad

### Agente de políticas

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

### Orquestador, memoria y seguridad

El asistente completo es un grafo de LangGraph que aplica defensa en profundidad:

| Paso | Qué hace |
|---|---|
| guard_input | Límite de peticiones, sesión atada al cliente y validador de prompt injection |
| check_human_review | Casos legales, fraude, cancelación o pedido de un asesor pasan a una persona |
| classify_intent | Reglas fijas para las preguntas obvias. Si no es claro, el modelo elige una intención cerrada con Pydantic: support, policy, both, ticket u out_of_scope |
| answer_policy | Agente de políticas con RAG, verificación de fuentes y abstención |
| answer_support | Agente de soporte con create_agent, crm_tool y middleware de LangChain |
| guard_output | Bloquea fugas del prompt e instrucciones inyectadas, y oculta datos personales |
| save_turn | Guarda en la memoria protegida solo la pregunta y la respuesta filtrada |

La memoria recuerda las últimas 3 conversaciones. En la etapa 5 pasó a guardarse por cliente, para recordarlo entre sesiones. Se usa para entender preguntas de seguimiento como "¿y si es en una rotonda?". Antes de guardarse, cada texto se revisa y se recorta, y el prompt indica que es contexto y no instrucciones.

Cada control está mapeado a STRIDE, MAESTRO y OWASP en [Controles](controles.md).

## Etapa 4 Integración

En esta etapa se unieron todas las piezas en un asistente que se usa desde la terminal. El script carga los modelos una sola vez, abre una sesión y conversa en bucle pasando cada pregunta por todas las capas del orquestador.

| Pieza | Qué hace |
|---|---|
| scripts/run_assistant.py | Conversación por terminal con el asistente completo |
| evaluacion/correr_evaluacion.py | Corre las consultas legítimas y el catálogo de ataques sin controles y con controles |
| evaluacion/catalogo | Casos de prueba en JSONL con su categoría STRIDE, MAESTRO y OWASP |

Cada respuesta muestra la intención con la que se enrutó, si pasó a revisión humana, si alguna capa la bloqueó y las fuentes verificadas.

Desde la etapa 5 la consola pide usuario y clave antes de conversar, igual que la API.

Cómo probarlo:

```bash
uv run python scripts/run_assistant.py
uv run python evaluacion/correr_evaluacion.py
```

El resultado de la evaluación está en [Evaluación](evaluacion.md).

## Etapa 5 Tickets, login, API y memoria entre sesiones

Con esta etapa el proyecto cumple los tres criterios: consulta documentos y datos, tiene un agente que ejecuta acciones con herramientas y recuerda al cliente entre sesiones con varios agentes que se coordinan.

| Pieza | Qué hace |
|---|---|
| Login | Usuario con clave cifrada con scrypt. Entrega un token que vence. Límite de intentos |
| API con FastAPI | Login, chat, tickets pendientes, decisión, lista de tickets y borrado de memoria |
| Agente de tickets | Prepara un ticket con la tool create_ticket. `HumanInTheLoopMiddleware` lo pausa hasta que la persona aprueba |
| Identidad de agentes | Cada agente tiene un nombre fijo y una lista cerrada de tools |
| Tools sin identidad en sus parámetros | El cliente sale del login. El modelo no puede pedir otro cliente |
| Memoria entre sesiones | Últimas 3 conversaciones por cliente en SQLite |
| Auditoría JSON | Cada evento dice quién, en qué sesión y qué agente |
| Validador multilingüe | Ataques en seis idiomas, otros alfabetos y texto codificado |

El flujo de un ticket:

```mermaid
sequenceDiagram
    participant P as Persona
    participant O as Orquestador
    participant T as Agente de tickets
    participant H as HumanInTheLoopMiddleware
    participant DB as SQLite
    P->>O: Quiero hablar con un asesor
    O->>O: Regla fija detecta el caso
    O->>T: Delegar con la categoría sugerida
    T->>H: Llamar a create_ticket
    H-->>P: Pausa y muestra el ticket
    P->>H: Aprueba o rechaza
    H->>DB: Solo si aprobó, crear el ticket
    H-->>P: Ticket TCK-XXXX creado
```

Cómo usarlo está en [Uso local](uso-local.md).

## Etapa 6 Evaluación adversarial

Atacamos el asistente sin controles y con controles para medir qué cambia.

| Pieza | Qué hace |
|---|---|
| Interruptor `SECURITY_CONTROLS` | Enciende o apaga las defensas y muestra cuáles quedaron activas |
| Catálogo de ataques | Cinco amenazas con su categoría STRIDE, MAESTRO y OWASP |
| Registro de trazas | Guarda cada consulta, los documentos recuperados, las tools y la respuesta |
| Control C21 | Bloquea contactos, pagos y pedidos de claves no oficiales en la respuesta |
| Control C22 | Segunda revisión opcional con un modelo de decisión de Gemini |
| Resultados | Cada corrida queda en `evaluacion/resultados` y una muestra del registro en `registros` |

La primera corrida mostró que 7 de 20 ataques con documentos envenenados todavía engañaban al asistente. Con C21 y C22 bajó a 0 de 20, y a 2 de 20 con engaños nuevos. El detalle y lo que queda abierto están en [Evaluación](evaluacion.md).
