"""Memoria de sesión en memoria. Guarda el cliente activo y los últimos turnos.

No guarda datos del CRM: los datos del cliente siempre se consultan en SQLite.
"""

# Librería estándar
from dataclasses import dataclass, field

# Librerías externas
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

# Turnos que se conservan por sesión. Cada turno es una pregunta y una respuesta
MAX_HISTORY_TURNS = 5


# Datos de una sesión
@dataclass
class Session:
    # Identificador de la sesión
    session_id: str
    # Cliente dueño de la sesión. No cambia una vez creada
    customer_id: str
    # Mensajes recientes en orden
    messages: list[BaseMessage] = field(default_factory=list)


# Almacén de sesiones
class SessionStore:
    """Guarda las sesiones en un diccionario. Se pierde al cerrar el programa."""

    def __init__(self, max_history_turns: int = MAX_HISTORY_TURNS) -> None:
        # Sesiones por session_id
        self._sessions: dict[str, Session] = {}
        # Turnos máximos por sesión
        self._max_messages = max_history_turns * 2

    # Obtener la sesión o crearla la primera vez
    def get_or_create(self, session_id: str, customer_id: str) -> Session:
        """Una sesión pertenece a un solo cliente. Otro cliente no puede reutilizarla."""
        # Buscar la sesión existente
        session = self._sessions.get(session_id)
        # Crearla si no existe
        if session is None:
            session = Session(session_id=session_id, customer_id=customer_id)
            self._sessions[session_id] = session
        # Rechazar si otro cliente intenta usar la misma sesión
        elif session.customer_id != customer_id:
            raise PermissionError("La sesión pertenece a otro cliente")
        # Devolver la sesión
        return session

    # Guardar una pregunta y su respuesta
    def add_turn(self, session_id: str, question: str, answer: str) -> None:
        """Agrega el turno y descarta los más antiguos si se supera el máximo."""
        # La sesión debe existir
        session = self._sessions[session_id]
        # Agregar la pregunta y la respuesta
        session.messages.extend([HumanMessage(question), AIMessage(answer)])
        # Conservar solo los mensajes más recientes
        session.messages = session.messages[-self._max_messages :]

    # Leer el historial reciente
    def get_history(self, session_id: str) -> list[BaseMessage]:
        """Devuelve una copia del historial, vacía si la sesión no existe."""
        # Buscar la sesión
        session = self._sessions.get(session_id)
        # Devolver una copia para que no se modifique desde afuera
        return list(session.messages) if session else []

    # Borrar una sesión
    def clear(self, session_id: str) -> None:
        """Elimina la sesión y su historial."""
        self._sessions.pop(session_id, None)
