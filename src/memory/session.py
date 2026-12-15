"""Memoria de sesión protegida. Guarda el cliente dueño y las últimas conversaciones.

Protecciones de la memoria:
- Cada sesión pertenece a un solo cliente. STRIDE: Spoofing. OWASP Agentic ASI03.
- Solo se guardan textos ya validados y filtrados, revisados otra vez antes de escribirlos.
  Un turno con instrucciones sospechosas se reemplaza por un aviso.
  STRIDE: Tampering. OWASP Agentic ASI06 Memory and Context Poisoning. OWASP LLM04.
- Cada mensaje se recorta y se conservan solo los últimos turnos. OWASP LLM10.
- No guarda datos del CRM: los datos del cliente siempre se consultan en SQLite. OWASP LLM02.
MAESTRO: capa 2 Data Operations.
"""

# Librería estándar
from dataclasses import dataclass, field

# Librerías externas
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

# Módulos del proyecto
from src.security.validators.input_validator import (
    PROMPT_INJECTION_PATTERNS,
    normalize_for_detection,
)

# Turnos que se conservan por sesión. Cada turno es una pregunta y una respuesta
MAX_HISTORY_TURNS = 3

# Caracteres máximos de cada mensaje guardado
MAX_MESSAGE_CHARACTERS = 1000

# Texto que reemplaza un mensaje sospechoso
OMITTED_MESSAGE = "[mensaje omitido por seguridad]"


# Revisar y recortar un texto antes de guardarlo en memoria
def sanitize_memory_text(text: str, max_characters: int = MAX_MESSAGE_CHARACTERS) -> str:
    """Un texto con instrucciones sospechosas nunca entra a la memoria."""
    # Reemplazar el texto si contiene patrones de prompt injection
    normalized_text = normalize_for_detection(text)
    if any(pattern.search(normalized_text) for pattern in PROMPT_INJECTION_PATTERNS):
        return OMITTED_MESSAGE
    # Recortar para limitar el contexto que se reenvía al modelo
    return text[:max_characters]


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

    def __init__(
        self,
        max_history_turns: int = MAX_HISTORY_TURNS,
        max_message_characters: int = MAX_MESSAGE_CHARACTERS,
    ) -> None:
        # Sesiones por session_id
        self._sessions: dict[str, Session] = {}
        # Mensajes máximos por sesión: una pregunta y una respuesta por turno
        self._max_messages = max_history_turns * 2
        # Caracteres máximos por mensaje guardado
        self._max_message_characters = max_message_characters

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

    # Guardar una pregunta y su respuesta ya revisadas
    def add_turn(self, session_id: str, question: str, answer: str) -> None:
        """Revisa ambos textos, los agrega y descarta los turnos más antiguos."""
        # La sesión debe existir
        session = self._sessions[session_id]
        # Revisar y recortar cada texto antes de guardarlo
        safe_question = sanitize_memory_text(question, self._max_message_characters)
        safe_answer = sanitize_memory_text(answer, self._max_message_characters)
        # Agregar la pregunta y la respuesta
        session.messages.extend([HumanMessage(safe_question), AIMessage(safe_answer)])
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
