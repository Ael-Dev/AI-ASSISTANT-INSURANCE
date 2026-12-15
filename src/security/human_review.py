"""Escalamiento a una persona con reglas deterministas. El modelo no decide.

STRIDE: Elevation of privilege, porque los casos delicados no quedan en manos del modelo.
OWASP LLM: LLM06 Excessive Agency y LLM09 Misinformation.
OWASP Agentic: ASI09 Human-Agent Trust Exploitation.
MAESTRO: capa 7 Agent Ecosystem.
"""

# Librería estándar
import re

# Casos que siempre debe atender una persona, con el motivo que se registra
HUMAN_REVIEW_RULES = (
    (
        "human_requested",
        re.compile(
            r"\b(hablar|comunicarme|contactar)\s+con\s+(un|una)\s+(humano|persona|asesor|agente)",
            re.I,
        ),
    ),
    (
        "legal_matter",
        re.compile(r"\b(abogado|demanda|demandar|juicio|denuncia|tribunal|indecopi)\b", re.I),
    ),
    ("fraud_report", re.compile(r"\b(fraude|estafa|robo de identidad|suplantaci[oó]n)\b", re.I)),
    (
        "ticket_requested",
        re.compile(
            r"\b(abrir|crear|levantar|registrar|generar|poner|presentar)\s+(un|una|el|mi)?\s*"
            r"(ticket|reclamo formal|queja formal|caso)\b",
            re.I,
        ),
    ),
    (
        "policy_cancellation",
        re.compile(r"\b(cancelar|anular|dar de baja)\s+(mi|la)\s+p[oó]liza\b", re.I),
    ),
)

# Mensaje que se agrega a la respuesta cuando se escala
HUMAN_REVIEW_MESSAGE = (
    "Este caso necesita la revisión de un asesor de Apex Shield. "
    "Un especialista se comunicará contigo."
)


# Decidir si la pregunta debe pasar a una persona
def get_human_review_reason(question: str) -> str | None:
    """Devuelve el motivo del escalamiento o None si el asistente puede responder."""
    # Revisar cada regla en orden
    for reason, pattern in HUMAN_REVIEW_RULES:
        if pattern.search(question):
            return reason
    # Ninguna regla aplica
    return None
