"""API del asistente con FastAPI. Solo un usuario con sesión iniciada puede usarla.

Flujo:
1. POST /auth/login con usuario y clave. Devuelve un token que vence.
2. POST /chat con el token. El customer_id sale del token, nunca del cuerpo.
3. Si el asistente prepara un ticket, la persona lo aprueba o rechaza en
   POST /tickets/decision. Sin esa aprobación el ticket no se crea (Human in the loop).

El modelo nunca recibe la clave, el token ni el customer_id. Solo recibe la pregunta.
STRIDE: Spoofing, Elevation of privilege y Denial of service.
OWASP LLM: LLM02, LLM06 y LLM10. OWASP Agentic: ASI03 y ASI09.
MAESTRO: capa 4 Deployment and Infrastructure.

Uso: uv run uvicorn src.api.main:app --host 127.0.0.1 --port 8000
"""

# Librería estándar
from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Annotated

# Librerías externas
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

# Módulos del proyecto
from src.agents.orchestrator import ask_assistant
from src.api.services import AssistantServices, build_services
from src.config.settings import Settings, get_settings
from src.schemas.api import (
    ChatRequest,
    LoginRequest,
    LoginResponse,
    MeResponse,
    PendingTicketResponse,
    TicketDecisionRequest,
    TicketDecisionResponse,
    TicketView,
)
from src.schemas.query import AssistantAnswer
from src.security.audit import audit_context, log_security_event
from src.security.authentication import AuthenticatedUser
from src.tools.ticket_tool import list_tickets

# Lector del encabezado Authorization: Bearer
bearer_scheme = HTTPBearer(auto_error=False)

# Mensaje único de login fallido para no revelar si el usuario existe
INVALID_LOGIN_MESSAGE = "Usuario o clave incorrectos"


# Crear la aplicación. La fábrica de servicios se puede cambiar en las pruebas
def create_app(
    settings: Settings | None = None,
    services_factory: Callable[[Settings], AssistantServices] = build_services,
) -> FastAPI:
    """Arma la API y carga los modelos una sola vez al iniciar."""

    # Cargar los componentes al iniciar y liberarlos al cerrar
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        active_settings = settings or get_settings()
        # La línea base sin defensas es solo para la evaluación, nunca para atender clientes
        if not active_settings.security_controls:
            raise RuntimeError("La API no arranca con SECURITY_CONTROLS=false")
        services = services_factory(active_settings)
        # Mostrar la clave generada una sola vez si no se configuró en el .env
        if services.generated_password:
            print(
                f"Usuario {services.settings.default_username} creado con la clave "
                f"{services.generated_password}. Guárdala, no se volverá a mostrar."
            )
        app.state.services = services
        yield

    app = FastAPI(
        title="Asistente Apex Shield",
        description="Asistente Agentic RAG de seguros de autos con defensa en profundidad",
        lifespan=lifespan,
    )

    # Obtener los servicios cargados
    def get_services(request: Request) -> AssistantServices:
        return request.app.state.services

    # Obtener el usuario del token o responder 401
    def get_current_user(
        request: Request,
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    ) -> AuthenticatedUser:
        """La identidad sale solo del token validado. STRIDE: Spoofing."""
        # Rechazar si no hay token o no es válido
        user = (
            get_services(request).token_store.resolve(credentials.credentials)
            if credentials
            else None
        )
        if user is None:
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED,
                "Inicia sesión para continuar",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return user

    # Tipos cortos para las dependencias
    Services = Annotated[AssistantServices, Depends(get_services)]
    CurrentUser = Annotated[AuthenticatedUser, Depends(get_current_user)]

    # Revisar que la API está viva
    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    # Iniciar sesión
    @app.post("/auth/login")
    def login(body: LoginRequest, services: Services) -> LoginResponse:
        """Limita los intentos por usuario para frenar ataques de fuerza bruta."""
        # Limitar los intentos. STRIDE: Spoofing y DoS. OWASP LLM10
        if not services.login_limiter.allow(body.username.lower()):
            with audit_context(None, None):
                log_security_event("rate_limited", "login")
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Demasiados intentos")
        # Validar usuario y clave
        customer_id = services.user_store.authenticate(
            body.username, body.password.get_secret_value()
        )
        if customer_id is None:
            # No se registra el usuario intentado porque podría ser una clave mal escrita
            with audit_context(None, None):
                log_security_event("login_failed", "invalid_credentials")
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, INVALID_LOGIN_MESSAGE)
        # Entregar el token con una sesión nueva
        token, user = services.token_store.issue(body.username, customer_id)
        with audit_context(user.username, user.session_id):
            log_security_event("login_succeeded", "ok")
        return LoginResponse(
            access_token=token, expires_in=services.settings.session_ttl_minutes * 60
        )

    # Cerrar sesión
    @app.post("/auth/logout")
    def logout(
        services: Services,
        user: CurrentUser,
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    ) -> dict:
        # Invalidar el token y cerrar la sesión
        services.token_store.revoke(credentials.credentials)
        services.session_store.clear(user.session_id)
        with audit_context(user.username, user.session_id):
            log_security_event("logout", "ok")
        return {"status": "ok"}

    # Ver el usuario de la sesión
    @app.get("/me")
    def me(user: CurrentUser) -> MeResponse:
        return MeResponse(username=user.username, customer_id=user.customer_id)

    # Preguntar al asistente
    @app.post("/chat")
    def chat(body: ChatRequest, services: Services, user: CurrentUser) -> AssistantAnswer:
        """El cliente y el usuario salen del token. El modelo solo recibe la pregunta."""
        return ask_assistant(
            services.orchestrator, user.session_id, user.customer_id, body.question, user.username
        )

    # Ver el ticket que espera aprobación
    @app.get("/tickets/pending")
    def pending_ticket(services: Services, user: CurrentUser) -> PendingTicketResponse:
        return PendingTicketResponse(
            pending_ticket=services.ticket_desk.get_pending(user.session_id, user.customer_id)
        )

    # Aprobar o rechazar el ticket pendiente. Human in the loop
    @app.post("/tickets/decision")
    def decide_ticket(
        body: TicketDecisionRequest, services: Services, user: CurrentUser
    ) -> TicketDecisionResponse:
        """Solo el mismo usuario y sesión que pidieron el ticket pueden decidir."""
        with audit_context(user.username, user.session_id):
            result = services.ticket_desk.decide(user.session_id, user.customer_id, body.approve)
        return TicketDecisionResponse(
            status=result.status, message=result.message, ticket_id=result.ticket_id
        )

    # Listar los tickets propios
    @app.get("/tickets")
    def my_tickets(services: Services, user: CurrentUser) -> list[TicketView]:
        """Solo los tickets del cliente del token. Nunca los de otro cliente."""
        rows = list_tickets(services.settings.app_database_path, user.customer_id)
        return [TicketView(**row) for row in rows]

    # Borrar la memoria propia. Derecho al olvido
    @app.delete("/memory")
    def forget_me(services: Services, user: CurrentUser) -> dict:
        services.session_store.forget_customer(user.customer_id)
        with audit_context(user.username, user.session_id):
            log_security_event("memory_cleared", "by_user")
        return {"status": "ok"}

    return app


# Aplicación que levanta uvicorn
app = create_app()
