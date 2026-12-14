"""Correr el asistente completo (orquestador + agentes) desde la terminal.

Uso interactivo:      uv run python scripts/run_assistant.py --customer-id BU79786
Con preguntas:        uv run python scripts/run_assistant.py --customer-id BU79786 "¿Mi prima?"

El modelo se elige en el .env (Ollama local o un proveedor con API key) sin tocar este código.
Antes hay que correr scripts/index_crm.py y scripts/index_knowledge_base.py.
"""

# Librería estándar
import argparse
import logging
import uuid

# Módulos del proyecto
from src.agents.orchestrator import build_assistant
from src.config.settings import get_settings


def print_answer(answer) -> None:
    """Imprimir la respuesta y sus fuentes."""
    print(f"\nRESPUESTA:\n{answer.answer}")
    print("\nFUENTES:")
    if not answer.sources:
        print("- Ninguna")
    for source in answer.sources:
        print(f"- {source}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Asistente Apex Shield Insurance")
    parser.add_argument("--customer-id", required=True, help="Cliente de la sesión, ej: BU79786")
    parser.add_argument("--session-id", default=None, help="Por defecto se genera uno nuevo")
    parser.add_argument("questions", nargs="*", help="Preguntas. Sin preguntas abre un chat")
    args = parser.parse_args()

    settings = get_settings()
    logging.basicConfig(level=settings.log_level)
    assistant = build_assistant(settings)
    session_id = args.session_id or uuid.uuid4().hex[:16]

    # Responder solo las preguntas recibidas como argumentos
    if args.questions:
        for question in args.questions:
            print(f"\nPREGUNTA: {question}")
            print_answer(assistant.ask(args.customer_id, session_id, question))
        return

    # Chat en bucle hasta Enter vacío o 'salir'
    print(f"Sesión {session_id}. Escribe tu pregunta. Enter vacío o 'salir' para terminar.")
    while True:
        question = input("\n> ").strip()
        if question.lower() in ("", "salir"):
            break
        print_answer(assistant.ask(args.customer_id, session_id, question))


# Correr solo si se ejecuta el archivo directamente
if __name__ == "__main__":
    main()
