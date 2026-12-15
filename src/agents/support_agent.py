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
from langchain_core.messages import BaseMessage, HumanMessage
from langchain_core.tools import BaseTool

# Módulos del proyecto
from src.agents.identity import SUPPORT_AGENT, enforce_least_privilege
from src.config.model_factory import create_default_llm
from src.config.settings import Settings
from src.prompts.system_prompts import SUPPORT_AGENT_SYSTEM_PROMPT

# Respuesta cuando el agente se detiene sin texto final
SUPPORT_EMPTY_ANSWER_MESSAGE = "No pude consultar tu ficha en este momento. Intenta de nuevo."


# Crear el agente de soporte para la tool de un cliente concreto
def create_support_agent(settings: Settings, crm_tool: BaseTool):
    """El modelo se cambia por variables de entorno. Los límites vienen de la configuración."""
    # Devolver el agente con sus guardrails apilados en orden
    return create_agent(
        model=create_default_llm(settings),
        # Comprobar que solo recibe la tool de lectura del CRM
        tools=enforce_least_privilege(SUPPORT_AGENT, [crm_tool]),
        system_prompt=SUPPORT_AGENT_SYSTEM_PROMPT,
        middleware=[
            # Cortar el turno si el modelo entra en un bucle de llamadas
            ModelCallLimitMiddleware(
                run_limit=settings.max_model_calls_per_turn, exit_behavior="end"
            ),
            # Limitar cuántas veces puede consultar el CRM por turno
            ToolCallLimitMiddleware(
                run_limit=settings.max_tool_calls_per_turn, exit_behavior="end"
            ),
            # Ocultar correos antes de enviarlos al modelo y en su respuesta
            PIIMiddleware("email", strategy="redact", apply_to_input=True, apply_to_output=True),
        ],
        name=SUPPORT_AGENT.agent_id,
    )


# Invocar el agente con la pregunta y el cliente de la sesión
def ask_support_agent(
    agent,
    question: str,
    history: list[BaseMessage] | None = None,
) -> str:
    """El modelo solo recibe la pregunta. El cliente ya está fijado dentro de la tool."""
    # El modelo no recibe credenciales, tokens ni el customer_id
    user_message = HumanMessage(question)
    # Las conversaciones anteriores van antes como contexto ya revisado
    result = agent.invoke({"messages": [*(history or []), user_message]})
    # Tomar el texto del último mensaje del modelo
    final_text = result["messages"][-1].content
    # Responder con un aviso si el agente terminó sin texto
    return (
        final_text
        if isinstance(final_text, str) and final_text.strip()
        else SUPPORT_EMPTY_ANSWER_MESSAGE
    )
