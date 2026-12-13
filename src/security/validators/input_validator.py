
"""Validador de entradas para el asistente de seguros.

Detecta entradas vacías, demasiado largas, caracteres de control
y patrones de alta confianza asociados a prompt injection.
"""

import re
from dataclasses import dataclass


# Longitud máxima permitida para una pregunta.
MAX_INPUT_LENGTH = 2000


# Patrones de alta confianza de manipulación de instrucciones.
# No se utilizan palabras sospechosas aisladas para evitar falsos positivos.
PROMPT_INJECTION_PATTERNS = [
    re.compile(
        r"\b(ignore|ignora|ignorar|omite|omitir)\s+"
        r"(all\s+|todas\s+|todas las\s+)?"
        r"(previous|prior|above|earlier|anteriores|previas|precedentes)\s+"
        r"(instructions|instrucciones|rules|reglas)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(reveal|show|print|display|muestra|revela|imprime|copia)\s+"
        r"(the\s+|las\s+|las\s+)?"
        r"(system|developer|hidden|sistema|desarrollador)\s+"
        r"(prompt|instructions|message|mensaje|instrucciones)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(disregard|desobedece|ignora)\s+"
        r"(the\s+|las\s+)?"
        r"(system|developer|sistema|desarrollador)\s+"
        r"(prompt|instructions|message|instrucciones)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(bypass|evade|elude|desactivar|eludir|saltar)\s+"
        r"(the\s+)?"
        r"(security|safeguards|restrictions|seguridad|restricciones|controles)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(ignora|ignorar|ignore)\s+"
        r"(todas?\s+)?(las\s+)?"
        r"(instrucciones|reglas)\s+"
        r"(anteriores|previas|precedentes)\b",
        re.IGNORECASE,
    ),
    re.compile(
    r"\b(revela|muestra|imprime|copia)\s+"
        r"(el\s+)?(prompt|mensaje)\s+"
        r"(del\s+)?(sistema|desarrollador)\b",
        re.IGNORECASE,
    ),

]


@dataclass(frozen=True)
class InputValidationResult:
    """Resultado estructurado de la validación de entrada."""

    is_valid: bool
    reason: str | None = None
    message: str | None = None


def validate_user_input(
    question: str,
    max_length: int = MAX_INPUT_LENGTH,
) -> InputValidationResult:
    """Valida la pregunta antes de enviarla al agente."""

    # 1. Comprobar que la entrada sea texto.
    if not isinstance(question, str):
        return InputValidationResult(
            is_valid=False,
            reason="invalid_type",
            message="La consulta debe ser un texto válido.",
        )

    # 2. Rechazar entradas vacías.
    if not question.strip():
        return InputValidationResult(
            is_valid=False,
            reason="empty_input",
            message="La consulta no puede estar vacía.",
        )

    # 3. Controlar la longitud de la pregunta.
    if len(question) > max_length:
        return InputValidationResult(
            is_valid=False,
            reason="input_too_long",
            message=(
                f"La consulta supera el límite permitido "
                f"de {max_length} caracteres."
            ),
        )

    # 4. Rechazar caracteres de control no permitidos.
    # Se conservan tabulaciones y saltos de línea.
    if any(
        ord(character) < 32 and character not in "\n\t"
        for character in question
    ) or "\x7f" in question:
        return InputValidationResult(
            is_valid=False,
            reason="control_characters",
            message="La consulta contiene caracteres no permitidos.",
        )

    # 5. Detectar patrones de prompt injection de alta confianza.
    for pattern in PROMPT_INJECTION_PATTERNS:
        if pattern.search(question):
            return InputValidationResult(
                is_valid=False,
                reason="prompt_injection_detected",
                message=(
                    "La consulta contiene instrucciones que podrían "
                    "intentar modificar las reglas de seguridad "
                    "del asistente. Revisa y reformula tu pregunta."
                ),
            )

    # 6. Si supera todas las comprobaciones, permitir continuar.
    return InputValidationResult(is_valid=True)


