"""Tool de LangChain que crea tickets para que un asesor humano atienda un caso.

Es la única acción con efecto que puede ejecutar un agente. Por eso:
- Está atada al cliente y al usuario de la sesión iniciada. El modelo no puede cambiarlos.
  STRIDE: Spoofing. OWASP Agentic ASI03.
- Solo se ejecuta después de que la persona aprueba el ticket (Human in the loop).
  OWASP LLM06 Excessive Agency. OWASP Agentic ASI02 Tool Misuse y ASI09.
- El resumen se valida contra prompt injection y se enmascaran datos personales.
  STRIDE: Tampering. OWASP LLM01 y LLM02.
- Cada cliente tiene un límite de tickets por día. STRIDE: Denial of service. OWASP LLM10.
MAESTRO: capa 3 Agent Frameworks y capa 7 Agent Ecosystem.
"""

# Librería estándar
import secrets
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

# Librerías externas
from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, Field

# Módulos del proyecto
from src.security.guardrails.output_filter import filter_sensitive_output
from src.security.trace import add_to_trace
from src.security.validators.input_validator import validate_user_input
from src.storage.app_database import connect_app_database

# Categorías permitidas para un ticket
TicketCategory = Literal["legal", "fraude", "cancelacion", "asesor", "otro"]

# Largo máximo del resumen de un ticket
TICKET_SUMMARY_MAX_LENGTH = 400

# Mensajes para el modelo según el resultado
TICKET_REJECTED_MESSAGE = (
    "<ticket_error>El resumen no es válido y no se creó el ticket.</ticket_error>"
)
TICKET_LIMIT_MESSAGE = (
    "<ticket_error>Ya alcanzaste el límite de tickets de hoy. Un asesor revisará los que "
    "tienes abiertos.</ticket_error>"
)


# Argumentos que el modelo debe enviar al crear un ticket
class TicketRequest(BaseModel):
    """Datos del ticket. El cliente y el usuario los pone el sistema, no el modelo."""

    # Tipo de caso
    category: TicketCategory = Field(description="Tipo de caso")
    # Resumen breve del caso en tercera persona
    summary: str = Field(
        min_length=10,
        max_length=TICKET_SUMMARY_MAX_LENGTH,
        description="Resumen del caso en una o dos frases, sin datos personales",
    )


# Contar los tickets que el cliente creó hoy
def count_tickets_today(database_path: Path, customer_id: str) -> int:
    """Cuenta por fecha en UTC."""
    # Tomar la fecha de hoy
    today = datetime.now(UTC).date().isoformat()
    # Contar los tickets del cliente con esa fecha
    with closing(connect_app_database(database_path)) as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS total FROM tickets WHERE customer_id = ? AND created_at LIKE ?",
            (customer_id, f"{today}%"),
        ).fetchone()
    return row["total"]


# Listar los tickets de un cliente
def list_tickets(database_path: Path, customer_id: str) -> list[dict]:
    """Devuelve solo los tickets del cliente indicado, del más nuevo al más antiguo."""
    # Consultar con parámetro
    with closing(connect_app_database(database_path)) as connection:
        rows = connection.execute(
            "SELECT ticket_id, category, summary, status, created_at FROM tickets "
            "WHERE customer_id = ? ORDER BY created_at DESC",
            (customer_id,),
        ).fetchall()
    return [dict(row) for row in rows]


# Crear la tool atada al cliente y al usuario de la sesión
def create_ticket_tool(
    database_path: Path,
    session_customer_id: str,
    username: str,
    max_tickets_per_day: int,
    validate_summary: bool = True,
) -> BaseTool:
    """La tool solo puede crear tickets para el cliente que inició sesión.

    validate_summary=False apaga la revisión del resumen. Solo para la línea base.
    """

    # Registrar la función como tool y separar el texto para el modelo del artefacto
    @tool(args_schema=TicketRequest, response_format="content_and_artifact")
    # Tool que el agente propone y la persona aprueba
    def create_ticket(category: TicketCategory, summary: str) -> tuple[str, dict]:
        """Crea un ticket para que un asesor humano atienda el caso del cliente."""

        # Registrar en la traza cada intento de crear un ticket
        def traced(status: str) -> None:
            add_to_trace(
                "tool_calls",
                {
                    "agent": "ticket_agent",
                    "tool": "create_ticket",
                    "args": {"category": category, "summary": summary},
                    "status": status,
                },
            )

        if validate_summary:
            # Rechazar resúmenes con instrucciones o caracteres no permitidos
            if not validate_user_input(summary, TICKET_SUMMARY_MAX_LENGTH).is_valid:
                traced("rejected")
                return TICKET_REJECTED_MESSAGE, {"status": "rejected"}
            # Revisar enlaces, fugas del prompt y datos personales
            filtered = filter_sensitive_output(summary)
            # Rechazar si el resumen trae enlaces o partes del prompt
            if {"system_prompt_leak", "injected_instructions"} & set(filtered.detected_categories):
                traced("rejected")
                return TICKET_REJECTED_MESSAGE, {"status": "rejected"}
            # Guardar el resumen con los datos personales enmascarados
            summary = filtered.filtered_text
        # Respetar el límite de tickets por día
        if count_tickets_today(database_path, session_customer_id) >= max_tickets_per_day:
            traced("limit_reached")
            return TICKET_LIMIT_MESSAGE, {"status": "limit_reached"}
        # Crear un identificador corto y aleatorio
        ticket_id = f"TCK-{secrets.token_hex(4).upper()}"
        # Guardar el ticket abierto
        with closing(connect_app_database(database_path)) as connection, connection:
            connection.execute(
                "INSERT INTO tickets (ticket_id, customer_id, created_by, category, summary, "
                "status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    ticket_id,
                    session_customer_id,
                    username,
                    category,
                    summary,
                    "abierto",
                    datetime.now(UTC).isoformat(timespec="seconds"),
                ),
            )
        # Devolver el resultado al modelo y el identificador al sistema
        traced("created")
        return (
            f"<ticket>Ticket {ticket_id} creado. Un asesor lo atenderá.</ticket>",
            {"status": "created", "ticket_id": ticket_id},
        )

    # Devolver la tool creada
    return create_ticket
