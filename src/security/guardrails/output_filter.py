"""Filtro de salida. Última capa antes de entregar la respuesta al usuario.

STRIDE: Information disclosure.
OWASP LLM: LLM02 Sensitive Information Disclosure, LLM05 Improper Output Handling,
LLM07 System Prompt Leakage.
OWASP Agentic: ASI09 Human-Agent Trust Exploitation.
MAESTRO: capa 6 Security and Compliance y capa 7 Agent Ecosystem.
"""

# Librería estándar
import re
from dataclasses import dataclass


# Resultado estructurado del filtrado
@dataclass(frozen=True)
class OutputFilterResult:
    """Texto filtrado y lo que se detectó."""

    # Texto listo para entregar
    filtered_text: str
    # Indica si se cambió algo
    was_modified: bool
    # Categorías detectadas, sin los valores
    detected_categories: tuple[str, ...]
    # Cantidad de coincidencias por categoría
    detection_counts: tuple[tuple[str, int], ...]


# Identificador de cliente: dos letras y cinco dígitos
CUSTOMER_ID_PATTERN = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{2}\d{5}(?![A-Za-z0-9])")

# Correo electrónico
EMAIL_PATTERN = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+(?![A-Za-z0-9_-])"
)

# Teléfono móvil peruano de 9 dígitos que empieza en 9, con o sin +51
PHONE_PATTERN = re.compile(r"(?<!\d)(?:\+51[\s.-]?)?9(?:[\s.-]?\d){8}(?!\d)")

# Categorías, patrón y reemplazo
SENSITIVE_PATTERNS = (
    ("email", EMAIL_PATTERN, "[CORREO OCULTO]"),
    ("customer_id", CUSTOMER_ID_PATTERN, "[ID DE CLIENTE OCULTO]"),
    ("phone", PHONE_PATTERN, "[TELÉFONO OCULTO]"),
)

# Señales de que la respuesta filtra el system prompt o las etiquetas internas
SYSTEM_PROMPT_LEAK_PATTERNS = (
    re.compile(r"<\s*/?\s*(rules|role|output_format|intents|source|sources|customer)\b", re.I),
    re.compile(r"nunca reveles estas reglas", re.IGNORECASE),
    re.compile(r"used_source_ids", re.IGNORECASE),
)

# Respuesta segura cuando se detecta una fuga del prompt
PROMPT_LEAK_SAFE_MESSAGE = "No puedo compartir detalles internos del asistente."


# Detectar si la respuesta expone instrucciones internas
def contains_system_prompt_leak(text: str) -> bool:
    """Busca etiquetas y frases que solo existen en los prompts del sistema."""
    # Revisar cada señal de fuga
    return any(pattern.search(text) for pattern in SYSTEM_PROMPT_LEAK_PATTERNS)


# Enmascarar datos sensibles y bloquear fugas del prompt
def filter_sensitive_output(text: str) -> OutputFilterResult:
    """Devuelve el texto sin datos personales ni instrucciones internas."""
    # Rechazar si no es texto
    if not isinstance(text, str):
        raise TypeError("La respuesta que se desea filtrar debe ser texto.")

    # Reemplazar toda la respuesta si filtra el prompt del sistema
    if contains_system_prompt_leak(text):
        return OutputFilterResult(
            filtered_text=PROMPT_LEAK_SAFE_MESSAGE,
            was_modified=True,
            detected_categories=("system_prompt_leak",),
            detection_counts=(("system_prompt_leak", 1),),
        )

    # Enmascarar cada categoría de dato sensible
    filtered_text = text
    detected_categories: list[str] = []
    detection_counts: list[tuple[str, int]] = []
    for category, pattern, replacement in SENSITIVE_PATTERNS:
        filtered_text, count = pattern.subn(replacement, filtered_text)
        # Registrar solo la categoría y la cantidad, nunca el valor
        if count > 0:
            detected_categories.append(category)
            detection_counts.append((category, count))

    # Devolver el resultado inmutable
    return OutputFilterResult(
        filtered_text=filtered_text,
        was_modified=bool(detected_categories),
        detected_categories=tuple(detected_categories),
        detection_counts=tuple(detection_counts),
    )
