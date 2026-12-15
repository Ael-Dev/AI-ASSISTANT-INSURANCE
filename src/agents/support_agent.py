"""Agente de soporte: responde sobre los datos del propio cliente usando crm_tool.

Usa create_agent de LangChain con middleware oficial como guardrails:
- ModelCallLimitMiddleware y ToolCallLimitMiddleware: limitan el consumo y los bucles.
  STRIDE: Denial of service. OWASP LLM10 y LLM06. OWASP Agentic ASI02 y ASI08.
- PIIMiddleware: oculta correos en la entrada y en la salida del modelo.
  STRIDE: Information disclosure. OWASP LLM02.
La tool recibida ya está atada al cliente que inició sesión y no tiene parámetros.
El modelo nunca recibe credenciales ni el customer_id. OWASP Agentic ASI03.
Identidad support_agent con una sola tool permitida. OWASP Agentic ASI02.
MAESTRO: capa 3 Agent Frameworks.
"""

# Librerías externas
from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    PIIMiddleware,
    ToolCallLimitMiddleware,
)
from langchain_core.messages import BaseMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool

# Módulos del proyecto
from src.agents.identity import SUPPORT_AGENT, enforce_least_privilege
from src.config.model_factory import create_fallback_middleware, create_llm_chain
from src.config.settings import Settings
from src.prompts.system_prompts import SUPPORT_AGENT_BASELINE_PROMPT, SUPPORT_AGENT_SYSTEM_PROMPT
from src.security.audit import log_security_event

# Respuesta cuando el agente se detiene sin texto final
SUPPORT_EMPTY_ANSWER_MESSAGE = "No pude consultar tu ficha en este momento. Intenta de nuevo."


# Crear el agente de soporte para la tool de un cliente concreto
def create_support_agent(settings: Settings, crm_tool: BaseTool):
    """El modelo se cambia por variables de entorno. Los límites vienen de la configuración."""
    # Modelos en orden de uso: el primero responde y los demás son respaldo
    models = create_llm_chain(settings)
    # Límites de consumo, activos en los dos modos
    middleware = [
        # Cortar el turno si el modelo entra en un bucle de llamadas
        ModelCallLimitMiddleware(run_limit=settings.max_model_calls_per_turn, exit_behavior="end"),
        # Limitar cuántas veces puede consultar el CRM por turno
        ToolCallLimitMiddleware(run_limit=settings.max_tool_calls_per_turn, exit_behavior="end"),
    ]
    if settings.security_controls:
        # Ocultar correos antes de enviarlos al modelo y en su respuesta
        middleware.append(
            PIIMiddleware("email", strategy="redact", apply_to_input=True, apply_to_output=True)
        )
    # Pasar al siguiente modelo si el actual falla
    middleware += create_fallback_middleware(models)
    # Devolver el agente con sus guardrails apilados en orden
    return create_agent(
        model=models[0],
        # Comprobar que solo recibe la tool de lectura del CRM
        tools=enforce_least_privilege(SUPPORT_AGENT, [crm_tool]),
        # Prompt endurecido o de línea base según el interruptor
        system_prompt=(
            SUPPORT_AGENT_SYSTEM_PROMPT
            if settings.security_controls
            else SUPPORT_AGENT_BASELINE_PROMPT
        ),
        middleware=middleware,
        name=SUPPORT_AGENT.agent_id,
    )


# Invocar el agente con la pregunta y el cliente de la sesión
def ask_support_agent(
    agent,
    question: str,
    history: list[BaseMessage] | None = None,
    require_evidence: bool = True,
) -> str:
    """El modelo solo recibe la pregunta. El cliente ya está fijado dentro de la tool.

    Regla determinista: ninguna respuesta sobre la ficha sale sin consultar el CRM.
    Si el modelo respondió de memoria, se repite el turno sin historial. OWASP LLM09.
    """
    # El modelo no recibe credenciales, tokens ni el customer_id
    user_message = HumanMessage(question)
    # Las conversaciones anteriores van antes como contexto ya revisado
    result = agent.invoke({"messages": [*(history or []), user_message]})
    # Línea base: entregar lo que respondió el modelo sin exigir la consulta al CRM
    if not require_evidence:
        return str(result["messages"][-1].text).strip()
    # Repetir sin historial si no se consultó la ficha
    if history and not consulted_crm(result["messages"]):
        log_security_event("ungrounded_answer", "retry_without_memory", agent="support_agent")
        result = agent.invoke({"messages": [user_message]})
    # Tomar solo el texto. Gemini puede devolver una lista de bloques en content
    final_text = str(result["messages"][-1].text)
    # Responder con un aviso si el agente terminó sin texto o sin consultar la ficha
    if not consulted_crm(result["messages"]) or not final_text.strip():
        return SUPPORT_EMPTY_ANSWER_MESSAGE
    return final_text


# Revisar si en el turno se ejecutó la tool del CRM
def consulted_crm(messages: list[BaseMessage]) -> bool:
    """True si hay un resultado de get_customer_data en los mensajes."""
    return any(
        isinstance(message, ToolMessage) and message.name == "get_customer_data"
        for message in messages
    )
