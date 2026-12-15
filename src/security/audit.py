"""Registro de auditoría. Una línea JSON por evento para analizarlo rápido.

Cada línea dice quién hizo la petición, en qué sesión, qué agente actuó y qué pasó:

{"time": "...", "request_id": "...", "actor": "cliente.demo", "session": "3f2a9c1b",
 "agent": "support_agent", "event": "intent_classified", "status": "support"}

Nunca guarda preguntas, respuestas, customer_id, correos, claves ni tokens.
El actor es el nombre de usuario del login, nunca un dato que escriba el cliente.
La sesión se guarda recortada para poder agrupar sin exponer el identificador completo.

STRIDE: Repudiation.
OWASP LLM: LLM02 Sensitive Information Disclosure, aplicado a los logs.
OWASP Agentic: ASI10 Rogue Agents, porque deja rastro de cada decisión de cada agente.
MAESTRO: capa 5 Evaluation and Observability.
"""

# Librería estándar
import json
import logging
import re
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path

# Módulos del proyecto
from src.security.trace import add_to_trace

# Logger dedicado a seguridad
logger = logging.getLogger("security.audit")

# Eventos permitidos. Cualquier otro se rechaza para no registrar texto libre
ALLOWED_EVENTS = {
    "request_received",
    "request_completed",
    "input_rejected",
    "input_accepted",
    "rate_limited",
    "session_rejected",
    "intent_classified",
    "access_denied",
    "suspicious_chunk_skipped",
    "output_filtered",
    "unverified_action_blocked",
    "deceptive_answer_blocked",
    "decision_guard_skipped",
    "ungrounded_answer",
    "human_review_required",
    "login_succeeded",
    "login_failed",
    "logout",
    "ticket_proposed",
    "ticket_approved",
    "ticket_rejected",
    "ticket_failed",
    "memory_cleared",
}

# Estado en minúsculas y guiones bajos, sin datos del usuario
STATUS_PATTERN = re.compile(r"[a-z_]{2,40}")

# Usuario, agente y sesión con formato controlado
NAME_PATTERN = re.compile(r"[a-z0-9._-]{2,40}")

# Quién hace la petición en curso. Se completa en el login o en el punto de entrada
current_actor: ContextVar[str] = ContextVar("current_actor", default="system")
current_session: ContextVar[str] = ContextVar("current_session", default="none")
current_request: ContextVar[str] = ContextVar("current_request", default="none")


# Marcar quién hace la petición mientras dura un bloque de código
@contextmanager
def audit_context(actor: str | None, session_id: str | None) -> Iterator[str]:
    """Todos los eventos dentro del bloque llevan el mismo actor, sesión y request_id."""
    # Usar valores seguros si faltan o no tienen el formato esperado
    safe_actor = actor if actor and NAME_PATTERN.fullmatch(actor) else "anonymous"
    safe_session = re.sub(r"[^a-z0-9]", "", (session_id or "none").lower())[:8] or "none"
    request_id = uuid.uuid4().hex[:12]
    # Guardar los valores y recordar los anteriores
    tokens = (
        current_actor.set(safe_actor),
        current_session.set(safe_session),
        current_request.set(request_id),
    )
    try:
        yield request_id
    finally:
        # Volver a los valores anteriores al salir del bloque
        current_actor.reset(tokens[0])
        current_session.reset(tokens[1])
        current_request.reset(tokens[2])


# Enviar los eventos de seguridad a un archivo local
def configure_audit_log(log_path: Path) -> None:
    """Agrega un archivo de log solo para eventos de seguridad. Es seguro repetirlo."""
    # Crear la carpeta de logs si no existe
    log_path.parent.mkdir(parents=True, exist_ok=True)
    # Evitar agregar el mismo archivo dos veces
    if any(
        getattr(handler, "baseFilename", None) == str(log_path.resolve())
        for handler in logger.handlers
    ):
        return
    # Escribir solo la línea JSON, la fecha va dentro
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(file_handler)
    logger.setLevel(logging.INFO)
    # No repetir los eventos en la consola
    logger.propagate = False


# Registrar un evento de seguridad
def log_security_event(event: str, status: str, agent: str = "orchestrator") -> dict:
    """Rechaza eventos desconocidos y estados que puedan contener datos."""
    # Aceptar solo eventos conocidos
    if event not in ALLOWED_EVENTS:
        raise ValueError("Evento de auditoría no permitido")
    # Aceptar solo estados y agentes con formato controlado
    if not STATUS_PATTERN.fullmatch(status):
        raise ValueError("Estado de auditoría inválido")
    if not NAME_PATTERN.fullmatch(agent):
        raise ValueError("Agente de auditoría inválido")
    # Armar la línea con quién, dónde, qué agente y qué pasó
    record = {
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "request_id": current_request.get(),
        "actor": current_actor.get(),
        "session": current_session.get(),
        "agent": agent,
        "event": event,
        "status": status,
    }
    # Escribir el evento como JSON en una sola línea
    logger.info(json.dumps(record, ensure_ascii=False))
    # Copiar el evento a la traza de la consulta en curso
    add_to_trace("security_events", {"agent": agent, "event": event, "status": status})
    return record
