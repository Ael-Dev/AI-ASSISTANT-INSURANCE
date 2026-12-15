"""Base SQLite propia del asistente. Separada del CRM, que solo se abre en lectura.

Guarda tres cosas:
- users: usuarios con la clave cifrada con scrypt, nunca en texto plano.
- tickets: casos que un asesor humano debe atender.
- conversation_memory: las últimas conversaciones de cada cliente.

Todas las consultas usan parámetros para evitar inyección SQL. OWASP LLM05.
MAESTRO: capa 2 Data Operations.
"""

# Librería estándar
import sqlite3
from pathlib import Path

# Esquema de todas las tablas en un solo lugar
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    username TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    customer_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tickets (
    ticket_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    created_by TEXT NOT NULL,
    category TEXT NOT NULL,
    summary TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS conversation_memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('human', 'ai')),
    content TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS memory_by_customer ON conversation_memory (customer_id, id);
"""


# Abrir la base y crear las tablas si faltan
def connect_app_database(database_path: Path) -> sqlite3.Connection:
    """Devuelve una conexión lista para usar. Quien la abre debe cerrarla."""
    # Crear la carpeta de la base si no existe
    Path(database_path).parent.mkdir(parents=True, exist_ok=True)
    # Abrir la conexión y devolver filas como diccionarios
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    # Crear las tablas la primera vez
    connection.executescript(SCHEMA)
    return connection
