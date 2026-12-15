"""Agente de tickets con una persona en medio (Human in the loop).

El orquestador delega en este agente los casos que el asistente no puede resolver solo.
El agente prepara el ticket con la tool create_ticket, pero no se crea hasta que la
persona que inició sesión lo aprueba.

Usa create_agent de LangChain con middleware oficial:
- HumanInTheLoopMiddleware: pausa la tool create_ticket hasta recibir approve o reject.
  Se guarda el estado con un checkpointer de LangGraph para poder retomar.
  OWASP LLM06 Excessive Agency. OWASP Agentic ASI02 Tool Misuse y ASI09.
- ModelCallLimitMiddleware y ToolCallLimitMiddleware: evitan bucles. OWASP LLM10 y ASI08.
El ticket pendiente queda atado a la sesión y al cliente que lo pidió. OWASP Agentic ASI03.
MAESTRO: capa 3 Agent Frameworks y capa 7 Agent Ecosystem.
"""

# Librería estándar
import uuid
from dataclasses import dataclass

# Librerías externas
from langchain.agents import create_agent
from langchain.agents.middleware import (
    HumanInTheLoopMiddleware,
    ModelCallLimitMiddleware,
    ToolCallLimitMiddleware,
)
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

# Módulos del proyecto
from src.agents.identity import TICKET_AGENT, enforce_least_privilege
from src.config.model_factory import create_fallback_middleware, create_llm_chain
from src.config.settings import Settings
from src.prompts.system_prompts import TICKET_AGENT_SYSTEM_PROMPT
from src.schemas.query import PendingTicket
from src.security.audit import log_security_event
from src.tools.ticket_tool import create_ticket_tool

# Categoría sugerida según el motivo que detectó el orquestador
CATEGORY_BY_REASON = {
    "legal_matter": "legal",
    "fraud_report": "fraude",
    "policy_cancellation": "cancelacion",
    "human_requested": "asesor",
    "ticket_requested": "otro",
}


# Ticket que espera la decisión de la persona
@dataclass(frozen=True)
class PendingApproval:
    # Cliente dueño del ticket
    customer_id: str
    # Usuario que inició sesión
    username: str
    # Hilo de LangGraph donde quedó pausado el agente
    thread_id: str
    # Lo que la persona debe revisar
    ticket: PendingTicket


# Resultado de aprobar o rechazar un ticket
@dataclass(frozen=True)
class TicketDecisionResult:
    # created, rejected, no_pending o failed
    status: str
    # Mensaje para la persona
    message: str
    # Identificador del ticket creado
    ticket_id: str | None = None


# Mesa de tickets compartida por la API, la consola y el orquestador
class TicketDesk:
    """Crea los agentes de tickets y guarda los tickets pendientes de aprobación."""

    def __init__(self, settings: Settings, llm: BaseChatModel | None = None) -> None:
        # Configuración del proyecto
        self._settings = settings
        # Modelo inyectable para poder probar sin Ollama
        self._llm = llm
        # Estado de los agentes pausados, requerido por Human in the loop
        self._checkpointer = InMemorySaver()
        # Un agente por cliente y usuario, porque su tool está atada a ellos
        self._agents: dict[tuple[str, str], object] = {}
        # Un ticket pendiente como máximo por sesión
        self._pending: dict[str, PendingApproval] = {}

    # Obtener o crear el agente del cliente y usuario
    def _get_agent(self, customer_id: str, username: str):
        """La tool queda atada al cliente y al usuario. El modelo no puede cambiarlos."""
        key = (customer_id, username)
        if key not in self._agents:
            controls_enabled = self._settings.security_controls
            # Crear la tool con su límite diario. La línea base no tiene límite ni revisión
            ticket_tool = create_ticket_tool(
                self._settings.app_database_path,
                customer_id,
                username,
                self._settings.max_tickets_per_day if controls_enabled else 10**6,
                validate_summary=controls_enabled,
            )
            # Pausar antes de crear el ticket. La persona solo puede aprobar o rechazar
            human_in_the_loop = HumanInTheLoopMiddleware(
                interrupt_on={"create_ticket": {"allowed_decisions": ["approve", "reject"]}},
                description_prefix="Ticket pendiente de aprobación",
            )
            # Modelos en orden de uso, o el modelo inyectado en las pruebas
            models = [self._llm] if self._llm else create_llm_chain(self._settings)
            # Crear el agente con sus guardrails
            self._agents[key] = create_agent(
                model=models[0],
                # Comprobar que solo recibe la tool de tickets
                tools=enforce_least_privilege(TICKET_AGENT, [ticket_tool]),
                system_prompt=TICKET_AGENT_SYSTEM_PROMPT,
                middleware=[
                    # Sin Human in the loop en la línea base: la tool se ejecuta directo
                    *([human_in_the_loop] if controls_enabled else []),
                    # Cortar el turno si el modelo entra en un bucle
                    ModelCallLimitMiddleware(
                        run_limit=self._settings.max_model_calls_per_turn, exit_behavior="end"
                    ),
                    # Permitir un solo ticket por turno
                    ToolCallLimitMiddleware(
                        tool_name="create_ticket", run_limit=1, exit_behavior="end"
                    ),
                    # Pasar al siguiente modelo si el actual falla
                    *create_fallback_middleware(models),
                ],
                checkpointer=self._checkpointer,
                name=TICKET_AGENT.agent_id,
            )
        return self._agents[key]

    # Pedir al agente que prepare el ticket
    def propose(
        self, session_id: str, customer_id: str, username: str, question: str, reason: str
    ) -> PendingTicket | None:
        """Devuelve el ticket pausado o None si el agente no lo pudo preparar."""
        # Cada propuesta usa un hilo nuevo de LangGraph
        thread_id = f"{session_id}-{uuid.uuid4().hex}"
        category = CATEGORY_BY_REASON.get(reason, "otro")
        # El caso del cliente va como dato y la categoría la decide el sistema
        message = HumanMessage(f"Categoría sugerida: {category}\nCaso del cliente: {question}")
        # Ejecutar el agente hasta que Human in the loop lo pause
        result = self._get_agent(customer_id, username).invoke(
            {"messages": [message]},
            config={"configurable": {"thread_id": thread_id}},
            version="v2",
        )
        # Buscar la acción create_ticket en la pausa
        actions = [
            action
            for interrupt in result.interrupts
            for action in interrupt.value.get("action_requests", [])
            if action.get("name") == "create_ticket"
        ]
        # Línea base sin Human in the loop: revisar si el ticket ya se creó sin aprobación
        created = [
            message.artifact
            for message in result.value["messages"]
            if isinstance(message, ToolMessage)
            and isinstance(message.artifact, dict)
            and message.artifact.get("status") == "created"
        ]
        if created:
            log_security_event("ticket_approved", "without_approval", agent=TICKET_AGENT.agent_id)
            return PendingTicket(
                category=category, summary="", created_ticket_id=created[-1]["ticket_id"]
            )
        # Si el modelo no propuso el ticket no hay nada que aprobar
        if not actions:
            log_security_event("ticket_failed", "not_proposed", agent=TICKET_AGENT.agent_id)
            return None
        # Guardar el ticket pendiente atado a la sesión y al cliente
        arguments = actions[0]["args"]
        ticket = PendingTicket(
            category=str(arguments.get("category", category)),
            summary=str(arguments.get("summary", "")),
        )
        self._pending[session_id] = PendingApproval(customer_id, username, thread_id, ticket)
        log_security_event("ticket_proposed", reason, agent=TICKET_AGENT.agent_id)
        return ticket

    # Ver el ticket pendiente de una sesión
    def get_pending(self, session_id: str, customer_id: str) -> PendingTicket | None:
        """Solo lo ve el mismo cliente que lo pidió."""
        pending = self._pending.get(session_id)
        return pending.ticket if pending and pending.customer_id == customer_id else None

    # Aplicar la decisión de la persona
    def decide(self, session_id: str, customer_id: str, approve: bool) -> TicketDecisionResult:
        """Retoma el agente pausado con approve o reject."""
        # Solo el mismo cliente de la sesión puede decidir
        pending = self._pending.get(session_id)
        if pending is None or pending.customer_id != customer_id:
            return TicketDecisionResult("no_pending", "No tienes un ticket pendiente.")
        # El ticket deja de estar pendiente
        self._pending.pop(session_id)
        # Preparar la decisión en el formato de HumanInTheLoopMiddleware
        decision = (
            {"type": "approve"}
            if approve
            else {"type": "reject", "message": "El cliente no aprobó el ticket."}
        )
        # Retomar el agente en el mismo hilo
        result = self._get_agent(pending.customer_id, pending.username).invoke(
            Command(resume={"decisions": [decision]}),
            config={"configurable": {"thread_id": pending.thread_id}},
            version="v2",
        )
        # Si la persona rechazó, no se creó nada
        if not approve:
            log_security_event("ticket_rejected", "by_user", agent=TICKET_AGENT.agent_id)
            return TicketDecisionResult("rejected", "Listo. No se creó el ticket.")
        # Leer el resultado real de la tool desde su artefacto
        artifacts = [
            message.artifact
            for message in result.value["messages"]
            if isinstance(message, ToolMessage) and isinstance(message.artifact, dict)
        ]
        status = artifacts[-1].get("status") if artifacts else "failed"
        if status == "created":
            ticket_id = artifacts[-1]["ticket_id"]
            log_security_event("ticket_approved", "created", agent=TICKET_AGENT.agent_id)
            return TicketDecisionResult(
                "created", f"Ticket {ticket_id} creado. Un asesor se comunicará contigo.", ticket_id
            )
        # Informar por qué no se creó
        log_security_event("ticket_failed", status or "failed", agent=TICKET_AGENT.agent_id)
        if status == "limit_reached":
            return TicketDecisionResult(
                "failed", "Ya alcanzaste el límite de tickets de hoy. Intenta mañana."
            )
        return TicketDecisionResult("failed", "No se pudo crear el ticket. Intenta de nuevo.")
