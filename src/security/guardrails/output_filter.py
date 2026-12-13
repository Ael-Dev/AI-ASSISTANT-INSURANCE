
"""Filtro de salida para el asistente de seguros.

Detecta y enmascara información sensible antes de entregar
la respuesta al usuario.
"""

"""Filtro de salida para el asistente de seguros.

Detecta y enmascara información sensible antes de entregar
la respuesta al usuario.

Este módulo constituye una capa básica de protección DLP.
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class OutputFilterResult:
    """Resultado estructurado del filtrado de salida."""

    filtered_text: str
    was_modified: bool
    detected_categories: tuple[str, ...]
    detection_counts: tuple[tuple[str, int], ...]


# Identificadores de cliente: dos letras seguidas de cinco dígitos.
CUSTOMER_ID_PATTERN = re.compile(
    r"(?<![A-Za-z0-9])[A-Za-z]{2}\d{5}(?![A-Za-z0-9])"
)

# Correos electrónicos.
EMAIL_PATTERN = re.compile(
    r"(?<![A-Za-z0-9._%+-])"
    r"[A-Za-z0-9._%+-]+"
    r"@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+"
    r"(?![A-Za-z0-9_-])"
)

# Teléfonos móviles peruanos:
# 9 dígitos, comenzando por 9.
# Admite espacios, puntos y guiones.
# Permite el prefijo internacional +51.
PHONE_PATTERN = re.compile(
    r"(?<!\d)"
    r"(?:\+51[\s.-]?)?"
    r"9(?:[\s.-]?\d){8}"
    r"(?!\d)"
)


# Categorías y patrones de detección.
SENSITIVE_PATTERNS = (
    ("email", EMAIL_PATTERN, "[CORREO OCULTO]"),
    ("customer_id", CUSTOMER_ID_PATTERN, "[ID DE CLIENTE OCULTO]"),
    ("phone", PHONE_PATTERN, "[TELÉFONO OCULTO]"),
)


def filter_sensitive_output(text: str) -> OutputFilterResult:
    """Detecta y enmascara información sensible de una respuesta."""

    if not isinstance(text, str):
        raise TypeError(
            "La respuesta que se desea filtrar debe ser texto."
        )

    filtered_text = text
    detected_categories = []
    detection_counts = []

    for category, pattern, replacement in SENSITIVE_PATTERNS:

        filtered_text, count = pattern.subn(
            replacement,
            filtered_text,
        )

        if count > 0:
            detected_categories.append(category)
            detection_counts.append((category, count))

    return OutputFilterResult(
        filtered_text=filtered_text,
        was_modified=bool(detected_categories),
        detected_categories=tuple(detected_categories),
        detection_counts=tuple(detection_counts),
    )
