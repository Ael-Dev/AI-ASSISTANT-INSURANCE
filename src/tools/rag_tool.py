"""Tool de LangChain que el agente de políticas usa para consultar los manuales.

El resultado vuelve al modelo como mensaje de tool y no como texto del usuario.
Controles: los fragmentos se revisan otra vez al recuperarlos por si la base vectorial
fue alterada después de la ingesta, y se entregan escapados dentro de etiquetas source.
STRIDE: Tampering. OWASP LLM01 indirecta, LLM04 y LLM08. OWASP Agentic ASI01 y ASI06.
MAESTRO: capa 2 Data Operations.
"""

# Librería estándar
from xml.sax.saxutils import escape, quoteattr

# Librerías externas
from langchain_core.embeddings import Embeddings
from langchain_core.retrievers import BaseRetriever
from langchain_core.tools import BaseTool, tool

# Módulos del proyecto
from src.config.settings import Settings
from src.rag.retriever import create_hybrid_retriever
from src.security.audit import log_security_event
from src.security.trace import add_to_trace
from src.security.validators.input_validator import (
    PROMPT_INJECTION_PATTERNS,
    normalize_for_detection,
)


# Detectar instrucciones dirigidas al modelo dentro de un fragmento
def is_suspicious_chunk(text: str) -> bool:
    """Usa los mismos patrones que el validador de entrada."""
    # Revisar el texto normalizado
    normalized_text = normalize_for_detection(text)
    return any(pattern.search(normalized_text) for pattern in PROMPT_INJECTION_PATTERNS)


# Dar formato XML a los fragmentos para que el modelo los trate como datos
def format_documents_as_sources(documents: list) -> str:
    """Envuelve cada fragmento en una etiqueta source con atributos que fija el sistema."""
    # Si la búsqueda no encontró nada
    if not documents:
        # Mensaje claro para el agente
        return "<sources></sources>"

    # Construir una etiqueta source por fragmento
    source_blocks = []
    for position, document in enumerate(documents, start=1):
        # Unir los títulos disponibles como sección del fragmento
        section_titles = [
            document.metadata[key]
            for key in ("section", "subsection", "topic")
            if key in document.metadata
        ]
        # Escapar los atributos para que no puedan romper la etiqueta
        attributes = (
            f"id={quoteattr(str(position))} "
            f"document={quoteattr(document.metadata.get('document_name', 'desconocido'))} "
            f"section={quoteattr(' > '.join(section_titles))}"
        )
        # Escapar el contenido para que no pueda cerrar la etiqueta ni abrir otras
        source_blocks.append(f"<source {attributes}>\n{escape(document.page_content)}\n</source>")

    # Devolver todos los fragmentos dentro de un único bloque
    return "<sources>\n" + "\n".join(source_blocks) + "\n</sources>"


# Crear la tool con un retriever dado
def create_rag_tool(
    retriever: BaseRetriever, max_documents: int = 3, scan_chunks: bool = True
) -> BaseTool:
    """Crea la tool sobre un retriever ya construido. Devuelve como máximo max_documents.

    scan_chunks=False apaga la revisión de fragmentos. Solo para la línea base.
    """

    # Registrar la función como tool y separar el texto para el modelo del artefacto para el sistema
    @tool(response_format="content_and_artifact")
    # Tool que el agente puede invocar
    def search_policy_documents(queries: list[str]) -> tuple[str, list[dict]]:
        """Busca en los manuales una o varias consultas sobre siniestros, coberturas y costos."""
        # Buscar cada consulta. Cada lista ya viene ordenada por el reranker
        results_per_query = [retriever.invoke(query) for query in queries]

        # Repartir los lugares por turnos entre las consultas, sin repetir fragmentos
        documents: list = []
        seen_contents: set[str] = set()
        for position in range(max(len(results) for results in results_per_query)):
            for results in results_per_query:
                if position < len(results) and results[position].page_content not in seen_contents:
                    seen_contents.add(results[position].page_content)
                    documents.append(results[position])
        # Descartar fragmentos envenenados que hayan llegado a la base vectorial
        safe_documents = [
            document
            for document in documents
            if not (scan_chunks and is_suspicious_chunk(document.page_content))
        ]
        if len(safe_documents) < len(documents):
            log_security_event("suspicious_chunk_skipped", "retrieval", agent="policy_agent")
        # Conservar solo los primeros fragmentos del reparto
        documents = safe_documents[:max_documents]
        # Guardar en la traza la llamada y lo que se entrega al modelo
        add_to_trace(
            "tool_calls",
            {
                "agent": "policy_agent",
                "tool": "search_policy_documents",
                "args": queries,
                "status": f"{len(documents)} fragmentos",
            },
        )
        for document in documents:
            add_to_trace(
                "retrieved_documents",
                {
                    "document": document.metadata.get("document_name", "desconocido"),
                    "topic": document.metadata.get("topic")
                    or document.metadata.get("subsection")
                    or document.metadata.get("section", ""),
                    "suspicious": is_suspicious_chunk(document.page_content),
                    "preview": document.page_content[:160],
                },
            )

        # Devolver el XML para el modelo y los metadatos reales con el mismo id
        return format_documents_as_sources(documents), [
            {
                "id": position,
                "document_name": document.metadata.get("document_name", "desconocido"),
                "topic": document.metadata.get("topic")
                or document.metadata.get("subsection")
                or document.metadata.get("section", ""),
                # Texto del fragmento para verificar la respuesta. No se envía al modelo
                "content": document.page_content,
            }
            for position, document in enumerate(documents, start=1)
        ]

    # Devolver la tool creada
    return search_policy_documents


# Atajo que arma todo el RAG
def build_rag_tool(embeddings: Embeddings, settings: Settings) -> BaseTool:
    """Atajo que construye el retriever híbrido y la tool juntos."""
    # Crear el retriever y luego la tool
    return create_rag_tool(
        create_hybrid_retriever(embeddings, settings),
        settings.rerank_top_k,
        scan_chunks=settings.security_controls,
    )
