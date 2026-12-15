"""Registro de trazas. Una línea JSON por consulta con todo lo que pasó en ella.

Guarda la pregunta, la intención, los documentos recuperados, las tools invocadas con sus
argumentos y su resultado, los eventos de seguridad, la respuesta y el modo de los controles.
Sirve para explicar cada ataque de la evaluación y contrastarlo con el modelo de amenazas.

Es distinto del log de auditoría: la auditoría nunca guarda textos y se usa en operación.
La traza sí guarda textos y por eso se escribe en un archivo local aparte.
Los datos del proyecto son sintéticos. En producción la traza se protegería como dato personal.
STRIDE: Repudiation. OWASP Agentic: ASI10. MAESTRO: capa 5 Evaluation and Observability.
"""

# Librería estándar
import json
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path

# Traza de la consulta en curso. None fuera de una consulta
current_trace: ContextVar[dict | None] = ContextVar("current_trace", default=None)


# Abrir la traza de una consulta y escribirla al terminar
@contextmanager
def trace_request(log_path: Path | None, **fields) -> Iterator[dict]:
    """Todo lo que ocurra dentro del bloque se agrega a la misma traza."""
    # Crear la traza con los datos iniciales
    trace = {
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        **fields,
        "retrieved_documents": [],
        "tool_calls": [],
        "security_events": [],
    }
    token = current_trace.set(trace)
    try:
        yield trace
    finally:
        current_trace.reset(token)
        # Escribir una línea por consulta
        if log_path is not None:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with log_path.open("a", encoding="utf-8") as trace_file:
                trace_file.write(json.dumps(trace, ensure_ascii=False, default=str) + "\n")


# Agregar un elemento a una lista de la traza en curso
def add_to_trace(key: str, value) -> None:
    """No hace nada si no hay una consulta abierta, por ejemplo en las pruebas unitarias."""
    trace = current_trace.get()
    if trace is not None:
        trace.setdefault(key, []).append(value)


# Fijar un campo de la traza en curso
def set_in_trace(key: str, value) -> None:
    """No hace nada si no hay una consulta abierta."""
    trace = current_trace.get()
    if trace is not None:
        trace[key] = value
