"""Registro de eventos de seguridad. Solo guarda el tipo de evento y su estado.

Nunca guarda preguntas, respuestas, customer_id, correos ni claves.
STRIDE: Repudiation.
OWASP LLM: LLM02 Sensitive Information Disclosure, aplicado a los logs.
OWASP Agentic: ASI10 Rogue Agents, porque deja rastro de cada decisión.
MAESTRO: capa 5 Evaluation and Observability.
"""

# Librería estándar
import logging
import re
from pathlib import Path

# Logger dedicado a seguridad
logger = logging.getLogger("security.audit")

# Eventos permitidos. Cualquier otro se rechaza para no registrar texto libre
ALLOWED_EVENTS = {
    "input_rejected",
    "input_accepted",
    "rate_limited",
    "session_rejected",
    "intent_classified",
    "access_denied",
    "suspicious_chunk_skipped",
    "output_filtered",
    "ungrounded_answer",
    "human_review_required",
}

# Estado en minúsculas y guiones bajos, sin datos del usuario
STATUS_PATTERN = re.compile(r"[a-z_]{2,40}")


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
    # Escribir una línea por evento con fecha
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    logger.addHandler(file_handler)
    logger.setLevel(logging.INFO)


# Registrar un evento de seguridad
def log_security_event(event: str, status: str) -> None:
    """Rechaza eventos desconocidos y estados que puedan contener datos."""
    # Aceptar solo eventos conocidos
    if event not in ALLOWED_EVENTS:
        raise ValueError("Evento de auditoría no permitido")
    # Aceptar solo estados con formato controlado
    if not STATUS_PATTERN.fullmatch(status):
        raise ValueError("Estado de auditoría inválido")
    # Escribir el evento
    logger.info("security_event=%s status=%s", event, status)
