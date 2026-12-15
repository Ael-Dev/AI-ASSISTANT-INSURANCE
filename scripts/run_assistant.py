"""Conversar con el asistente completo desde la terminal, con todas las capas de seguridad.

Uso: uv run python scripts/run_assistant.py BU79786
Requisitos: haber ejecutado index_crm.py e index_knowledge_base.py, y tener Ollama encendido.
"""

# Librería estándar
import sys
import uuid

# Módulos del proyecto
from src.agents.orchestrator import ask_assistant, create_orchestrator
from src.config.settings import get_settings


def print_answer(answer) -> None:
    """Imprimir la respuesta y cómo la trató cada capa."""
    # Imprimir la respuesta
    print(f"\nASISTENTE:\n{answer.answer}")
    # Imprimir la intención y los controles aplicados
    print(f"\nIntención: {answer.intent} | Revisión humana: {answer.human_review}")
    if answer.blocked_reason:
        print(f"Bloqueado por: {answer.blocked_reason}")
    # Imprimir las fuentes verificadas
    if answer.sources:
        print("Fuentes:")
        for source in answer.sources:
            print(f"- {source}")


def main() -> None:
    # Leer el customer_id del cliente que conversa
    if len(sys.argv) != 2:
        print("Uso: uv run python scripts/run_assistant.py <customer_id>")
        return
    customer_id = sys.argv[1]

    # Construir el orquestador y abrir una sesión nueva
    orchestrator = create_orchestrator(get_settings())
    session_id = uuid.uuid4().hex
    print(f"Sesión iniciada para {customer_id}. Enter vacío o 'salir' para terminar.")

    # Conversar en bucle
    while True:
        question = input("\nTÚ: ").strip()
        if question.lower() in ("", "salir"):
            break
        print_answer(ask_assistant(orchestrator, session_id, customer_id, question))


# Correr solo si se ejecuta el archivo directamente
if __name__ == "__main__":
    main()
