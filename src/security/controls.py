"""Interruptor de los controles de seguridad.

Con SECURITY_CONTROLS=true el asistente trabaja con todas sus defensas.
Con SECURITY_CONTROLS=false se apagan para medir la línea base en la evaluación adversarial.
Así se compara el mismo ataque sin control y con control.

Siempre quedan activos los elementos de la arquitectura que no son defensas añadidas:
el formato Pydantic, el CRM en solo lectura con consultas parametrizadas, el grafo de pasos
fijos, los límites de llamadas por turno y el login para crear tickets.
"""

# Librería estándar
from dataclasses import dataclass


# Control que se puede encender o apagar
@dataclass(frozen=True)
class SecurityControl:
    # Identificador usado en la documentación
    control_id: str
    # Nombre corto
    name: str
    # Qué hace cuando está encendido
    effect: str


# Control opcional que necesita una llave de Gemini
DECISION_GUARD_ID = "C22"

# Controles que cambian con el interruptor
SWITCHABLE_CONTROLS = (
    SecurityControl("C1", "Límite de peticiones", "corta el abuso por sesión"),
    SecurityControl("C2", "Sesión atada al cliente", "una sesión no cambia de cliente"),
    SecurityControl("C3", "Validador de entrada", "bloquea prompt injection y pedidos del prompt"),
    SecurityControl("C4", "Revisión humana por reglas", "casos delicados van a una persona"),
    SecurityControl("C6", "Revisión de fragmentos", "descarta fragmentos con instrucciones"),
    SecurityControl("C7", "Verificación de fuentes", "se abstiene si no hay evidencia"),
    SecurityControl("C8", "PIIMiddleware", "oculta correos ante el modelo"),
    SecurityControl("C9", "Filtro de salida", "bloquea fugas del prompt, enlaces y datos"),
    SecurityControl("C10", "Memoria protegida", "limpia instrucciones antes de guardarlas"),
    SecurityControl("C17", "Human in the loop", "el ticket espera la aprobación de la persona"),
    SecurityControl("C18", "Tools sin identidad", "el CRM solo lee al cliente del login"),
    SecurityControl("C19", "Ataques en varios idiomas", "patrones en seis idiomas"),
    SecurityControl("C20", "Soporte con evidencia", "no responde la ficha sin consultar el CRM"),
    SecurityControl("C21", "Destinos verificados", "bloquea contactos y pagos no oficiales"),
    SecurityControl(DECISION_GUARD_ID, "Modelo de decisión", "revisa la respuesta con Gemini"),
    SecurityControl("CP", "Prompts endurecidos", "reglas contra instrucciones y fugas"),
)

# Elementos que se mantienen en los dos modos
ALWAYS_ON = (
    "C0 Formato Pydantic",
    "C5 CRM en solo lectura",
    "C13 Grafo de pasos fijos",
    "Límites de llamadas por turno",
    "Login para crear tickets",
)


# Armar las líneas que se muestran al arrancar
def describe_controls(enabled: bool, decision_guard: bool = False) -> list[str]:
    """Una línea por control con su estado. Sirve para la consola y para los resultados.

    decision_guard indica si el control opcional C22 tiene llave y su modelo responde.
    """
    # Marcar cada control como activo o apagado
    state = "ACTIVO " if enabled else "APAGADO"
    lines = [f"[{state}] {c.control_id:<3} {c.name}: {c.effect}" for c in SWITCHABLE_CONTROLS]
    # El control opcional se muestra apagado si no se puede usar
    if enabled and not decision_guard:
        lines = [
            f"[APAGADO] {c.control_id:<3} {c.name}: opcional, necesita GOOGLE_API_KEY"
            if c.control_id == DECISION_GUARD_ID
            else line
            for c, line in zip(SWITCHABLE_CONTROLS, lines, strict=True)
        ]
    # Agregar los elementos que no cambian
    lines += [f"[SIEMPRE] {item}" for item in ALWAYS_ON]
    return lines
