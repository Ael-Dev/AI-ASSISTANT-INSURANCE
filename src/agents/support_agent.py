"""Agente de soporte: consulta el CRM del cliente de la sesión de forma obligatoria y responde.

Es un grafo de LangGraph con dos pasos fijos. El modelo no decide a qué cliente consultar:
el customer_id siempre es el de la sesión (control C2 de crm_tool).
"""

# Librería estándar
from typing import TypedDict

# Librerías externas
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.graph import END, START, StateGraph

# Módulos del proyecto
from src.prompts.system_prompts import SUPPORT_AGENT_SYSTEM_PROMPT
from src.schemas.query import AssistantAnswer

# Fuente que se muestra cuando la respuesta se basó en la ficha del cliente
CRM_SOURCE_LABEL = "CRM Apex Shield | Ficha del cliente"

# Mensaje cuando el modelo falla o devuelve vacío
SUPPORT_FAILED_MESSAGE = "No pude consultar tus datos en este momento. Intenta de nuevo."


# Datos que viajan entre los pasos del grafo
class SupportState(TypedDict, total=False):
    # Pregunta del usuario
    question: str
    # Historial reciente de la sesión
    history: list[BaseMessage]
    # Resultado de crm_tool con su artefacto de estado
    crm_message: ToolMessage
    # Texto final de la respuesta
    answer: str


# Sacar solo el texto de la respuesta del modelo
def extract_text(response) -> str:
    """Algunos proveedores devuelven una lista de bloques en lugar de un texto."""
    content = response.content
    # Caso texto simple
    if isinstance(content, str):
        return content
    # Caso lista de bloques: unir solo los bloques de texto
    return "".join(
        block.get("text", "") if isinstance(block, dict) else str(block) for block in content
    )


# Crear el grafo: consultar el CRM y responder
def create_support_agent(model: BaseChatModel, crm_tool: BaseTool, session_customer_id: str):
    """crm_tool ya viene atada al cliente de la sesión. Se crea un agente por sesión."""

    # Llamada a la tool armada por el sistema, nunca por el modelo
    forced_call = {
        "name": crm_tool.name,
        "args": {"customer_id": session_customer_id},
        "id": "forced_crm_lookup",
    }

    # Paso 1: consultar siempre el CRM del cliente de la sesión
    def fetch_customer_data(state: SupportState) -> dict:
        return {"crm_message": crm_tool.invoke({**forced_call, "type": "tool_call"})}

    # Paso 2: responder con los datos recibidos como resultado de tool
    def generate_answer(state: SupportState) -> dict:
        # Reglas, historial, pregunta, llamada a la tool y resultado [CONTEXT] separados
        messages = [
            SystemMessage(SUPPORT_AGENT_SYSTEM_PROMPT),
            *state.get("history", []),
            HumanMessage(state["question"]),
            AIMessage(content="", tool_calls=[forced_call]),
            state["crm_message"],
        ]
        # Pedir la respuesta al modelo y avisar si falla
        try:
            text = extract_text(model.invoke(messages)).strip()
        except Exception:  # noqa: BLE001 - cualquier fallo del proveedor se informa igual
            return {"answer": SUPPORT_FAILED_MESSAGE}
        return {"answer": text or SUPPORT_FAILED_MESSAGE}

    # Unir los pasos en orden fijo
    graph = StateGraph(SupportState)
    graph.add_node("fetch_customer_data", fetch_customer_data)
    graph.add_node("generate_answer", generate_answer)
    graph.add_edge(START, "fetch_customer_data")
    graph.add_edge("fetch_customer_data", "generate_answer")
    graph.add_edge("generate_answer", END)

    # Devolver el grafo compilado
    return graph.compile()


# Invocar el grafo y devolver la respuesta con su fuente
def ask_support_agent(
    agent, question: str, session_id: str, history: list[BaseMessage] | None = None
) -> AssistantAnswer:
    """La fuente solo se muestra si el CRM respondió con datos del cliente."""
    # Ejecutar los dos pasos
    state = agent.invoke({"question": question, "history": history or []})
    # El artefacto dice si la consulta fue ok, denied o not_found
    status = (state["crm_message"].artifact or {}).get("status")
    # Devolver la respuesta con la fuente solo si hubo datos
    return AssistantAnswer(
        session_id=session_id,
        answer=state["answer"],
        sources=[CRM_SOURCE_LABEL] if status == "ok" else [],
    )
