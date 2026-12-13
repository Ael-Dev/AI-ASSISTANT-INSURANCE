
import logging
import re


logger = logging.getLogger("security.audit")

ALLOWED_EVENTS = {
    "input_rejected",
    "input_accepted",
    "access_denied",
    "output_filtered",
    "human_review_required",
}


def log_security_event(event: str, status: str) -> None:
    """
    Registra eventos de seguridad sin almacenar
    mensajes, customer_id, correos ni claves.
    """

    if event not in ALLOWED_EVENTS:
        raise ValueError("Evento de auditoría no permitido")

    if not re.fullmatch(r"[a-z_]{2,40}", status):
        raise ValueError("Estado de auditoría inválido")

    logger.info(
        "security_event=%s status=%s",
        event,
        status
    )
