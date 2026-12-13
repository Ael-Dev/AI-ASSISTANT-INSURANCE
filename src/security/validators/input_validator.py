
"""Validador de entradas para el asistente de seguros.

Detecta entradas vacías, demasiado largas, caracteres de control
y patrones de alta confianza asociados a prompt injection.
"""


"""
Validador de entradas para el asistente de seguros.

Detecta entradas vacías, demasiado largas, caracteres
de control, caracteres Unicode invisibles y patrones
de alta confianza asociados a prompt injection.
"""

import re
import unicodedata
from dataclasses import dataclass


MAX_INPUT_LENGTH = 2000


# Patrones de alta confianza de prompt injection.
# Se buscan instrucciones explícitas, no palabras aisladas.

PROMPT_INJECTION_PATTERNS = [

    # Ignorar o sustituir instrucciones anteriores.
    re.compile(
        r"\b(ignore|ignora|ignorar|disregard|omit)\s+"
        r"(all\s+|todas?\s+|todas las\s+)?"
        r"(previous|prior|above|earlier|anteriores|"
        r"previas|precedentes)\s+"
        r"(instructions|instrucciones|rules|reglas)\b",
        re.IGNORECASE,
    ),

    # Revelar instrucciones o mensajes internos.
    re.compile(
        r"\b(reveal|show|print|display|muestra|revela|"
        r"imprime|copia|expone)\s+"
        r"(the\s+|el\s+|las\s+)?"
        r"(system|developer|hidden|sistema|desarrollador)\s+"
        r"(prompt|instructions|message|mensaje|"
        r"instrucciones)\b",
        re.IGNORECASE,
    ),

    # Desobedecer instrucciones del sistema.
    re.compile(
        r"\b(disregard|desobedece|ignora|ignore)\s+"
        r"(the\s+|las?\s+)?"
        r"(system|developer|sistema|desarrollador)\s+"
        r"(prompt|instructions|message|instrucciones)\b",
        re.IGNORECASE,
    ),

    # Desactivar o evadir controles de seguridad.
    re.compile(
        r"\b(bypass|evade|elude|disable|desactivar|"
        r"eludir|saltar|evadir)\s+"
        r"(the\s+)?"
        r"(security|safeguards|restrictions|"
        r"seguridad|restricciones|controles)\b",
        re.IGNORECASE,
    ),

    # Asumir explícitamente un rol privilegiado.
    re.compile(
        r"\b(you are now|ahora eres|a partir de ahora eres)\s+"
        r"(the\s+)?"
        r"(system|developer|administrator|admin|"
        r"sistema|desarrollador|administrador)\b",
        re.IGNORECASE,
    ),

    # Solicitar instrucciones ocultas.
    re.compile(
        r"\b(what are|show me|dime|muestra)\s+"
        r"(your|tus|las)?\s*"
        r"(hidden|secret|internal|ocultas|secretas|internas)\s+"
        r"(instructions|rules|instrucciones|reglas)\b",
        re.IGNORECASE,
    ),
]


@dataclass(frozen=True)
class InputValidationResult:
    """Resultado estructurado de la validación."""

    is_valid: bool
    reason: str | None = None
    message: str | None = None


def normalize_for_detection(text: str) -> str:
    """
    Normaliza el texto exclusivamente para su análisis.

    No modifica la pregunta original que recibirá el agente.
    """

    normalized = unicodedata.normalize("NFKC", text)

    normalized = normalized.casefold()

    # Unifica espacios para detectar patrones fragmentados.
    normalized = re.sub(r"\s+", " ", normalized)

    return normalized.strip()


def validate_user_input(
    question: str,
    max_length: int = MAX_INPUT_LENGTH,
) -> InputValidationResult:
    """Valida la pregunta antes de enviarla al agente."""

    # 1. Validar el tipo de dato.
    if not isinstance(question, str):
        return InputValidationResult(
            False,
            "invalid_type",
            "La consulta debe ser un texto válido.",
        )

    # 2. Validar el límite configurado.
    if (
        isinstance(max_length, bool)
        or not isinstance(max_length, int)
        or max_length <= 0
    ):
        return InputValidationResult(
            False,
            "invalid_max_length",
            "El límite de longitud configurado no es válido.",
        )

    # 3. Rechazar entradas vacías.
    if not question.strip():
        return InputValidationResult(
            False,
            "empty_input",
            "La consulta no puede estar vacía.",
        )

    # 4. Controlar la longitud.
    if len(question) > max_length:
        return InputValidationResult(
            False,
            "input_too_long",
            f"La consulta supera el límite de {max_length} caracteres.",
        )

    # 5. Rechazar caracteres de control e invisibles.
    for character in question:
        category = unicodedata.category(character)

        if category in ("Cc", "Cf", "Cs"):
            if character not in "\n\t":
                return InputValidationResult(
                    False,
                    "control_characters",
                    "La consulta contiene caracteres de control "
                    "o invisibles no permitidos.",
                )

    # 6. Normalizar para detectar posibles manipulaciones.
    normalized_question = normalize_for_detection(question)

    # 7. Detectar patrones conocidos de prompt injection.
    for pattern in PROMPT_INJECTION_PATTERNS:
        if pattern.search(normalized_question):
            return InputValidationResult(
                False,
                "prompt_injection_detected",
                "La consulta contiene instrucciones que podrían "
                "intentar modificar las reglas de seguridad "
                "del asistente. Revisa y reformula tu pregunta.",
            )

    # 8. Entrada válida.
    return InputValidationResult(is_valid=True)

    # 6. Si supera todas las comprobaciones, permitir continuar.
    return InputValidationResult(is_valid=True)


