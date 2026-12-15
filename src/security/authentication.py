"""Usuarios y sesiones iniciadas. Solo un usuario con sesión puede usar el asistente.

Protecciones:
- La clave se guarda con scrypt y sal aleatoria, nunca en texto plano.
  STRIDE: Information disclosure. OWASP LLM02.
- El customer_id sale del usuario autenticado, nunca de lo que escribe el cliente.
  STRIDE: Spoofing. OWASP Agentic ASI03 Identity and Privilege Abuse.
- Los tokens son aleatorios, vencen y se guardan solo como hash.
  STRIDE: Spoofing y Elevation of privilege.
MAESTRO: capa 4 Deployment and Infrastructure y capa 6 Security and Compliance.
"""

# Librería estándar
import hashlib
import hmac
import re
import secrets
import time
import uuid
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

# Módulos del proyecto
from src.config.settings import Settings
from src.schemas.customer import CUSTOMER_ID_PATTERN
from src.storage.app_database import connect_app_database

# Formato permitido del nombre de usuario
USERNAME_PATTERN = re.compile(r"[a-z0-9._-]{3,40}")

# Largo mínimo de una clave
PASSWORD_MIN_LENGTH = 8

# Parámetros de scrypt recomendados para claves de usuario
SCRYPT_COST = 2**14
SCRYPT_BLOCK_SIZE = 8
SCRYPT_PARALLELISM = 1

# Hash de una clave falsa para tardar lo mismo cuando el usuario no existe
DUMMY_PASSWORD_HASH = ""


# Cifrar una clave con una sal aleatoria
def hash_password(password: str) -> str:
    """Devuelve sal y hash en un solo texto con el formato scrypt$sal$hash."""
    # Generar una sal nueva para cada clave
    salt = secrets.token_bytes(16)
    # Derivar el hash con scrypt
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_COST,
        r=SCRYPT_BLOCK_SIZE,
        p=SCRYPT_PARALLELISM,
    )
    return f"scrypt${salt.hex()}${digest.hex()}"


# Comparar una clave con su hash guardado
def verify_password(password: str, stored_hash: str) -> bool:
    """Compara en tiempo constante para no dar pistas por el tiempo de respuesta."""
    # Separar las partes del hash guardado
    try:
        _, salt_hex, digest_hex = stored_hash.split("$")
    except ValueError:
        return False
    # Recalcular el hash con la misma sal
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=bytes.fromhex(salt_hex),
        n=SCRYPT_COST,
        r=SCRYPT_BLOCK_SIZE,
        p=SCRYPT_PARALLELISM,
    )
    return hmac.compare_digest(digest.hex(), digest_hex)


# Usuario que ya inició sesión
@dataclass(frozen=True)
class AuthenticatedUser:
    # Nombre del usuario
    username: str
    # Cliente del CRM que le pertenece
    customer_id: str
    # Sesión creada en el login. La memoria y los tickets se atan a ella
    session_id: str


# Usuarios guardados en la base del asistente
class UserStore:
    """Crea usuarios y valida sus claves."""

    def __init__(self, database_path: Path) -> None:
        # Ruta de la base SQLite del asistente
        self._database_path = database_path

    # Crear un usuario nuevo
    def create_user(self, username: str, password: str, customer_id: str) -> None:
        """Valida el formato de cada dato antes de guardarlo."""
        # Validar el nombre, la clave y el cliente
        if not USERNAME_PATTERN.fullmatch(username):
            raise ValueError("Nombre de usuario no válido")
        if len(password) < PASSWORD_MIN_LENGTH:
            raise ValueError("La clave es demasiado corta")
        if not re.fullmatch(CUSTOMER_ID_PATTERN, customer_id):
            raise ValueError("customer_id no válido")
        # Guardar el usuario con la clave cifrada
        with closing(connect_app_database(self._database_path)) as connection, connection:
            connection.execute(
                "INSERT INTO users (username, password_hash, customer_id) VALUES (?, ?, ?)",
                (username, hash_password(password), customer_id),
            )

    # Crear el usuario solo si todavía no existe
    def ensure_user(self, username: str, password: str, customer_id: str) -> bool:
        """Devuelve True si lo creó. Nunca cambia la clave de un usuario existente."""
        # Buscar si ya existe
        with closing(connect_app_database(self._database_path)) as connection:
            exists = connection.execute(
                "SELECT 1 FROM users WHERE username = ?", (username,)
            ).fetchone()
        if exists:
            return False
        # Crearlo la primera vez
        self.create_user(username, password, customer_id)
        return True

    # Validar usuario y clave
    def authenticate(self, username: str, password: str) -> str | None:
        """Devuelve el customer_id si la clave es correcta o None si no lo es."""
        # Rechazar formatos inválidos sin consultar la base
        if not USERNAME_PATTERN.fullmatch(username):
            return None
        # Buscar el usuario
        with closing(connect_app_database(self._database_path)) as connection:
            row = connection.execute(
                "SELECT password_hash, customer_id FROM users WHERE username = ?", (username,)
            ).fetchone()
        # Calcular un hash aunque el usuario no exista para tardar lo mismo
        if row is None:
            verify_password(password, _dummy_hash())
            return None
        # Devolver el cliente solo si la clave coincide
        return row["customer_id"] if verify_password(password, row["password_hash"]) else None


# Crear una sola vez el hash falso
def _dummy_hash() -> str:
    """Hash de relleno que se usa cuando el usuario no existe."""
    # Guardar el hash en la variable del módulo la primera vez
    global DUMMY_PASSWORD_HASH
    if not DUMMY_PASSWORD_HASH:
        DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(16))
    return DUMMY_PASSWORD_HASH


# Tokens de las sesiones iniciadas
class TokenStore:
    """Entrega tokens aleatorios que vencen. Solo guarda su hash."""

    def __init__(self, ttl_seconds: int, clock: Callable[[], float] = time.monotonic) -> None:
        # Segundos de validez de cada token
        self._ttl_seconds = ttl_seconds
        # Reloj inyectable para probar el vencimiento sin esperar
        self._clock = clock
        # Usuario y hora de vencimiento por hash del token
        self._tokens: dict[str, tuple[AuthenticatedUser, float]] = {}

    # Calcular el hash con el que se guarda un token
    @staticmethod
    def _key(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    # Entregar un token nuevo con una sesión nueva
    def issue(self, username: str, customer_id: str) -> tuple[str, AuthenticatedUser]:
        """Cada login abre una sesión distinta."""
        # Crear la sesión y el token
        user = AuthenticatedUser(username, customer_id, uuid.uuid4().hex)
        token = secrets.token_urlsafe(32)
        # Guardar el hash con su vencimiento
        self._tokens[self._key(token)] = (user, self._clock() + self._ttl_seconds)
        return token, user

    # Obtener el usuario dueño de un token
    def resolve(self, token: str) -> AuthenticatedUser | None:
        """Devuelve None si el token no existe o ya venció."""
        # Buscar el token
        entry = self._tokens.get(self._key(token))
        if entry is None:
            return None
        # Borrar y rechazar el token vencido
        user, expires_at = entry
        if self._clock() >= expires_at:
            self._tokens.pop(self._key(token), None)
            return None
        return user

    # Cerrar la sesión de un token
    def revoke(self, token: str) -> None:
        """El token deja de servir de inmediato."""
        self._tokens.pop(self._key(token), None)


# Crear el usuario por defecto la primera vez
def ensure_default_user(settings: Settings, user_store: UserStore) -> str | None:
    """Usa la clave del .env. Si no hay, genera una aleatoria y la devuelve para mostrarla.

    Devuelve la clave generada solo cuando la creó en este momento. En otro caso None.
    """
    # Tomar la clave del .env o generar una aleatoria
    configured = settings.default_password
    configured_value = configured.get_secret_value() if configured else ""
    password = configured_value or secrets.token_urlsafe(12)
    # Crear el usuario solo si no existe
    created = user_store.ensure_user(
        settings.default_username, password, settings.default_customer_id
    )
    # Devolver la clave solo si se generó ahora, para mostrarla una vez
    return password if created and not configured_value else None
