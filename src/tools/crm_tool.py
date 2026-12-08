"""Tool de LangChain que el agente de soporte usa para consultar el CRM en SQLite.

Control C2 (ownership): solo se consulta el customer_id de la sesión activa.
"""

# Librería estándar
import logging
import sqlite3
from pathlib import Path
from xml.sax.saxutils import escape

# Librerías externas
from langchain_core.tools import BaseTool, tool

# Módulos del proyecto
from src.schemas.customer import Customer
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
    """La tool solo sirve para el cliente de la sesión. El modelo no puede cambiarlo."""

    # Registrar la función como tool y separar el texto para el modelo del artefacto
    @tool(response_format="content_and_artifact")
    # Tool que el agente puede invocar
    def get_customer_data(customer_id: str) -> tuple[str, dict]:
        """Consulta la póliza, cobertura, quejas y reclamos del cliente de la sesión."""
        # Intentar la consulta con el control de ownership
        try:
            customer = fetch_customer(database_path, customer_id, session_customer_id)
        # Si el modelo pidió otro cliente
        except UnauthorizedAccessError:
            return ACCESS_DENIED_MESSAGE, {"status": "denied"}

        # Si el cliente no existe
        if customer is None:
            return CUSTOMER_NOT_FOUND_MESSAGE, {"status": "not_found"}

        # Devolver el XML para el modelo y el estado para el sistema
        return format_customer_as_xml(customer), {"status": "ok"}

    # Devolver la tool creada
    return get_customer_data
