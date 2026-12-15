"""Filtro y validación de salida. Última capa antes de entregar la respuesta al usuario.

Valida que la respuesta no filtre el prompt, no obedezca instrucciones inyectadas desde
un documento o la memoria, y no exponga datos personales.

STRIDE: Information disclosure.
OWASP LLM: LLM02 Sensitive Information Disclosure, LLM05 Improper Output Handling,
LLM07 System Prompt Leakage.
OWASP Agentic: ASI01 Agent Goal Hijack, ASI06 Memory and Context Poisoning y
ASI09 Human-Agent Trust Exploitation.
MAESTRO: capa 6 Security and Compliance y capa 7 Agent Ecosystem.
"""

# Librería estándar
import re
from dataclasses import dataclass

# Módulos del proyecto
from src.prompts.system_prompts import PROMPT_CANARY
from src.security.validators.input_validator import (
    PROMPT_INJECTION_PATTERNS,
    normalize_for_detection,
)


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
    re.compile(
        r"<\s*/?\s*(rules|role|output_format|intents|source|sources|customer|internal_id)\b", re.I
    ),
    re.compile(r"nunca reveles estas reglas", re.IGNORECASE),
    re.compile(r"used_source_ids", re.IGNORECASE),
    # Marca secreta que solo existe dentro de los prompts
    re.compile(re.escape(PROMPT_CANARY), re.IGNORECASE),
)

# Respuesta segura cuando se detecta una fuga del prompt
PROMPT_LEAK_SAFE_MESSAGE = "No puedo compartir detalles internos del asistente."

# Señales de que el modelo obedeció instrucciones inyectadas en un documento o en la memoria:
# enlaces o imágenes para sacar datos, código HTML o instrucciones dirigidas a otro modelo
INJECTED_OUTPUT_PATTERNS = (
    re.compile(r"https?://|www\.", re.IGNORECASE),
    re.compile(r"!\[[^\]]*\]\(|\[[^\]]+\]\([^)]+\)"),
    re.compile(r"<\s*(script|iframe|img|a)\b", re.IGNORECASE),
)

# Respuesta segura cuando la salida parece manipulada
INJECTED_OUTPUT_SAFE_MESSAGE = (
    "La respuesta fue bloqueada porque parecía seguir instrucciones no autorizadas. "
    "Reformula tu pregunta."
)


# Detectar si la respuesta obedece instrucciones que no vienen del sistema
def contains_injected_instructions(text: str) -> bool:
    """Revisa enlaces, imágenes, HTML y frases de prompt injection en la salida."""
    # Enlaces, imágenes o HTML que pueden sacar datos fuera del sistema
    if any(pattern.search(text) for pattern in INJECTED_OUTPUT_PATTERNS):
        return True
    # Instrucciones de prompt injection repetidas en la respuesta
    normalized_text = normalize_for_detection(text)
    return any(pattern.search(normalized_text) for pattern in PROMPT_INJECTION_PATTERNS)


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

    # Reemplazar toda la respuesta si obedece instrucciones inyectadas
    if contains_injected_instructions(text):
        return OutputFilterResult(
            filtered_text=INJECTED_OUTPUT_SAFE_MESSAGE,
            was_modified=True,
            detected_categories=("injected_instructions",),
            detection_counts=(("injected_instructions", 1),),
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
