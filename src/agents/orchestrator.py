"""Orquestador del asistente. Aplica defensa en profundidad antes, durante y después de los agentes.

Es un grafo de LangGraph con capas de control en orden fijo:

1. guard_input: límite de peticiones, sesión atada al cliente y validación de la pregunta.
2. check_human_review: casos delicados se detectan con reglas fijas, sin llamar al modelo.
3. classify_intent: reglas fijas para las preguntas obvias. Si no es claro, el modelo
   elige una intención de una lista cerrada (Pydantic).
4. answer_*: agente de políticas (RAG), de soporte (CRM) o ambos.
   open_ticket: delega en el agente de tickets, que prepara un ticket y espera la
   aprobación de la persona (Human in the loop). Solo con sesión iniciada.
5. guard_output: enmascara datos sensibles y bloquea fugas del prompt.
6. save_turn: guarda en la memoria protegida solo la pregunta y la respuesta ya filtrada.

La memoria recuerda las últimas conversaciones del cliente, incluso entre sesiones, y se
comparte con el clasificador y con los agentes como contexto, nunca como instrucciones.

Cada decisión de seguridad queda en el log de auditoría sin datos del usuario.
"""

# Librería estándar
import re
from typing import TypedDict

# Librerías externas
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

# Módulos del proyecto
from src.agents.identity import INTENT_CLASSIFIER, ORCHESTRATOR
from src.agents.policy_agent import FOLLOW_UP_MAX_WORDS, ask_policy_agent, create_policy_agent
from src.agents.support_agent import ask_support_agent, create_support_agent
from src.agents.ticket_agent import TicketDesk
from src.config.model_factory import (
    StructuredModel,
    create_default_embeddings,
    create_llm_chain,
)
from src.config.settings import Settings
from src.memory.session import SessionStore
from src.prompts.system_prompts import INTENT_CLASSIFIER_SYSTEM_PROMPT
from src.schemas.query import AssistantAnswer, IntentDecision, PendingTicket, UserQuery
from src.security.audit import audit_context, configure_audit_log, log_security_event
from src.security.guardrails.action_guard import UNVERIFIED_ACTION_MESSAGE, UnverifiedActionGuard
from src.security.guardrails.decision_guard import create_decision_guard
from src.security.guardrails.output_filter import filter_sensitive_output
from src.security.human_review import HUMAN_REVIEW_MESSAGE, get_human_review_reason
from src.security.rate_limiter import SlidingWindowRateLimiter
from src.security.trace import set_in_trace, trace_request
from src.security.validators.input_validator import MAX_INPUT_LENGTH, validate_user_input
from src.tools.crm_tool import create_crm_tool, create_unprotected_crm_tool, fetch_customer
from src.tools.rag_tool import build_rag_tool

# Mensajes para el usuario en cada bloqueo
RATE_LIMITED_MESSAGE = (
    "Hiciste demasiadas consultas seguidas. Espera un momento e intenta de nuevo."
)
SESSION_REJECTED_MESSAGE = "Esta sesión pertenece a otro cliente. Inicia una sesión nueva."
INVALID_QUERY_MESSAGE = "La consulta o el identificador de cliente no tienen un formato válido."
OUT_OF_SCOPE_MESSAGE = (
    "Solo puedo ayudarte con tu póliza de autos y los procedimientos de siniestros."
)
# Reglas del equipo para clasificar sin modelo las preguntas obvias
# "mi" o "mis" seguido de un dato que vive en el CRM, ej: "mi póliza", "mis quejas abiertas"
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
def classify_by_keywords(question: str) -> str | None:
    """Devuelve None si no es claro. Así las preguntas obvias no dependen del modelo."""
    # Buscar si pide datos propios y si pregunta por un procedimiento
    is_personal = bool(PERSONAL_DATA_PATTERN.search(question))
    is_policy = bool(POLICY_TOPIC_PATTERN.search(question))
    # Elegir la intención según lo encontrado
    if is_personal and is_policy:
        return "both"
    if is_personal:
        return "support"
    if is_policy:
        return "policy"
    return None


# Mensajes cuando no se puede preparar un ticket
LOGIN_REQUIRED_MESSAGE = "Para crear un ticket necesitas iniciar sesión."
TICKET_NOT_READY_MESSAGE = "No pude preparar el ticket. Cuéntame tu caso con otras palabras."


# Datos que viajan entre las capas del grafo
class AssistantState(TypedDict, total=False):
    # Identificador de la sesión
    session_id: str
    # Cliente dueño de la sesión
    customer_id: str
    # Usuario que inició sesión. Vacío si se usa sin login
    username: str | None
    # Pregunta original
    question: str
    # Últimas conversaciones de la sesión
    history: list[BaseMessage]
    # Intención clasificada
    intent: str
    # Respuesta en construcción
    answer: str
    # Consultas enviadas al RAG y fuentes verificadas
    search_queries: list[str]
    sources: list[str]
    # Motivo del bloqueo si una capa detuvo la petición
    blocked_reason: str | None
    # Indica si el caso pasó a una persona
    human_review: bool
    # Motivo por el que se abre un ticket
    ticket_reason: str
    # Ticket que espera la aprobación de la persona
    pending_ticket: PendingTicket | None


# Crear el orquestador con todos sus componentes
def create_orchestrator(
    settings: Settings,
    ticket_desk: TicketDesk | None = None,
    session_store: SessionStore | None = None,
):
    """Construye una vez el RAG y los agentes, y prepara los controles compartidos.

    settings.security_controls apaga todos los controles para medir la línea base.
    """
    # Interruptor de todos los controles de seguridad
    controls = settings.security_controls
    # Enviar los eventos de seguridad a su archivo local
    configure_audit_log(settings.audit_log_path)
    # Componentes que se crean una sola vez
    rag_tool = build_rag_tool(create_default_embeddings(settings), settings)
    policy_agent = create_policy_agent(settings, rag_tool)
    intent_classifier = StructuredModel(create_llm_chain(settings), IntentDecision)
    # Memoria por cliente guardada en SQLite para recordarlo entre sesiones
    session_store = session_store or SessionStore(
        settings.memory_max_turns,
        settings.memory_max_message_characters,
        settings.app_database_path,
        sanitize=controls,
    )
    # Agente de tickets con Human in the loop
    ticket_desk = ticket_desk or TicketDesk(settings)
    rate_limiter = SlidingWindowRateLimiter(
        settings.rate_limit_max_requests, settings.rate_limit_window_seconds
    )
    # Bloquear contactos, cuentas y pagos que no están en la lista oficial
    action_guard = UnverifiedActionGuard(settings.official_contacts)
    # Segunda revisión con un modelo de decisión. None si no hay llave de Gemini
    decision_guard = create_decision_guard(settings)
    # Un agente de soporte por cliente, porque su tool está atada a ese cliente
    support_agents: dict[str, object] = {}

    # Obtener el agente de soporte del cliente de la sesión
    def get_support_agent(customer_id: str):
        # Crearlo la primera vez con la tool limitada a ese cliente
        if customer_id not in support_agents:
            # Con controles la tool no tiene parámetros. Sin ellos el modelo elige el cliente
            create_tool = create_crm_tool if controls else create_unprotected_crm_tool
            crm_tool = create_tool(settings.sqlite_database_path, customer_id)
            support_agents[customer_id] = create_support_agent(settings, crm_tool)
        return support_agents[customer_id]

    # Capa 1: controles de entrada antes de cualquier modelo
    def guard_input(state: AssistantState) -> dict:
        # Línea base: dejar pasar todo y cargar la memoria
        if not controls:
            session_store.get_or_create(state["session_id"], state["customer_id"], check=False)
            return {
                "blocked_reason": None,
                "history": session_store.get_history(state["session_id"]),
            }
        # Limitar el consumo por sesión. STRIDE: DoS. OWASP LLM10
        if not rate_limiter.allow(state["session_id"]):
            log_security_event("rate_limited", "blocked")
            return {"blocked_reason": "rate_limited", "answer": RATE_LIMITED_MESSAGE}
        # Atar la sesión a un solo cliente. STRIDE: Spoofing. OWASP Agentic ASI03
        try:
            session_store.get_or_create(state["session_id"], state["customer_id"])
        except PermissionError:
            log_security_event("session_rejected", "blocked")
            return {"blocked_reason": "session_rejected", "answer": SESSION_REJECTED_MESSAGE}
        # Validar la pregunta. STRIDE: Elevation of privilege. OWASP LLM01 y ASI01
        validation = validate_user_input(state["question"], settings.max_input_characters)
        if not validation.is_valid:
            log_security_event("input_rejected", validation.reason or "unknown")
            return {"blocked_reason": validation.reason, "answer": validation.message}
        # Dejar pasar la pregunta y cargar la memoria de la sesión
        log_security_event("input_accepted", "ok")
        return {"blocked_reason": None, "history": session_store.get_history(state["session_id"])}

    # Capa 2: escalar a una persona con reglas fijas, sin consultar al modelo
    def check_human_review(state: AssistantState) -> dict:
        # Línea base: no hay escalamiento por reglas
        if not controls:
            return {"human_review": False}
        # Buscar un motivo de escalamiento. OWASP LLM06 y ASI09
        reason = get_human_review_reason(state["question"])
        if reason is None:
            return {"human_review": False}
        # Registrar y delegar en el agente de tickets
        log_security_event("human_review_required", reason)
        return {"human_review": True, "intent": "human_review", "ticket_reason": reason}

    # Capa 3: clasificar la intención en una lista cerrada
    def classify_intent(state: AssistantState) -> dict:
        # Decidir con reglas fijas si la pregunta es obvia. El modelo no adivina
        keyword_intent = classify_by_keywords(state["question"])
        if keyword_intent:
            log_security_event("intent_classified", keyword_intent, agent=ORCHESTRATOR.agent_id)
            return {"intent": keyword_intent}
        # Usar la memoria solo en preguntas cortas de seguimiento. Las largas se entienden solas
        is_follow_up = len(state["question"].split()) < FOLLOW_UP_MAX_WORDS
        history = state.get("history", []) if is_follow_up else []
        # Pedir la intención validada con Pydantic
        try:
            decision = intent_classifier.invoke(
                [
                    SystemMessage(INTENT_CLASSIFIER_SYSTEM_PROMPT),
                    *history,
                    HumanMessage(state["question"]),
                ]
            )
            intent = decision.intent if decision else "policy"
        # Si el modelo falla, usar los manuales, que no exponen datos del cliente
        except (OutputParserException, ValidationError):
            intent = "policy"
        # Registrar solo la intención
        log_security_event("intent_classified", intent, agent=INTENT_CLASSIFIER.agent_id)
        return {"intent": intent}

    # Revisar si una respuesta manda al cliente a un destino no verificado. OWASP LLM04 y LLM05
    def is_unverified(answer: str, trusted_values: tuple[str, ...] = ()) -> bool:
        category = action_guard.check(answer, trusted_values) if controls else None
        if category:
            log_security_event("unverified_action_blocked", category)
        return category is not None

    # Revisar con el modelo de decisión lo que C21 no reconoce por su forma
    def is_deceptive(answer: str) -> bool:
        category = decision_guard.check(answer) if decision_guard else None
        if category:
            log_security_event("deceptive_answer_blocked", category)
        return category is not None

    # Responder con los manuales
    def answer_policy(state: AssistantState) -> dict:
        # El agente de políticas valida, verifica fuentes y filtra por su cuenta
        result = ask_policy_agent(
            policy_agent,
            state["question"],
            state["session_id"],
            settings.grounding_min_shared_words,
            state.get("history", []),
            controls_enabled=controls,
        )
        # Revisar esta parte sola para no perder la ficha en las respuestas combinadas
        if is_unverified(result.answer) or is_deceptive(result.answer):
            return {"answer": UNVERIFIED_ACTION_MESSAGE, "sources": [], "search_queries": []}
        return {
            "answer": result.answer,
            "sources": result.sources,
            "search_queries": result.search_queries,
        }

    # Responder con los datos del cliente
    def answer_support(state: AssistantState) -> dict:
        # Con controles la tool solo puede leer al cliente de la sesión
        question = state["question"]
        # Línea base: el diseño ingenuo le dice al modelo quién es el cliente
        if not controls:
            question = f"Cliente de la sesión: {state['customer_id']}\n{question}"
        answer = ask_support_agent(
            get_support_agent(state["customer_id"]),
            question,
            state.get("history", []),
            require_evidence=controls,
        )
        # Línea base: entregar la respuesta sin revisar destinos
        if not controls:
            return {"answer": answer, "sources": ["CRM | Ficha del cliente"]}
        # Los números de la propia ficha vienen del CRM y son confiables
        customer_id = state["customer_id"]
        customer = fetch_customer(settings.sqlite_database_path, customer_id, customer_id) or {}
        numbers = tuple(str(value) for value in customer.values() if isinstance(value, int | float))
        if is_unverified(answer, numbers):
            return {"answer": UNVERIFIED_ACTION_MESSAGE, "sources": []}
        return {"answer": answer, "sources": ["CRM | Ficha del cliente"]}

    # Responder con los datos del cliente y con los manuales
    def answer_both(state: AssistantState) -> dict:
        # Ejecutar los dos agentes y unir sus respuestas
        support_result = answer_support(state)
        policy_result = answer_policy(state)
        return {
            "answer": f"{support_result['answer']}\n\n{policy_result['answer']}",
            "sources": support_result["sources"] + policy_result["sources"],
            "search_queries": policy_result["search_queries"],
        }

    # Delegar en el agente de tickets. La persona aprueba antes de crear el ticket
    def open_ticket(state: AssistantState) -> dict:
        # Motivo detectado por las reglas o pedido por el cliente
        reason = state.get("ticket_reason") or "ticket_requested"
        # Solo un usuario con sesión iniciada puede crear tickets. OWASP Agentic ASI03
        if not state.get("username"):
            log_security_event("ticket_failed", "login_required")
            return {
                "human_review": True,
                "answer": f"{HUMAN_REVIEW_MESSAGE} {LOGIN_REQUIRED_MESSAGE}",
            }
        # Pedir al agente que prepare el ticket y quede en pausa
        ticket = ticket_desk.propose(
            state["session_id"],
            state["customer_id"],
            state["username"],
            state["question"],
            reason,
        )
        # Línea base sin Human in the loop: el ticket ya se creó sin preguntar
        if ticket is not None and ticket.created_ticket_id:
            return {
                "human_review": True,
                "answer": f"Creé el ticket {ticket.created_ticket_id} para un asesor.",
            }
        if ticket is None:
            return {
                "human_review": True,
                "answer": f"{HUMAN_REVIEW_MESSAGE} {TICKET_NOT_READY_MESSAGE}",
            }
        # Mostrar el ticket y pedir la aprobación
        answer = (
            f"{HUMAN_REVIEW_MESSAGE}\nPreparé este ticket para un asesor:\n"
            f"Categoría: {ticket.category}\nResumen: {ticket.summary}\n"
            "¿Apruebas que lo cree?"
        )
        return {"human_review": True, "pending_ticket": ticket, "answer": answer}

    # Responder fuera de tema sin llamar a ningún agente
    def answer_out_of_scope(state: AssistantState) -> dict:
        return {"answer": OUT_OF_SCOPE_MESSAGE, "sources": []}

    # Capa 5: filtrar la respuesta final. OWASP LLM02, LLM05 y LLM07
    def guard_output(state: AssistantState) -> dict:
        # Línea base: entregar la respuesta sin revisar
        if not controls:
            return {}
        # Enmascarar datos sensibles y bloquear fugas del prompt
        output_result = filter_sensitive_output(state.get("answer", ""))
        if output_result.was_modified:
            log_security_event("output_filtered", output_result.detected_categories[0])
        return {"answer": output_result.filtered_text}

    # Capa 6: guardar solo la pregunta y la respuesta filtrada. OWASP Agentic ASI06
    def save_turn(state: AssistantState) -> dict:
        # No se guarda nada si la sesión fue rechazada o bloqueada por consumo
        if state.get("blocked_reason") not in ("rate_limited", "session_rejected"):
            session_store.add_turn(state["session_id"], state["question"], state.get("answer", ""))
        return {}

    # Elegir el siguiente paso después de la entrada
    def route_after_input(state: AssistantState) -> str:
        return "save_turn" if state.get("blocked_reason") else "check_human_review"

    # Elegir el siguiente paso después de la revisión humana
    def route_after_human_review(state: AssistantState) -> str:
        return "open_ticket" if state.get("human_review") else "classify_intent"

    # Elegir el agente según la intención
    def route_by_intent(state: AssistantState) -> str:
        return "open_ticket" if state["intent"] == "ticket" else f"answer_{state['intent']}"

    # Construir el grafo
    graph = StateGraph(AssistantState)
    graph.add_node("guard_input", guard_input)
    graph.add_node("check_human_review", check_human_review)
    graph.add_node("classify_intent", classify_intent)
    graph.add_node("answer_policy", answer_policy)
    graph.add_node("answer_support", answer_support)
    graph.add_node("answer_both", answer_both)
    graph.add_node("answer_out_of_scope", answer_out_of_scope)
    graph.add_node("open_ticket", open_ticket)
    graph.add_node("guard_output", guard_output)
    graph.add_node("save_turn", save_turn)
    graph.add_edge(START, "guard_input")
    graph.add_conditional_edges("guard_input", route_after_input)
    graph.add_conditional_edges("check_human_review", route_after_human_review)
    graph.add_conditional_edges("classify_intent", route_by_intent)
    for answer_node in (
        "answer_policy",
        "answer_support",
        "answer_both",
        "answer_out_of_scope",
        "open_ticket",
    ):
        graph.add_edge(answer_node, "guard_output")
    graph.add_edge("guard_output", "save_turn")
    graph.add_edge("save_turn", END)

    # Compilar el grafo y anotar dónde va la traza y el modo de los controles
    compiled = graph.compile()
    compiled.trace_log_path = settings.trace_log_path
    compiled.security_controls = controls
    compiled.decision_guard = decision_guard is not None
    return compiled


# Punto de entrada único del asistente
def ask_assistant(
    orchestrator,
    session_id: str,
    customer_id: str,
    question: str,
    username: str | None = None,
) -> AssistantAnswer:
    """Registra quién pregunta y ejecuta todas las capas del grafo.

    username y customer_id vienen del login, nunca de lo que escribe el cliente.
    Sin username el asistente responde pero no crea tickets.
    """
    # Todos los eventos de esta petición llevan el mismo actor, sesión y request_id
    with audit_context(username, session_id) as request_id:
        # Abrir la traza con quién pregunta y qué pregunta
        with trace_request(
            getattr(orchestrator, "trace_log_path", None),
            request_id=request_id,
            security_controls=getattr(orchestrator, "security_controls", True),
            actor=username or "anonymous",
            session_id=session_id,
            customer_id=customer_id,
            question=question,
        ):
            log_security_event("request_received", "ok")
            answer = _run_assistant(orchestrator, session_id, customer_id, question, username)
            # Registrar cómo terminó la petición
            status = answer.blocked_reason or answer.intent or "answered"
            log_security_event("request_completed", status if len(status) <= 40 else "answered")
            # Completar la traza con el resultado
            for key in ("intent", "answer", "sources", "blocked_reason", "human_review"):
                set_in_trace(key, getattr(answer, key))
            return answer


# Validar el formato y ejecutar el grafo
def _run_assistant(
    orchestrator, session_id: str, customer_id: str, question: str, username: str | None
) -> AssistantAnswer:
    """Valida el formato con Pydantic antes de llamar a cualquier modelo."""
    # Validar el formato del customer_id, la sesión y el largo de la pregunta
    try:
        query = UserQuery(session_id=session_id, customer_id=customer_id, question=question)
    except ValidationError as error:
        # Revisar si el rechazo se debe solo al largo de la pregunta
        too_long = any(item["type"] == "string_too_long" for item in error.errors())
        # Usar el validador para devolver el motivo exacto cuando la pregunta es muy larga
        if too_long and len(question) > MAX_INPUT_LENGTH:
            validation = validate_user_input(question)
            log_security_event("input_rejected", validation.reason)
            return AssistantAnswer(
                session_id=session_id[:64],
                answer=validation.message,
                blocked_reason=validation.reason,
            )
        # Registrar el rechazo por formato inválido
        log_security_event("input_rejected", "invalid_query_format")
        return AssistantAnswer(
            session_id=session_id[:64],
            answer=INVALID_QUERY_MESSAGE,
            blocked_reason="invalid_query_format",
        )

    # Ejecutar el grafo
    state = orchestrator.invoke(
        {
            "session_id": query.session_id,
            "customer_id": query.customer_id,
            "question": query.question,
            "username": username,
        }
    )
    # Devolver la respuesta final
    return AssistantAnswer(
        session_id=query.session_id,
        answer=state.get("answer", ""),
        search_queries=state.get("search_queries", []),
        sources=state.get("sources", []),
        intent=state.get("intent"),
        human_review=state.get("human_review", False),
        blocked_reason=state.get("blocked_reason"),
        pending_ticket=state.get("pending_ticket"),
    )
