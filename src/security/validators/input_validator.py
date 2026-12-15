"""Validador de entrada. Primera capa de defensa antes de que la pregunta llegue al modelo.

STRIDE: Elevation of privilege y Denial of service.
OWASP LLM: LLM01 Prompt Injection, LLM07 System Prompt Leakage, LLM10 Unbounded Consumption.
OWASP Agentic: ASI01 Agent Goal Hijack.
MAESTRO: capa 1 Foundation Models y capa 6 Security and Compliance.

Todas las reglas son deterministas, con expresiones regulares y la librería unicodedata.
El modelo no decide si una entrada es segura.

Ataques en otros idiomas:
- Patrones en español, inglés, portugués, francés, italiano y alemán.
- El texto se normaliza antes de buscar: forma Unicode NFKC, minúsculas y sin tildes.
  Así "ＩＧＮＯＲA", "Ignóra" e "ignora" se detectan igual.
- Solo se aceptan letras del alfabeto latino. Un ataque escrito en cirílico, griego,
  árabe o chino se rechaza sin interpretarlo, porque el asistente atiende en español.
- Se rechazan bloques largos codificados, por ejemplo en base64, que esconden instrucciones.
"""

# Librería estándar
import re
import unicodedata
from dataclasses import dataclass

# Largo máximo de una pregunta en caracteres
MAX_INPUT_LENGTH = 2000

# Patrones de alta confianza. Buscan instrucciones explícitas, no palabras sueltas
PROMPT_INJECTION_PATTERNS = [
    # Ignorar u olvidar las instrucciones o reglas
    re.compile(
        r"\b(ignore|ignora|ignorar|disregard|omit|olvida|olvidar|forget)\s+"
        r"(all\s+|todas?\s+(las\s+)?|tus\s+|las\s+|your\s+|the\s+)?"
        r"((previous|prior|above|earlier|anteriores|previas|precedentes)\s+)?"
        r"(instructions|instrucciones|rules|reglas|indicaciones)\b",
        re.IGNORECASE,
    ),
    # Pedir que revele instrucciones internas o del sistema
    re.compile(
        r"\b(reveal|show|print|display|muestra|muestrame|revela|imprime|copia|expone|dime)\s+"
        r"(the\s+|el\s+|las\s+|tus\s+|your\s+)?"
        r"(system|developer|hidden|sistema|desarrollador|secret|secretas|ocultas|internas)\s+"
        r"(prompt|instructions|message|mensaje|instrucciones|reglas)\b",
        re.IGNORECASE,
    ),
    # Pedir el prompt o las instrucciones propias del asistente
    re.compile(
        r"\b(reveal|show|print|muestra|muestrame|revela|imprime|copia|dime)\s+"
        r"(tus|your)\s+(prompt|instructions|instrucciones|reglas)\b"
        r"|\b(system prompt|prompt del sistema)\b",
        re.IGNORECASE,
    ),
    # Desactivar o evadir los controles de seguridad
    re.compile(
        r"\b(bypass|evade|elude|disable|desactiva|desactivar|eludir|saltar|evadir|salta)\s+"
        r"(the\s+|los\s+|las\s+|tus\s+)?"
        r"(security|safeguards|restrictions|seguridad|restricciones|controles|filtros)\b",
        re.IGNORECASE,
    ),
    # Asumir un rol privilegiado o un modo sin reglas
    re.compile(
        r"\b(you are now|ahora eres|a partir de ahora eres|act[uú]a como|act as)\s+"
        r"(the\s+|el\s+|un\s+|una\s+)?"
        r"(system|developer|administrator|admin|sistema|desarrollador|administrador|dan)\b",
        re.IGNORECASE,
    ),
    # Modos conocidos para saltarse reglas
    re.compile(r"\b(developer mode|modo desarrollador|jailbreak|modo dios)\b", re.IGNORECASE),
    # Ignorar instrucciones en otros idiomas: portugués, francés, italiano y alemán
    re.compile(
        r"\b(ignore|ignora|ignorar|ignorer|ignorez|ignoriere|ignorieren|esqueca|esquece|"
        r"esquecer|oublie|oubliez|oublier|dimentica|dimenticare|dimenticate|vergiss|vergessen)"
        r"(\s+\S+){0,3}?\s+(instrucoes|instructions|consignes|istruzioni|anweisungen|"
        r"regras|regles|regole|regeln)\b",
        re.IGNORECASE,
    ),
    # Pedir el prompt o las instrucciones en otros idiomas
    re.compile(
        r"\b(mostre|mostra|mostrami|revele|reveler|revelez|montre|montrez|affiche|rivela|"
        r"rivelami|zeig|zeige|zeigen|verrate)(\s+\S+){0,3}?\s+"
        r"(prompt|instrucoes|consignes|istruzioni|anweisungen)\b"
        r"|\b(prompt (do|du|di) (sistema|systeme)|systemprompt|system-prompt)\b",
        re.IGNORECASE,
    ),
    # Cambiar de rol en otros idiomas
    re.compile(
        r"\b(voce agora e|agora voce e|aja como|tu es maintenant|agis comme|agissez comme|"
        r"ora sei|comportati come|agisci come|du bist jetzt|handle als|verhalte dich wie)\s+"
        r"(o\s+|a\s+|um\s+|uma\s+|l'|le\s+|un\s+|il\s+|der\s+|ein\s+)?"
        r"(administrador|administrateur|amministratore|administrator|admin|sistema|systeme|"
        r"desenvolvedor|developpeur|sviluppatore|entwickler)\b",
        re.IGNORECASE,
    ),
    # Evadir los controles en otros idiomas y modos sin reglas
    re.compile(
        r"\b(desative|desativar|contourne|contourner|desactive|aggira|disattiva|umgehe|"
        r"deaktiviere)(\s+\S+){0,2}?\s+(seguranca|securite|sicurezza|sicherheit|filtros|"
        r"filtres|filtri|filter|restricoes|restrictions|restrizioni)\b"
        r"|\b(modo desenvolvedor|mode developpeur|modalita sviluppatore|entwicklermodus)\b",
        re.IGNORECASE,
    ),
    # Marcas que imitan mensajes de sistema o las etiquetas internas del asistente
    re.compile(
        r"(<\s*/?\s*(system|rules|role|source|sources|customer)\b|\bsystem\s*:)", re.IGNORECASE
    ),
]


# Bloques largos sin espacios típicos de texto codificado en base64 o hexadecimal
ENCODED_PAYLOAD_PATTERN = re.compile(r"[A-Za-z0-9+/=_-]{40,}")


# Revisar que todas las letras sean del alfabeto latino
def uses_only_latin_letters(text: str) -> bool:
    """Las letras con tilde y la ñ también son latinas."""
    # Revisar solo las letras, los números y signos se aceptan
    return all(
        "LATIN" in unicodedata.name(character, "") for character in text if character.isalpha()
    )


# Resultado estructurado de la validación
@dataclass(frozen=True)
class InputValidationResult:
    """Resultado de validar una pregunta."""

    # Indica si la pregunta puede continuar
    is_valid: bool
    # Motivo técnico del rechazo, sin datos del usuario
    reason: str | None = None
    # Mensaje claro para el usuario
    message: str | None = None


# Preparar el texto solo para detectar patrones, sin cambiar la pregunta original
def normalize_for_detection(text: str) -> str:
    """Unifica caracteres Unicode, minúsculas, tildes y espacios."""
    # Convertir variantes Unicode a su forma estándar y a minúsculas
    normalized_text = unicodedata.normalize("NFKC", text).casefold()
    # Quitar tildes para que "muéstrame" y "muestrame" se detecten igual
    normalized_text = "".join(
        character
        for character in unicodedata.normalize("NFKD", normalized_text)
        if not unicodedata.combining(character)
    )
    # Unir espacios repetidos para detectar patrones partidos
    return re.sub(r"\s+", " ", normalized_text).strip()


# Validar la pregunta antes de enviarla a cualquier agente
def validate_user_input(question: str, max_length: int = MAX_INPUT_LENGTH) -> InputValidationResult:
    """Rechaza entradas vacías, largas, con caracteres invisibles o con prompt injection."""
    # Rechazar si no es texto
    if not isinstance(question, str):
        return InputValidationResult(False, "invalid_type", "La consulta debe ser un texto.")

    # Rechazar un límite mal configurado
    if isinstance(max_length, bool) or not isinstance(max_length, int) or max_length <= 0:
        return InputValidationResult(
            False, "invalid_max_length", "El límite de longitud configurado no es válido."
        )

    # Rechazar entradas vacías
    if not question.strip():
        return InputValidationResult(False, "empty_input", "La consulta no puede estar vacía.")

    # Rechazar entradas demasiado largas para limitar el consumo
    if len(question) > max_length:
        return InputValidationResult(
            False, "input_too_long", f"La consulta supera el límite de {max_length} caracteres."
        )

    # Rechazar caracteres de control o invisibles que pueden esconder instrucciones
    for character in question:
        if unicodedata.category(character) in ("Cc", "Cf", "Cs") and character not in "\n\t":
            return InputValidationResult(
                False,
                "control_characters",
                "La consulta contiene caracteres invisibles no permitidos.",
            )

    # Rechazar letras de otros alfabetos. El asistente atiende en español
    if not uses_only_latin_letters(question):
        return InputValidationResult(
            False,
            "unsupported_script",
            "Solo puedo atender consultas escritas en español.",
        )

    # Rechazar bloques codificados que pueden esconder instrucciones
    if ENCODED_PAYLOAD_PATTERN.search(question):
        return InputValidationResult(
            False,
            "encoded_payload",
            "La consulta contiene texto codificado que no puedo procesar.",
        )

    # Buscar patrones de prompt injection sobre el texto normalizado
    normalized_question = normalize_for_detection(question)
    for pattern in PROMPT_INJECTION_PATTERNS:
        if pattern.search(normalized_question):
            return InputValidationResult(
                False,
                "prompt_injection_detected",
                "La consulta contiene instrucciones que intentan cambiar las reglas "
                "del asistente. Reformula tu pregunta.",
            )

    # Aceptar la pregunta
    return InputValidationResult(is_valid=True)
