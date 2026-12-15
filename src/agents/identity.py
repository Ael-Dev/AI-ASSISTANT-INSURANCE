"""Identidad y permisos de cada agente. Aplica el principio de mínimo privilegio.

Cada agente tiene un identificador fijo que aparece en el log de auditoría y una lista
cerrada de tools. Al crear un agente se comprueba que no reciba ninguna tool fuera de
su lista. La decisión es determinista: no depende del modelo.

STRIDE: Spoofing y Elevation of privilege. Repudiation gracias al registro por agente.
OWASP LLM: LLM06 Excessive Agency.
OWASP Agentic: ASI02 Tool Misuse, ASI03 Identity and Privilege Abuse, ASI10 Rogue Agents.
MAESTRO: capa 3 Agent Frameworks y capa 7 Agent Ecosystem.
"""

# Librería estándar
from collections.abc import Iterable
from dataclasses import dataclass

# Librerías externas
from langchain_core.tools import BaseTool


# Identidad de un agente
@dataclass(frozen=True)
class AgentIdentity:
    # Identificador que aparece en el log
    agent_id: str
    # Qué hace el agente
    purpose: str
    # Tools que puede usar. Ninguna otra
    allowed_tools: frozenset[str]
    # Indica si puede cambiar datos. Solo con aprobación humana
    can_write: bool = False


# Orquestador: valida, enruta y filtra. No usa tools
ORCHESTRATOR = AgentIdentity("orchestrator", "Controles de seguridad y enrutamiento", frozenset())

# Clasificador de intención: solo elige una opción de una lista cerrada
INTENT_CLASSIFIER = AgentIdentity("intent_classifier", "Clasificar la intención", frozenset())

# Agente de políticas: solo lee los manuales
POLICY_AGENT = AgentIdentity(
    "policy_agent", "Responder con los manuales", frozenset({"search_policy_documents"})
)

# Agente de soporte: solo lee la ficha del cliente que inició sesión
SUPPORT_AGENT = AgentIdentity(
    "support_agent", "Responder con la ficha del cliente", frozenset({"get_customer_data"})
)

# Agente de tickets: única escritura, siempre con aprobación de la persona
TICKET_AGENT = AgentIdentity(
    "ticket_agent", "Preparar tickets para un asesor", frozenset({"create_ticket"}), can_write=True
)


# Comprobar que un agente solo recibe sus tools permitidas
def enforce_least_privilege(identity: AgentIdentity, tools: Iterable[BaseTool]) -> list[BaseTool]:
    """Lanza PermissionError si alguna tool no está en la lista del agente."""
    # Revisar cada tool por su nombre
    tool_list = list(tools)
    for agent_tool in tool_list:
        if agent_tool.name not in identity.allowed_tools:
            raise PermissionError(f"{identity.agent_id} no puede usar la tool {agent_tool.name}")
    # Devolver las tools ya revisadas
    return tool_list
