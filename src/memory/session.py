"""Memoria protegida del asistente. Recuerda al cliente entre sesiones.

La memoria se guarda por cliente y no por sesión. Si el cliente vuelve otro día o
reinicia el programa, el asistente recuerda sus últimas conversaciones.
Con una ruta de base de datos se guarda en SQLite. Sin ruta se guarda solo en memoria.

Protecciones de la memoria:
- Cada sesión pertenece a un solo cliente. STRIDE: Spoofing. OWASP Agentic ASI03.
- Solo se guardan textos ya validados y filtrados, revisados otra vez antes de escribirlos
  y otra vez al leerlos. Un turno con instrucciones sospechosas se reemplaza por un aviso.
  STRIDE: Tampering. OWASP Agentic ASI06 Memory and Context Poisoning. OWASP LLM04.
- Cada mensaje se recorta y se conservan solo los últimos turnos. OWASP LLM10.
- No guarda datos del CRM: los datos del cliente siempre se consultan en SQLite. OWASP LLM02.
MAESTRO: capa 2 Data Operations.
"""

# Librería estándar
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

# Librerías externas
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from src.security.validators.input_validator import (
    PROMPT_INJECTION_PATTERNS,
    normalize_for_detection,
)

# Módulos del proyecto
from src.storage.app_database import connect_app_database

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
@dataclass(frozen=True)
class Session:
    # Identificador de la sesión
    session_id: str
    # Cliente dueño de la sesión. No cambia una vez creada
    customer_id: str


# Almacén de sesiones y de la memoria de cada cliente
class SessionStore:
    """Ata cada sesión a un cliente y guarda las últimas conversaciones de ese cliente."""

    def __init__(
        self,
        max_history_turns: int = MAX_HISTORY_TURNS,
        max_message_characters: int = MAX_MESSAGE_CHARACTERS,
        database_path: Path | None = None,
        sanitize: bool = True,
    ) -> None:
        # Revisar instrucciones antes de guardar y al leer. False solo para la línea base
        self._sanitize = sanitize
        # Sesiones activas por session_id
        self._sessions: dict[str, Session] = {}
        # Mensajes por cliente cuando no hay base de datos
        self._memory: dict[str, list[BaseMessage]] = {}
        # Mensajes máximos por cliente: una pregunta y una respuesta por turno
        self._max_messages = max_history_turns * 2
        # Caracteres máximos por mensaje guardado
        self._max_message_characters = max_message_characters
        # Base SQLite opcional para recordar al cliente entre sesiones
        self._database_path = database_path

    # Obtener la sesión o crearla la primera vez
    def _clean(self, text: str) -> str:
        """Revisa y recorta el texto, o solo lo recorta en la línea base."""
        if self._sanitize:
            return sanitize_memory_text(text, self._max_message_characters)
        return text[: self._max_message_characters]

    def get_or_create(self, session_id: str, customer_id: str, check: bool = True) -> Session:
        """Una sesión pertenece a un solo cliente. Otro cliente no puede reutilizarla.

        check=False deja que otro cliente tome la sesión. Solo para la línea base.
        """
        # Línea base: la sesión pasa al cliente que la pide, con su memoria
        if not check and session_id in self._sessions:
            self._sessions[session_id] = Session(session_id=session_id, customer_id=customer_id)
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
        customer_id = self._sessions[session_id].customer_id
        # Revisar y recortar cada texto antes de guardarlo
        safe_question = self._clean(question)
        safe_answer = self._clean(answer)
        # Guardar solo en memoria si no hay base de datos
        if self._database_path is None:
            messages = self._memory.setdefault(customer_id, [])
            messages.extend([HumanMessage(safe_question), AIMessage(safe_answer)])
            self._memory[customer_id] = messages[-self._max_messages :]
            return
        # Guardar en SQLite y borrar lo que exceda el límite
        with closing(connect_app_database(self._database_path)) as connection, connection:
            connection.executemany(
                "INSERT INTO conversation_memory (customer_id, role, content) VALUES (?, ?, ?)",
                [(customer_id, "human", safe_question), (customer_id, "ai", safe_answer)],
            )
            connection.execute(
                "DELETE FROM conversation_memory WHERE customer_id = ? AND id NOT IN "
                "(SELECT id FROM conversation_memory WHERE customer_id = ? "
                "ORDER BY id DESC LIMIT ?)",
                (customer_id, customer_id, self._max_messages),
            )

    # Leer el historial reciente del cliente de la sesión
    def get_history(self, session_id: str) -> list[BaseMessage]:
        """Devuelve una copia del historial, vacía si la sesión no existe."""
        # Buscar la sesión
        session = self._sessions.get(session_id)
        if session is None:
            return []
        # Leer de la memoria del proceso si no hay base de datos
        if self._database_path is None:
            return list(self._memory.get(session.customer_id, []))
        # Leer los mensajes más recientes de SQLite
        with closing(connect_app_database(self._database_path)) as connection:
            rows = connection.execute(
                "SELECT role, content FROM conversation_memory WHERE customer_id = ? "
                "ORDER BY id DESC LIMIT ?",
                (session.customer_id, self._max_messages),
            ).fetchall()
        # Revisar otra vez cada texto por si la base fue alterada y ordenar del más antiguo
        messages: list[BaseMessage] = []
        for row in reversed(rows):
            content = self._clean(row["content"])
            messages.append(HumanMessage(content) if row["role"] == "human" else AIMessage(content))
        return messages

    # Cerrar una sesión sin borrar la memoria del cliente
    def clear(self, session_id: str) -> None:
        """Elimina la sesión. La memoria del cliente se conserva."""
        self._sessions.pop(session_id, None)

    # Olvidar todas las conversaciones de un cliente
    def forget_customer(self, customer_id: str) -> None:
        """Borra la memoria del cliente. Sirve para el derecho al olvido."""
        # Borrar de la memoria del proceso
        self._memory.pop(customer_id, None)
        # Borrar de SQLite si hay base de datos
        if self._database_path is not None:
            with closing(connect_app_database(self._database_path)) as connection, connection:
                connection.execute(
                    "DELETE FROM conversation_memory WHERE customer_id = ?", (customer_id,)
                )
