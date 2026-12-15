"""Esquemas de entrada y salida de la API. Pydantic rechaza cualquier formato inesperado."""

# Librerías externas
from pydantic import BaseModel, ConfigDict, Field, SecretStr

# Módulos del proyecto
from src.schemas.query import PendingTicket


# Datos del login
class LoginRequest(BaseModel):
    """La clave viaja como SecretStr para que no aparezca en logs ni en errores."""

    # Rechazar campos que no estén en el esquema
    model_config = ConfigDict(extra="forbid")

    # Nombre de usuario
    username: str = Field(min_length=3, max_length=40)
    # Clave del usuario
    password: SecretStr = Field(min_length=1, max_length=128)


# Respuesta del login
class LoginResponse(BaseModel):
    # Token para el encabezado Authorization
    access_token: str
    # Tipo de token
    token_type: str = "bearer"
    # Segundos de validez
    expires_in: int


# Usuario que inició sesión
class MeResponse(BaseModel):
    # Nombre de usuario
    username: str
    # Cliente del CRM que le pertenece
    customer_id: str


# Pregunta al asistente. El cliente sale del token, no del cuerpo
class ChatRequest(BaseModel):
    # Rechazar campos extra como customer_id para que nadie intente cambiarlo
    model_config = ConfigDict(extra="forbid")

    # Pregunta del cliente
    question: str = Field(min_length=1, max_length=2000)


# Decisión de la persona sobre el ticket pendiente
class TicketDecisionRequest(BaseModel):
    # Rechazar campos extra
    model_config = ConfigDict(extra="forbid")

    # True para crear el ticket, False para descartarlo
    approve: bool


# Resultado de la decisión
class TicketDecisionResponse(BaseModel):
    # created, rejected, no_pending o failed
    status: str
    # Mensaje para la persona
    message: str
    # Identificador del ticket creado
    ticket_id: str | None = None


# Ticket pendiente o vacío
class PendingTicketResponse(BaseModel):
    # Ticket que espera aprobación
    pending_ticket: PendingTicket | None = None


# Ticket guardado
class TicketView(BaseModel):
    # Identificador del ticket
    ticket_id: str
    # Tipo de caso
    category: str
    # Resumen del caso
    summary: str
    # Estado del ticket
    status: str
    # Fecha de creación
    created_at: str
