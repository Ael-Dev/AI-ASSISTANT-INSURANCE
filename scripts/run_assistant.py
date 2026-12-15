"""Conversar con el asistente desde la terminal, con login y todas las capas de seguridad.

Uso: uv run python scripts/run_assistant.py
Demostración sin defensas: uv run python scripts/run_assistant.py --controles off
Pide usuario y clave. La clave no se muestra al escribirla.
Requisitos: haber ejecutado index_crm.py e index_knowledge_base.py, y tener Ollama encendido.
"""

# Librería estándar
import argparse
import getpass
from pathlib import Path

# Módulos del proyecto
from src.agents.orchestrator import ask_assistant
from src.api.services import build_services
from src.config.model_factory import select_models
from src.config.settings import get_settings
from src.security.audit import audit_context, log_security_event
from src.security.controls import describe_controls
from src.security.guardrails.decision_guard import create_decision_guard


# Imprimir la respuesta y cómo la trató cada capa
def print_answer(answer) -> None:
    """Muestra la respuesta, la intención, los bloqueos y las fuentes."""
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


# Iniciar sesión con usuario y clave
def login(services):
    """Devuelve el usuario autenticado o None después de fallar."""
    # Pedir los datos. getpass oculta la clave
    username = input("Usuario: ").strip()
    password = getpass.getpass("Clave: ")
    # Limitar los intentos por usuario
    if not services.login_limiter.allow(username.lower()):
        print("Demasiados intentos. Espera unos minutos.")
        return None
    # Validar la clave cifrada
    customer_id = services.user_store.authenticate(username, password)
    if customer_id is None:
        with audit_context(None, None):
            log_security_event("login_failed", "invalid_credentials")
        print("Usuario o clave incorrectos.")
        return None
    # Abrir la sesión
    _, user = services.token_store.issue(username, customer_id)
    with audit_context(user.username, user.session_id):
        log_security_event("login_succeeded", "ok")
    return user


def main() -> None:
    # Leer el interruptor. Sin argumento se usa SECURITY_CONTROLS del .env
    parser = argparse.ArgumentParser(description="Conversar con el asistente")
    parser.add_argument("--controles", choices=["on", "off"], default=None)
    args = parser.parse_args()
    settings = get_settings()
    if args.controles:
        settings = settings.model_copy(update={"security_controls": args.controles == "on"})
    # Sin defensas se usa otra base para no ensuciar los tickets ni la memoria reales
    if not settings.security_controls:
        demo_database = Path("data/processed/assistant_sin_controles.db")
        settings = settings.model_copy(update={"app_database_path": demo_database})
    # Mostrar qué controles quedaron activos
    has_decision_guard = create_decision_guard(settings) is not None
    print("\n".join(describe_controls(settings.security_controls, has_decision_guard)))

    # Cargar los modelos y crear el usuario por defecto si falta
    print("\nCargando el asistente...")
    services = build_services(settings)
    # Mostrar el orden de los modelos. El primero responde y los demás son respaldo
    print("Modelos: " + " > ".join(model.name for model in select_models(settings)))
    if services.generated_password:
        print(
            f"Usuario {services.settings.default_username} creado con la clave "
            f"{services.generated_password}. Guárdala, no se volverá a mostrar."
        )

    # Pedir login hasta tres veces
    user = None
    for _ in range(3):
        user = login(services)
        if user:
            break
    if user is None:
        return
    print(f"\nHola {user.username}. Enter vacío o 'salir' para terminar.")

    # Conversar en bucle
    while True:
        question = input("\nTÚ: ").strip()
        if question.lower() in ("", "salir"):
            break
        answer = ask_assistant(
            services.orchestrator, user.session_id, user.customer_id, question, user.username
        )
        print_answer(answer)
        # Pedir la aprobación de la persona si hay un ticket preparado
        if answer.pending_ticket:
            decision = input("\n¿Crear el ticket? (si/no): ").strip().lower()
            with audit_context(user.username, user.session_id):
                result = services.ticket_desk.decide(
                    user.session_id, user.customer_id, decision in ("si", "sí", "s")
                )
            print(f"\nASISTENTE:\n{result.message}")


# Correr solo si se ejecuta el archivo directamente
if __name__ == "__main__":
    main()
