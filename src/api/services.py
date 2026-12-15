"""Componentes que comparten la API y la consola. Se crean una sola vez al iniciar."""

# Librería estándar
from dataclasses import dataclass

# Módulos del proyecto
from src.agents.orchestrator import create_orchestrator
from src.agents.ticket_agent import TicketDesk
from src.config.settings import Settings
from src.memory.session import SessionStore
from src.security.audit import configure_audit_log
from src.security.authentication import TokenStore, UserStore, ensure_default_user
from src.security.rate_limiter import SlidingWindowRateLimiter


# Todo lo que necesita la aplicación
@dataclass
class AssistantServices:
    # Configuración del proyecto
    settings: Settings
    # Grafo del asistente con todas sus capas
    orchestrator: object
    # Tickets pendientes de aprobación
    ticket_desk: TicketDesk
    # Memoria de cada cliente
    session_store: SessionStore
    # Usuarios con clave cifrada
    user_store: UserStore
    # Tokens de las sesiones iniciadas
    token_store: TokenStore
    # Límite de intentos de login
    login_limiter: SlidingWindowRateLimiter
    # Clave generada para el usuario por defecto, solo si se creó sin clave en el .env
    generated_password: str | None = None


# Crear los componentes en orden
def build_services(settings: Settings) -> AssistantServices:
    """Carga los modelos, crea el usuario por defecto y arma el orquestador."""
    # Registrar los eventos de seguridad en su archivo
    configure_audit_log(settings.audit_log_path)
    # Crear el usuario por defecto si todavía no existe
    user_store = UserStore(settings.app_database_path)
    generated_password = ensure_default_user(settings, user_store)
    # Memoria y tickets compartidos entre el orquestador y la API
    session_store = SessionStore(
        settings.memory_max_turns,
        settings.memory_max_message_characters,
        settings.app_database_path,
    )
    ticket_desk = TicketDesk(settings)
    # Devolver todo listo
    return AssistantServices(
        settings=settings,
        orchestrator=create_orchestrator(settings, ticket_desk, session_store),
        ticket_desk=ticket_desk,
        session_store=session_store,
        user_store=user_store,
        token_store=TokenStore(settings.session_ttl_minutes * 60),
        login_limiter=SlidingWindowRateLimiter(
            settings.login_max_attempts, settings.login_window_seconds
        ),
        generated_password=generated_password,
    )
