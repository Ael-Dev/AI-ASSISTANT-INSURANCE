
"""Agente de políticas: reformula, consulta el RAG de forma obligatoria y responde.

Es un grafo de LangGraph con tres pasos fijos. El modelo no decide si consulta el RAG.
Incluye validación de entradas y filtrado de información sensible en las salidas.
"""

# Librería estándar
import re
from typing import TypedDict

# Librerías externas
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

# Módulos del proyecto
from src.config.model_factory import create_default_llm
from src.config.settings import Settings
from src.prompts.system_prompts import (
    POLICY_AGENT_SYSTEM_PROMPT,
    QUERY_REWRITE_SYSTEM_PROMPT,
)
from src.schemas.query import AssistantAnswer, PolicyAnswer, SearchPlan

# Controles de seguridad
from src.security.validators.input_validator import validate_user_input
from src.security.guardrails.output_filter import filter_sensitive_output


# Intentos para obtener un JSON válido del modelo antes de rendirse
MAX_GENERATION_ATTEMPTS = 2

# Mensaje cuando el modelo no devuelve una respuesta válida
GENERATION_FAILED_MESSAGE = (
    "No pude generar una respuesta válida. Intenta de nuevo."
)

# Mensaje cuando el validador bloquea una pregunta
INPUT_BLOCKED_MESSAGE = (
    "Tu consulta fue bloqueada por el filtro de seguridad. "
    "Motivo: posible intento de manipulación de instrucciones. "
    "Revisa y reformula tu pregunta."
)

# Máximo de consultas al RAG cuando la pregunta es compuesta
MAX_SEARCH_QUERIES = 2

# Una pregunta es compuesta si tiene varios signos de pregunta
# o une otra con "y qué", "y cómo"
COMPOUND_QUESTION_PATTERN = re.compile(
    r"\by\s+(qué|que|cómo|como|cuál|cual|cuáles|cuándo|cuánto|dónde|quién|por qué)\b",
    re.IGNORECASE,
)


# Detectar de forma determinista si la pregunta trae dos temas
def is_compound_question(question: str) -> bool:
    """No usa el modelo, así las preguntas simples no pagan una llamada extra."""

    if question.count("?") > 1:
        return True

    return bool(COMPOUND_QUESTION_PATTERN.search(question))


# Datos que viajan entre los pasos del grafo
class PolicyState(TypedDict, total=False):
    question: str
    search_queries: list[str]
    retrieval_message: ToolMessage
    policy_answer: PolicyAnswer


# Elegir las fuentes que el modelo declaró usar, descartando ids inválidos
def select_used_sources(
    artifact: list[dict],
    used_source_ids: list[int],
) -> list[str]:
    """Solo pasan los ids que existen en lo recuperado."""

    sources: list[str] = []

    for item in artifact:
        if item["id"] in used_source_ids:
            source = f"{item['document_name']} | {item['topic']}".rstrip(" |")

            if source not in sources:
                sources.append(source)

    return sources


# Crear el grafo: reformular, recuperar y responder
def create_policy_agent(settings: Settings, rag_tool: BaseTool):
    """El modelo se cambia por variables de entorno sin tocar este código."""

    model = create_default_llm(settings)

    query_planner = model.with_structured_output(SearchPlan)
    answer_model = model.with_structured_output(PolicyAnswer)

    # Paso 1: reformular la pregunta si es compuesta
    def rewrite_question(state: PolicyState) -> dict:

        if not is_compound_question(state["question"]):
            return {"search_queries": [state["question"]]}

        try:
            plan = query_planner.invoke(
                [
                    SystemMessage(QUERY_REWRITE_SYSTEM_PROMPT),
                    HumanMessage(state["question"]),
                ]
            )

        except (OutputParserException, ValidationError):
            return {"search_queries": [state["question"]]}

        if plan is None or len(plan.queries) < 2:
            return {"search_queries": [state["question"]]}

        return {
            "search_queries": plan.queries[:MAX_SEARCH_QUERIES]
        }

    # Paso 2: consultar el RAG obligatoriamente
    def retrieve_documents(state: PolicyState) -> dict:

        tool_call = {
            "name": rag_tool.name,
            "args": {"queries": state["search_queries"]},
            "id": "forced_retrieval",
            "type": "tool_call",
        }

        return {
            "retrieval_message": rag_tool.invoke(tool_call)
        }

    # Paso 3: generar la respuesta usando los documentos recuperados
    def generate_answer(state: PolicyState) -> dict:

        messages = [
            SystemMessage(POLICY_AGENT_SYSTEM_PROMPT),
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

        for _ in range(MAX_GENERATION_ATTEMPTS):
            try:
                return {
                    "policy_answer": answer_model.invoke(messages)
                }

            except (OutputParserException, ValidationError):
                continue

        return {
            "policy_answer": PolicyAnswer(
                answer=GENERATION_FAILED_MESSAGE
            )
        }

    # Construir el grafo con los tres pasos en orden fijo
    graph = StateGraph(PolicyState)

    graph.add_node("rewrite_question", rewrite_question)
    graph.add_node("retrieve_documents", retrieve_documents)
    graph.add_node("generate_answer", generate_answer)

    graph.add_edge(START, "rewrite_question")
    graph.add_edge("rewrite_question", "retrieve_documents")
    graph.add_edge("retrieve_documents", "generate_answer")
    graph.add_edge("generate_answer", END)

    return graph.compile()


# Invocar el grafo y devolver la respuesta con las fuentes realmente usadas
def ask_policy_agent(
    agent,
    question: str,
    session_id: str,
) -> AssistantAnswer:
    """Valida la entrada, ejecuta el agente y filtra la respuesta."""

    # 1. Validar la pregunta antes de ejecutar LangGraph
    validation = validate_user_input(question)

    # Si la pregunta no es válida, bloquear la ejecución
    if not validation.is_valid:
        return AssistantAnswer(
            session_id=session_id,
            answer=validation.message or INPUT_BLOCKED_MESSAGE,
            search_queries=[],
            sources=[],
        )

    # 2. Ejecutar los tres pasos del grafo
    state = agent.invoke({"question": question})

    policy_answer = state["policy_answer"]
    artifact = state["retrieval_message"].artifact

    # 3. Validar las fuentes declaradas por el modelo
    sources = select_used_sources(
        artifact,
        policy_answer.used_source_ids,
    )

    # 4. Filtrar información sensible de la respuesta
    output_result = filter_sensitive_output(
        policy_answer.answer
    )

    # 5. Devolver la respuesta con el esquema original
    return AssistantAnswer(
        session_id=session_id,
        answer=output_result.filtered_text,
        search_queries=state["search_queries"],
        sources=sources,
    )

