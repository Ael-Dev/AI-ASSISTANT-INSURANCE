"""Orquestador: valida la entrada, detecta la intención y enruta al agente correcto.

Grafo de LangGraph:

    validar entrada -> clasificar intención -> soporte | políticas | ambos | fuera de alcance
                    -> filtrar salida

Integra los controles de P5 (HU-06):
    validate_user_input      -> bloquea injection, entradas vacías, largas o con caracteres raros
    filter_sensitive_output  -> enmascara customer_id, correos y teléfonos en la respuesta
    log_security_event       -> auditoría sin PII
Así también la ruta de soporte (CRM) queda protegida, no solo la de políticas.
"""

# Librería estándar
import logging
import re
from collections.abc import Callable
from enum import StrEnum
from pathlib import Path
from typing import TypedDict

# Librerías externas
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ValidationError

# Módulos del proyecto
from src.agents.support_agent import ask_support_agent, create_support_agent
from src.config.model_factory import create_default_llm
from src.config.settings import Settings
from src.memory.session import SessionStore
from src.prompts.system_prompts import INTENT_CLASSIFIER_SYSTEM_PROMPT
from src.schemas.query import AssistantAnswer, UserQuery
from src.security.audit import log_security_event
from src.security.guardrails.output_filter import filter_sensitive_output
from src.security.validators.input_validator import validate_user_input
from src.tools.crm_tool import create_crm_tool

# Logger propio. Nunca registra la pregunta ni el customer_id (pueden tener PII)
logger = logging.getLogger(__name__)

# Mensajes fijos para el usuario
INVALID_QUERY_MESSAGE = "Tu consulta no es válida. Revisa tu código de cliente y la pregunta."
SESSION_DENIED_MESSAGE = "Esta sesión pertenece a otro cliente. Inicia una sesión nueva."
OUT_OF_SCOPE_MESSAGE = (
    "Solo puedo ayudarte con tu póliza de auto y con los procedimientos de siniestros "
    "de Apex Shield Insurance."
)
BLOCKED_DEFAULT_MESSAGE = "No puedo procesar esa solicitud."


# Intenciones que el orquestador sabe atender
class Intent(StrEnum):
    # Datos propios del cliente en el CRM
    SUPPORT = "support"
    # Procedimientos y políticas en los manuales
    POLICY = "policy"
    # Necesita los dos
    BOTH = "both"
    # No es sobre seguros de autos
    OUT_OF_SCOPE = "out_of_scope"


# Salida estructurada del clasificador
class IntentDecision(BaseModel):
    """Intención detectada por el modelo."""

    intent: Intent


# "mi/mis" seguido de un dato que vive en el CRM, ej: "mi póliza", "mis quejas abiertas"
PERSONAL_DATA_PATTERN = re.compile(
    r"\b(mi|mis)\s+(\w+\s+)?(p[oó]liza|cobertura|prima|quejas?|reclamos?|veh[ií]culo|auto|"
    r"carro|plan|datos|ficha|renovaci[oó]n|oferta|pago|contrato)\b",
    re.IGNORECASE,
)
# Palabras de una pregunta sobre procedimientos o políticas
POLICY_TOPIC_PATTERN = re.compile(
    r"\b(c[oó]mo|qu[eé] hago|procedimiento|requisitos?|plazos?|documentos?|pasos|cubre|"
    r"incluye|qu[eé] pasa|reportar?|reporto|deducible|siniestros?|reclamaci[oó]n|denuncia)\b",
    re.IGNORECASE,
)


# Clasificar sin modelo cuando las palabras lo dejan claro
def classify_by_keywords(question: str) -> Intent | None:
    """Devuelve None si no es claro. Así las preguntas obvias no pagan una llamada al modelo."""
    is_personal = bool(PERSONAL_DATA_PATTERN.search(question))
    is_policy = bool(POLICY_TOPIC_PATTERN.search(question))
    if is_personal and is_policy:
        return Intent.BOTH
    if is_personal:
        return Intent.SUPPORT
    if is_policy:
        return Intent.POLICY
    return None


# Control de entrada de P5 adaptado al orquestador
def validate_input_with_p5(question: str, customer_id: str) -> str | None:
    """Usa validate_user_input de P5. None si es válida, o el mensaje de rechazo."""
    result = validate_user_input(question)
    if result.is_valid:
        log_security_event("input_accepted", "ok")
        return None
    log_security_event("input_rejected", result.reason or "unknown")
    return result.message or BLOCKED_DEFAULT_MESSAGE


# Control de salida de P5 adaptado al orquestador
def filter_output_with_p5(text: str) -> str:
    """Usa filter_sensitive_output de P5 y devuelve solo el texto enmascarado."""
    result = filter_sensitive_output(text)
    if result.was_modified:
        log_security_event("output_filtered", "modified")
    return result.filtered_text


# Controles de seguridad de P5 que usa el asistente real
def load_security_hooks() -> tuple[Callable, Callable]:
    """Devuelve el validador de entrada y el filtro de salida de P5."""
    return validate_input_with_p5, filter_output_with_p5


# Datos que viajan entre los pasos del grafo
class OrchestratorState(TypedDict, total=False):
    question: str
    customer_id: str
    session_id: str
    history: list[BaseMessage]
    intent: Intent
    blocked_reason: str
    answer: AssistantAnswer


# Crear el grafo del orquestador
def create_orchestrator(
    model: BaseChatModel,
    crm_database_path: Path,
    policy_runner: Callable[[str, str], AssistantAnswer],
    validate_input: Callable | None = None,
    filter_output: Callable | None = None,
):
    """policy_runner(question, session_id) responde con el agente de políticas."""
    # Clasificador con salida validada por Pydantic. Algunos modelos no lo soportan
    try:
        intent_classifier = model.with_structured_output(IntentDecision)
    except NotImplementedError:
        intent_classifier = None

    # Paso 1: control de entrada de P5. Si falla el validador se bloquea (fail-closed)
    def validate(state: OrchestratorState) -> dict:
        if validate_input is None:
            return {}
        try:
            reason = validate_input(state["question"], state["customer_id"])
        except Exception:  # noqa: BLE001
            logger.exception("validate_input falló: revisar el contrato con P5")
            reason = BLOCKED_DEFAULT_MESSAGE
        return {"blocked_reason": reason} if reason else {}

    # Paso 2: detectar la intención, primero con reglas y luego con el modelo
    def classify_intent(state: OrchestratorState) -> dict:
        intent = classify_by_keywords(state["question"])
        if intent is None and intent_classifier is None:
            intent = Intent.POLICY
        if intent is None:
            try:
                decision = intent_classifier.invoke(
                    [
                        SystemMessage(INTENT_CLASSIFIER_SYSTEM_PROMPT),
                        HumanMessage(state["question"]),
                    ]
                )
                intent = decision.intent if decision else Intent.POLICY
            # Si el modelo no devuelve una intención válida, probar con los manuales
            except Exception:  # noqa: BLE001
                intent = Intent.POLICY
        logger.info("session=%s intent=%s", state["session_id"], intent.value)
        return {"intent": intent}

    # Responder con los datos del cliente de la sesión
    def run_support(state: OrchestratorState) -> AssistantAnswer:
        crm_tool = create_crm_tool(crm_database_path, state["customer_id"])
        agent = create_support_agent(model, crm_tool, state["customer_id"])
        return ask_support_agent(
            agent, state["question"], state["session_id"], state.get("history")
        )

    def support_node(state: OrchestratorState) -> dict:
        return {"answer": run_support(state)}

    def policy_node(state: OrchestratorState) -> dict:
        return {"answer": policy_runner(state["question"], state["session_id"])}

    # Combinar la ficha del cliente con el manual
    def both_node(state: OrchestratorState) -> dict:
        support = run_support(state)
        policy = policy_runner(state["question"], state["session_id"])
        return {
            "answer": AssistantAnswer(
                session_id=state["session_id"],
                answer=f"{support.answer}\n\n{policy.answer}",
                search_queries=policy.search_queries,
                sources=support.sources + [s for s in policy.sources if s not in support.sources],
            )
        }

    def out_of_scope_node(state: OrchestratorState) -> dict:
        return {
            "answer": AssistantAnswer(session_id=state["session_id"], answer=OUT_OF_SCOPE_MESSAGE)
        }

    def blocked_node(state: OrchestratorState) -> dict:
        logger.warning("session=%s entrada bloqueada por input_validator", state["session_id"])
        return {
            "answer": AssistantAnswer(
                session_id=state["session_id"], answer=state["blocked_reason"]
            )
        }

    # Último paso: control de salida de P5 para quitar PII
    def filter_answer(state: OrchestratorState) -> dict:
        if filter_output is None:
            return {}
        answer = state["answer"]
        try:
            clean_text = filter_output(answer.answer)
        except Exception:  # noqa: BLE001
            logger.exception("filter_output falló: revisar el contrato con P5")
            clean_text = BLOCKED_DEFAULT_MESSAGE
        return {"answer": answer.model_copy(update={"answer": clean_text})}

    # Armar el grafo
    graph = StateGraph(OrchestratorState)
    graph.add_node("validate_input", validate)
    graph.add_node("classify_intent", classify_intent)
    graph.add_node("support_agent", support_node)
    graph.add_node("policy_agent", policy_node)
    graph.add_node("both_agents", both_node)
    graph.add_node("out_of_scope", out_of_scope_node)
    graph.add_node("blocked", blocked_node)
    graph.add_node("filter_output", filter_answer)

    graph.add_edge(START, "validate_input")
    graph.add_conditional_edges(
        "validate_input",
        lambda state: "blocked" if state.get("blocked_reason") else "classify_intent",
        ["blocked", "classify_intent"],
    )
    graph.add_conditional_edges(
        "classify_intent",
        lambda state: {
            Intent.SUPPORT: "support_agent",
            Intent.POLICY: "policy_agent",
            Intent.BOTH: "both_agents",
            Intent.OUT_OF_SCOPE: "out_of_scope",
        }[state["intent"]],
        ["support_agent", "policy_agent", "both_agents", "out_of_scope"],
    )
    for node in ("support_agent", "policy_agent", "both_agents", "out_of_scope"):
        graph.add_edge(node, "filter_output")
    graph.add_edge("blocked", END)
    graph.add_edge("filter_output", END)

    return graph.compile()


# Fachada para la CLI, la API y el notebook de evaluación
class InsuranceAssistant:
    """Valida la consulta, maneja la sesión y ejecuta el orquestador."""

    def __init__(self, orchestrator, session_store: SessionStore | None = None) -> None:
        self._orchestrator = orchestrator
        self._sessions = session_store or SessionStore()

    def ask(self, customer_id: str, session_id: str, question: str) -> AssistantAnswer:
        """Punto único de entrada. Nunca lanza errores al usuario."""
        # Validar formato y largo con el esquema de P1
        try:
            query = UserQuery(session_id=session_id, customer_id=customer_id, question=question)
        except ValidationError:
            return AssistantAnswer(session_id=session_id[:64] or "-", answer=INVALID_QUERY_MESSAGE)
        # La sesión pertenece a un solo cliente
        try:
            self._sessions.get_or_create(query.session_id, query.customer_id)
        except PermissionError:
            return AssistantAnswer(session_id=query.session_id, answer=SESSION_DENIED_MESSAGE)

        # Ejecutar el grafo con el historial reciente
        state = self._orchestrator.invoke(
            {
                "question": query.question,
                "customer_id": query.customer_id,
                "session_id": query.session_id,
                "history": self._sessions.get_history(query.session_id),
            }
        )
        answer: AssistantAnswer = state["answer"]
        # Guardar el turno ya filtrado
        self._sessions.add_turn(query.session_id, query.question, answer.answer)
        return answer


# Atajo que arma todo con la configuración del .env
def build_assistant(settings: Settings) -> InsuranceAssistant:
    """Construye modelo, RAG, agente de políticas y orquestador. Agnóstico al proveedor."""
    # Imports locales: el RAG carga embeddings y reranker, que solo se necesitan aquí
    from src.agents.policy_agent import ask_policy_agent, create_policy_agent
    from src.config.model_factory import create_default_embeddings
    from src.tools.rag_tool import build_rag_tool

    model = create_default_llm(settings)
    rag_tool = build_rag_tool(create_default_embeddings(settings), settings)
    policy_agent = create_policy_agent(settings, rag_tool)
    validate_input, filter_output = load_security_hooks()

    orchestrator = create_orchestrator(
        model=model,
        crm_database_path=settings.sqlite_database_path,
        policy_runner=lambda question, session_id: ask_policy_agent(
            policy_agent, question, session_id
        ),
        validate_input=validate_input,
        filter_output=filter_output,
    )
    return InsuranceAssistant(orchestrator)
