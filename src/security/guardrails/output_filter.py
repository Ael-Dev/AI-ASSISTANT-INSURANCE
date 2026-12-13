
"""Filtro de salida para el asistente de seguros.

Detecta y enmascara información sensible antes de entregar
la respuesta al usuario.
"""

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class OutputFilterResult:
    """Resultado estructurado del filtrado de salida."""

    filtered_text: str
    was_modified: bool
    detected_categories: list[str] = field(default_factory=list)


# Identificadores de cliente: dos letras seguidas de cinco dígitos.
CUSTOMER_ID_PATTERN = re.compile(
    r"\b[A-Za-z]{2}\d{5}\b"
)

# Direcciones de correo electrónico.
EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

# Teléfonos móviles peruanos: 9 dígitos que comienzan por 9,
# opcionalmente precedidos por el código internacional +51.
PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+51[\s-]?)?9\d{8}(?!\d)"
)


def filter_sensitive_output(text: str) -> OutputFilterResult:
    """Detecta y enmascara datos sensibles de una respuesta."""

    if not isinstance(text, str):
        raise TypeError("La respuesta que se desea filtrar debe ser texto.")

    filtered_text = text
    detected_categories = []

    # 1. Enmascarar identificadores de clientes.
    filtered_text, customer_id_count = CUSTOMER_ID_PATTERN.subn(
        "[ID DE CLIENTE OCULTO]",
        filtered_text,
    )

    if customer_id_count:
        detected_categories.append("customer_id")

    # 2. Enmascarar correos electrónicos.
    filtered_text, email_count = EMAIL_PATTERN.subn(
        "[CORREO OCULTO]",
        filtered_text,
    )

    if email_count:
        detected_categories.append("email")

    # 3. Enmascarar teléfonos móviles peruanos.
    filtered_text, phone_count = PHONE_PATTERN.subn(
        "[TELÉFONO OCULTO]",
        filtered_text,
    )

    if phone_count:
        detected_categories.append("phone")

    return OutputFilterResult(
        filtered_text=filtered_text,
        was_modified=bool(detected_categories),
        detected_categories=detected_categories,
    )
