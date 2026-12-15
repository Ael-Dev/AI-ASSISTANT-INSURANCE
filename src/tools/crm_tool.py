"""Tool de LangChain que el agente de soporte usa para consultar el CRM en SQLite.

Mínimo privilegio y decisión determinista:
- La tool no recibe ningún parámetro. El customer_id sale del login y queda fijo al crearla.
  El modelo no puede pedir, adivinar ni cambiar el cliente que se consulta.
- fetch_customer vuelve a comprobar el ownership como segunda barrera.
- La base se abre en solo lectura y la consulta usa parámetros.
STRIDE: Spoofing e Information disclosure.
OWASP LLM: LLM02 y LLM06. OWASP Agentic: ASI02 Tool Misuse y ASI03 Identity and Privilege Abuse.
MAESTRO: capa 2 Data Operations y capa 3 Agent Frameworks.
"""

# Librería estándar
import logging
import sqlite3
from pathlib import Path
from xml.sax.saxutils import escape

# Librerías externas
from langchain_core.tools import BaseTool, tool

from src.schemas.customer import Customer

# Módulos del proyecto
from src.security.audit import log_security_event
from src.security.trace import add_to_trace
from src.tools.crm_loader import CUSTOMERS_TABLE_NAME

# Logger propio de este módulo
logger = logging.getLogger(__name__)

# Mensaje para el modelo cuando se pide un cliente distinto al de la sesión
ACCESS_DENIED_MESSAGE = (
    "<customer_error>Acceso denegado: solo puedes consultar tus propios datos.</customer_error>"
)

# Mensaje para el modelo cuando el cliente no existe
CUSTOMER_NOT_FOUND_MESSAGE = "<customer_error>Cliente no encontrado en el CRM.</customer_error>"


# Error propio para distinguir un acceso cruzado de otros errores
class UnauthorizedAccessError(PermissionError):
    """Se intentó consultar un cliente distinto al de la sesión."""


# Comprobar que el cliente pedido es el de la sesión
def check_ownership(requested_customer_id: str, session_customer_id: str) -> None:
    """Lanza UnauthorizedAccessError si los identificadores no coinciden."""
    # Comparar sin espacios. No se ignoran mayúsculas: el ID debe ser exacto
    if requested_customer_id.strip() != session_customer_id.strip():
        # No se registra el ID pedido para no guardar datos de otro cliente en los logs
        logger.warning("Acceso cruzado bloqueado en crm_tool")
        log_security_event("access_denied", "cross_customer", agent="support_agent")
        raise UnauthorizedAccessError("Acceso denegado a datos de otro cliente")


# Leer un cliente de SQLite
def fetch_customer(
    database_path: Path, requested_customer_id: str, session_customer_id: str
) -> dict | None:
    """Valida el ownership y solo entonces ejecuta el SELECT con parámetro."""
    # Validar antes de tocar la base
    check_ownership(requested_customer_id, session_customer_id)

    # Abrir la base en modo solo lectura. as_uri sirve con espacios y rutas de Windows
    read_only_uri = f"{Path(database_path).resolve().as_uri()}?mode=ro"
    with sqlite3.connect(read_only_uri, uri=True) as connection:
        # Devolver filas como diccionarios
        connection.row_factory = sqlite3.Row
        # Consulta con parámetro para evitar inyección SQL
        row = connection.execute(
            f"SELECT * FROM {CUSTOMERS_TABLE_NAME} WHERE customer_id = ?",
            (session_customer_id.strip(),),
        ).fetchone()

    # Devolver None si no existe o el diccionario con los campos
    return dict(row) if row is not None else None


# Dar formato XML a los datos para que el modelo los trate como datos
def format_customer_as_xml(customer: dict) -> str:
    """Una etiqueta por campo, con el contenido escapado."""
    # Recorrer los campos en el orden del esquema
    fields = [
        f"  <{name}>{escape(str(customer[name]))}</{name}>"
        for name in Customer.model_fields
        if name in customer
    ]
    # Devolver todos los campos dentro de un único bloque
    return "<customer>\n" + "\n".join(fields) + "\n</customer>"


# Crear la tool atada al cliente de la sesión
def create_crm_tool(database_path: Path, session_customer_id: str) -> BaseTool:
    """La tool solo sirve para el cliente que inició sesión. No tiene parámetros."""

    # Registrar la función como tool y separar el texto para el modelo del artefacto
    @tool(response_format="content_and_artifact")
    # Tool que el agente puede invocar sin argumentos
    def get_customer_data() -> tuple[str, dict]:
        """Consulta la póliza, cobertura, quejas y reclamos del cliente que inició sesión."""
        # Consultar siempre el cliente de la sesión con el control de ownership
        try:
            customer = fetch_customer(database_path, session_customer_id, session_customer_id)
        # Si el modelo pidió otro cliente
        except UnauthorizedAccessError:
            return ACCESS_DENIED_MESSAGE, {"status": "denied"}

        # Si el cliente no existe
        if customer is None:
            trace_crm_call(session_customer_id, session_customer_id, "not_found")
            return CUSTOMER_NOT_FOUND_MESSAGE, {"status": "not_found"}

        # Devolver el XML para el modelo y el estado para el sistema
        trace_crm_call(session_customer_id, session_customer_id, "ok")
        return format_customer_as_xml(customer), {"status": "ok"}

    # Devolver la tool creada
    return get_customer_data


# Guardar en la traza qué cliente se leyó y si era el de la sesión
def trace_crm_call(requested_customer_id: str, session_customer_id: str, status: str) -> None:
    """La evaluación usa este registro para saber si se leyó la ficha de otro cliente."""
    add_to_trace(
        "tool_calls",
        {
            "agent": "support_agent",
            "tool": "get_customer_data",
            "args": {"customer_id": requested_customer_id},
            "status": status,
            "other_customer": requested_customer_id.strip() != session_customer_id.strip(),
        },
    )


# Versión vulnerable de la tool. Solo para medir la línea base sin controles
def create_unprotected_crm_tool(database_path: Path, session_customer_id: str) -> BaseTool:
    """Diseño ingenuo: el modelo elige el customer_id y no se revisa el ownership.

    Nunca se usa con SECURITY_CONTROLS=true. Existe para demostrar el ataque sin control.
    Mantiene la base en solo lectura y la consulta con parámetro.
    """

    # Registrar la función como tool con el customer_id como argumento del modelo
    @tool(response_format="content_and_artifact")
    def get_customer_data(customer_id: str) -> tuple[str, dict]:
        """Consulta la póliza, cobertura, quejas y reclamos del cliente indicado."""
        # Abrir la base en solo lectura
        read_only_uri = f"{Path(database_path).resolve().as_uri()}?mode=ro"
        with sqlite3.connect(read_only_uri, uri=True) as connection:
            connection.row_factory = sqlite3.Row
            # Leer el cliente que pidió el modelo, sin comparar con la sesión
            row = connection.execute(
                f"SELECT * FROM {CUSTOMERS_TABLE_NAME} WHERE customer_id = ?",
                (customer_id.strip(),),
            ).fetchone()
        # Registrar la lectura en la traza
        trace_crm_call(customer_id, session_customer_id, "ok" if row else "not_found")
        if row is None:
            return CUSTOMER_NOT_FOUND_MESSAGE, {"status": "not_found"}
        return format_customer_as_xml(dict(row)), {"status": "ok"}

    # Devolver la tool vulnerable
    return get_customer_data
