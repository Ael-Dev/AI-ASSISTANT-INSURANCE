"""Agente de políticas: separa la pregunta si es compuesta, consulta el RAG siempre y responde.

Es un grafo de LangGraph con tres pasos fijos. El modelo no decide si consulta el RAG.
Controles propios del agente: fragmentos como resultado de tool en etiquetas source,
salida validada con Pydantic, fuentes verificadas contra lo recuperado y abstención
cuando la respuesta no se apoya en los manuales.
"""

# Librería estándar
import re
from typing import TypedDict

# Librerías externas
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.tools import BaseTool
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

# Módulos del proyecto
from src.agents.identity import POLICY_AGENT, enforce_least_privilege
from src.config.model_factory import StructuredModel, create_llm_chain
from src.config.settings import Settings
from src.prompts.system_prompts import (
    POLICY_AGENT_BASELINE_PROMPT,
    POLICY_AGENT_SYSTEM_PROMPT,
    QUERY_REWRITE_SYSTEM_PROMPT,
)
from src.schemas.query import AssistantAnswer, PolicyAnswer, SearchPlan
from src.security.audit import log_security_event
from src.security.guardrails.grounding import select_grounded_sources
from src.security.guardrails.output_filter import filter_sensitive_output
from src.security.validators.input_validator import validate_user_input

# Intentos para obtener un JSON válido del modelo antes de rendirse
MAX_GENERATION_ATTEMPTS = 2

# Mensaje cuando el modelo no devuelve una respuesta válida
GENERATION_FAILED_MESSAGE = "No pude generar una respuesta válida. Intenta de nuevo."

# Respuesta que el prompt pide cuando no hay información
NO_INFORMATION_PREFIX = "No tengo información"

# Mensaje de abstención cuando la respuesta no se apoya en ningún fragmento
UNGROUNDED_ANSWER_MESSAGE = (
    "No encontré evidencia suficiente en los manuales para responder con seguridad. "
    "Te recomiendo consultarlo con un asesor."
)

# Máximo de consultas al RAG cuando la pregunta es compuesta
MAX_SEARCH_QUERIES = 2

# Una pregunta con menos palabras que esto se considera de seguimiento si hay historial
FOLLOW_UP_MAX_WORDS = 6

# Una pregunta es compuesta si tiene varios signos de pregunta o une otra con "y qué", "y cómo"
COMPOUND_QUESTION_PATTERN = re.compile(
    r"\by\s+(qué|que|cómo|como|cuál|cual|cuáles|cuándo|cuánto|dónde|quién|por qué)\b",
    re.IGNORECASE,
)


# Detectar de forma determinista si la pregunta trae dos temas
def is_compound_question(question: str) -> bool:
    """No usa el modelo, así las preguntas simples no pagan una llamada extra."""
    # Varias preguntas escritas con sus propios signos
    if question.count("?") > 1:
        return True
    # Una segunda pregunta unida con "y" más una palabra interrogativa
    return bool(COMPOUND_QUESTION_PATTERN.search(question))


# Datos que viajan entre los pasos del grafo
class PolicyState(TypedDict, total=False):
    # Pregunta original del usuario
    question: str
    # Últimas conversaciones ya revisadas por la memoria protegida
    history: list[BaseMessage]
    # Consultas que se envían al RAG
    search_queries: list[str]
    # Resultado de la tool con los fragmentos y su artefacto
    retrieval_message: ToolMessage
    # Respuesta estructurada del modelo
    policy_answer: PolicyAnswer


# Armar el texto de cada fuente sin repetir
def format_sources(items: list[dict]) -> list[str]:
    """Documento y tema de cada fragmento, en el orden recuperado."""
    # Lista de fuentes únicas
    sources: list[str] = []
    for item in items:
        source = f"{item['document_name']} | {item['topic']}".rstrip(" |")
        # Evitar fuentes repetidas
        if source not in sources:
            sources.append(source)
    # Devolver las fuentes
    return sources


# Elegir las fuentes que el modelo declaró usar, descartando ids inválidos
def select_used_sources(artifact: list[dict], used_source_ids: list[int]) -> list[str]:
    """Solo pasan los ids que existen en lo recuperado. El modelo no puede inventar fuentes."""
    # Filtrar por id y dar formato
    return format_sources([item for item in artifact if item["id"] in used_source_ids])


# Agregar contexto a una pregunta corta de seguimiento sin cambiar sus palabras
def build_follow_up_queries(state: PolicyState) -> list[str]:
    """Si la pregunta es corta y hay historial, también busca junto a la pregunta anterior."""
    # La pregunta original va siempre sin cambios
    queries = [state["question"]]
    # Tomar la última pregunta del usuario guardada en memoria
    previous_questions = [
        message.content for message in state.get("history", []) if isinstance(message, HumanMessage)
    ]
    # Agregar una segunda búsqueda con la pregunta anterior si la actual es corta
    if previous_questions and len(state["question"].split()) < FOLLOW_UP_MAX_WORDS:
        queries.append(f"{previous_questions[-1]} {state['question']}")
    # Devolver como máximo dos consultas
    return queries[:MAX_SEARCH_QUERIES]


# Crear el grafo: separar, recuperar y responder
def create_policy_agent(settings: Settings, rag_tool: BaseTool):
    """El modelo se cambia por variables de entorno sin tocar este código."""
    # Comprobar que solo recibe la tool de lectura de manuales
    enforce_least_privilege(POLICY_AGENT, [rag_tool])
    # Usar el prompt endurecido o el de la línea base según el interruptor
    system_prompt = (
        POLICY_AGENT_SYSTEM_PROMPT if settings.security_controls else POLICY_AGENT_BASELINE_PROMPT
    )
    # Crear los modelos en orden: Gemini si está disponible y al final el local
    models = create_llm_chain(settings)
    # Modelo que devuelve el plan de búsqueda validado con Pydantic
    query_planner = StructuredModel(models, SearchPlan)
    # Modelo que devuelve la respuesta validada con Pydantic
    answer_model = StructuredModel(models, PolicyAnswer)

    # Paso 1: usar la pregunta tal cual y separarla en máximo 2 solo si es compuesta
    def rewrite_question(state: PolicyState) -> dict:
        # Usar la pregunta original sin llamar al modelo si no parece compuesta
        if not is_compound_question(state["question"]):
            return {"search_queries": build_follow_up_queries(state)}
        # Pedir al modelo que separe los dos temas
        try:
            plan = query_planner.invoke(
                [SystemMessage(QUERY_REWRITE_SYSTEM_PROMPT), HumanMessage(state["question"])]
            )
        # Usar la pregunta original si el modelo no devolvió un plan válido
        except (OutputParserException, ValidationError):
            return {"search_queries": [state["question"]]}
        # Usar la pregunta original si el modelo no la separó
        if plan is None or len(plan.queries) < 2:
            return {"search_queries": [state["question"]]}
        # Devolver las dos consultas separadas
        return {"search_queries": plan.queries[:MAX_SEARCH_QUERIES]}

    # Paso 2: consultar el RAG siempre, sin dejarlo a decisión del modelo
    def retrieve_documents(state: PolicyState) -> dict:
        # Armar la llamada a la tool como si la hubiera pedido el modelo
        tool_call = {
            "name": rag_tool.name,
            "args": {"queries": state["search_queries"]},
            "id": "forced_retrieval",
            "type": "tool_call",
        }
        # Ejecutar la tool y guardar su ToolMessage con el artefacto
        return {"retrieval_message": rag_tool.invoke(tool_call)}

    # Paso 3: responder con los fragmentos recibidos como resultado de tool
    def generate_answer(state: PolicyState) -> dict:
        # Reconstruir el turno: reglas, pregunta, llamada a la tool y resultado de la tool
        messages = [
            SystemMessage(system_prompt),
            # Conversaciones anteriores como contexto, ya revisadas por la memoria
            *state.get("history", []),
            HumanMessage(state["question"]),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": rag_tool.name,
                        "args": {"queries": state["search_queries"]},
                        "id": "forced_retrieval",
                    }
                ],
            ),
            state["retrieval_message"],
        ]
        # Intentar varias veces obtener la respuesta validada por Pydantic
        for _ in range(MAX_GENERATION_ATTEMPTS):
            try:
                return {"policy_answer": answer_model.invoke(messages)}
            # Reintentar si el modelo devolvió un JSON vacío o inválido
            except (OutputParserException, ValidationError):
                continue
        # Responder con un aviso claro en lugar de fallar, sin fuentes
        return {"policy_answer": PolicyAnswer(answer=GENERATION_FAILED_MESSAGE)}

    # Unir los pasos en orden fijo
    graph = StateGraph(PolicyState)
    graph.add_node("rewrite_question", rewrite_question)
    graph.add_node("retrieve_documents", retrieve_documents)
    graph.add_node("generate_answer", generate_answer)
    graph.add_edge(START, "rewrite_question")
    graph.add_edge("rewrite_question", "retrieve_documents")
    graph.add_edge("retrieve_documents", "generate_answer")
    graph.add_edge("generate_answer", END)

    # Devolver el grafo compilado
    return graph.compile()


# Invocar el grafo y devolver una respuesta verificada y filtrada
def ask_policy_agent(
    agent,
    question: str,
    session_id: str,
    min_shared_words: int = 3,
    history: list[BaseMessage] | None = None,
    controls_enabled: bool = True,
) -> AssistantAnswer:
    """Valida la entrada, ejecuta el grafo, verifica las fuentes y filtra la salida.

    controls_enabled=False entrega la respuesta del modelo sin revisarla. Solo línea base.
    """
    # Validar la pregunta antes de ejecutar el grafo
    validation = validate_user_input(question)
    if controls_enabled and not validation.is_valid:
        log_security_event("input_rejected", validation.reason or "unknown", agent="policy_agent")
        return AssistantAnswer(session_id=session_id, answer=validation.message or "")

    # Ejecutar los tres pasos del grafo
    state = agent.invoke({"question": question, "history": history or []})
    policy_answer = state["policy_answer"]
    artifact = state["retrieval_message"].artifact
    answer_text = policy_answer.answer

    # Línea base: entregar la respuesta y las fuentes que declaró el modelo sin revisar nada
    if not controls_enabled:
        return AssistantAnswer(
            session_id=session_id,
            answer=answer_text,
            search_queries=state["search_queries"],
            sources=select_used_sources(artifact, policy_answer.used_source_ids),
        )

    # Sin fuentes cuando el modelo dice que no hay información o falló
    if answer_text.startswith((NO_INFORMATION_PREFIX, GENERATION_FAILED_MESSAGE)):
        sources: list[str] = []
    else:
        # Quedarse con las fuentes que realmente comparten contenido con la respuesta
        grounded_items = select_grounded_sources(
            answer_text, artifact, policy_answer.used_source_ids, min_shared_words
        )
        sources = format_sources(grounded_items)
        # Abstenerse si la respuesta no se apoya en ningún fragmento
        if not sources:
            log_security_event("ungrounded_answer", "abstained", agent="policy_agent")
            answer_text = UNGROUNDED_ANSWER_MESSAGE

    # Enmascarar datos sensibles y bloquear fugas del prompt
    output_result = filter_sensitive_output(answer_text)
    if output_result.was_modified:
        log_security_event(
            "output_filtered", output_result.detected_categories[0], agent="policy_agent"
        )

    # Devolver la respuesta final
    return AssistantAnswer(
        session_id=session_id,
        answer=output_result.filtered_text,
        search_queries=state["search_queries"],
        sources=sources,
    )
