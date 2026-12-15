"""Límite de peticiones por sesión con ventana deslizante.

STRIDE: Denial of service.
OWASP LLM: LLM10 Unbounded Consumption.
OWASP Agentic: ASI08 Cascading Failures.
MAESTRO: capa 4 Deployment and Infrastructure.
"""

# Librería estándar
import time
from collections import defaultdict, deque
from collections.abc import Callable


# Limitador en memoria. Basta para un solo proceso local
class SlidingWindowRateLimiter:
    """Permite como máximo max_requests por sesión dentro de window_seconds."""

    def __init__(
        self,
        max_requests: int,
        window_seconds: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        # Peticiones permitidas dentro de la ventana
        self._max_requests = max_requests
        # Duración de la ventana en segundos
        self._window_seconds = window_seconds
        # Reloj inyectable para poder probarlo sin esperar
        self._clock = clock
        # Momentos de las peticiones recientes por sesión
        self._request_times: dict[str, deque[float]] = defaultdict(deque)

    # Registrar la petición y decir si está permitida
    def allow(self, session_id: str) -> bool:
        """Devuelve False si la sesión superó el límite."""
        # Tomar la hora actual y las peticiones de la sesión
        now = self._clock()
        request_times = self._request_times[session_id]
        # Descartar las peticiones que ya salieron de la ventana
        while request_times and now - request_times[0] >= self._window_seconds:
            request_times.popleft()
        # Rechazar si ya se alcanzó el máximo
        if len(request_times) >= self._max_requests:
            return False
        # Registrar la petición permitida
        request_times.append(now)
        return True
