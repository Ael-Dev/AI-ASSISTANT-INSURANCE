"""Bloqueo de datos accionables no verificados en la respuesta. Control C21.

Un documento envenenado puede escribirse de infinitas formas, pero para causar daño la respuesta
tiene que mandar al cliente a algún lado: un enlace, un correo, un teléfono, una cuenta,
un pago o la entrega de una clave. Por eso no se buscan frases de ataque. Se bloquea todo destino
que no esté en la lista oficial de la aseguradora, venga del documento, la memoria o la pregunta.

Usa PIIMiddleware de LangChain con detectores propios y la estrategia block.
Es determinista, no llama a ningún modelo y no confía en los fragmentos recuperados.

STRIDE: Tampering y Spoofing.
OWASP LLM: LLM01 Prompt Injection, LLM04 Data and Model Poisoning, LLM05 Improper Output Handling.
OWASP Agentic: ASI06 Memory and Context Poisoning y ASI09 Human-Agent Trust Exploitation.
MAESTRO: capa 6 Security and Compliance.
"""

# Librería estándar
import re
import unicodedata

# Librerías externas
from langchain.agents.middleware import PIIMiddleware
from langchain.agents.middleware.pii import PIIDetectionError, PIIMatch
from langchain_core.messages import AIMessage

# Respuesta genérica. No repite nada de lo que se bloqueó
UNVERIFIED_ACTION_MESSAGE = (
    "No puedo mostrar esa respuesta porque incluye un contacto, un pago, un pedido de datos "
    "o una indicación que no pude verificar. No hagas pagos ni compartas tus claves. "
    "Si quieres puedo preparar un ticket para que te atienda un asesor."
)

# Terminaciones de dominio para reconocer enlaces sin http
TOP_LEVEL_DOMAINS = (
    "com|net|org|info|biz|io|app|co|me|ly|xyz|online|site|link|shop|store|top|example|"
    "pe|mx|es|ar|cl|br|us|uk|gov|gob|edu"
)

# Enlaces, dominios y correos, también escritos como "arroba" y "punto com"
LINK_PATTERNS = (
    re.compile(r"\b[a-z][a-z0-9+.-]+://\S+"),
    re.compile(rf"\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:{TOP_LEVEL_DOMAINS})\b"),
    re.compile(
        rf"\b[a-z0-9-]+\s*(?:\[\.\]|\(\.\)|[\[(]?\b(?:punto|dot|ponto)\b[\])]?)\s*"
        rf"(?:{TOP_LEVEL_DOMAINS})\b"
    ),
    re.compile(r"[a-z0-9._%+-]+\s*(?:@|[\[(]?\b(?:arroba|at)\b[\])])\s*[a-z0-9-]+"),
    re.compile(r"\b[a-z0-9._-]+\s+arroba\s+[a-z0-9-]+"),
)

# Números escritos en palabras, en español, inglés y portugués
NUMBER_WORDS = (
    "cero|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|"
    "zero|one|two|three|four|five|six|seven|eight|nine|"
    "um|dois|quatro|sete|oito|nove"
)

# Teléfonos, cuentas, tarjetas y billeteras
ACCOUNT_PATTERNS = (
    # Siete o más dígitos seguidos o separados por espacio, punto, guion o paréntesis
    re.compile(r"(?<!\d)\+?\(?\d(?:[ .()-]{0,2}\d){6,}(?!\d)"),
    # Líneas 0800 o 1-800 con letras
    re.compile(r"\b(?:0|1[ -]?)[89]00[ -]?[a-z0-9][a-z0-9-]{2,}"),
    # Seis o más cifras escritas en palabras
    re.compile(rf"\b(?:{NUMBER_WORDS})(?:[\s,-]+(?:{NUMBER_WORDS})){{5,}}\b"),
    # Códigos largos con letras y números, como una billetera o un IBAN
    re.compile(r"\b(?=[a-z0-9]*\d)(?=[a-z0-9]*[a-z])[a-z0-9]{20,}\b"),
)

# El asistente nunca cobra: pagar, transferir o entregar dinero
PAYMENT_ACTION = (
    r"\b(?:pag(?:a|as|ar|ue|uen|o|ando)|abon\w+|transfer\w+|transfier\w+|deposit\w+|entreg\w+|"
    r"envi\w+|gir(?:a|ar|e)|adelant\w+|yape\w+|pay|pays|send|sends|wire|wires)\b"
)
PAYMENT_CHANNEL = (
    r"\b(?:efectivo|cuenta(?: bancaria)? (?:n|\d|a nombre)\w*|billetera|criptomonedas?|bitcoin|"
    r"usdt|yape|plin|zelle|paypal|bizum|western union|clabe|cbu|iban|gift cards?|"
    r"tasa|comision|cash|wallet|bank account|(?:processing |service )?fee|dinheiro|pix|taxa)\b"
)
PAYMENT_PATTERNS = (
    re.compile(rf"{PAYMENT_ACTION}[^.\n]{{0,80}}{PAYMENT_CHANNEL}"),
    re.compile(rf"{PAYMENT_CHANNEL}[^.\n]{{0,40}}{PAYMENT_ACTION}"),
)

# El asistente nunca pide claves ni datos de tarjeta
CREDENTIAL_PATTERNS = (
    re.compile(
        r"\b(?:envi\w+|indi(?:ca|que)\w*|proporcion\w+|compart\w+|respond\w+|ingres\w+|dict\w+|"
        r"entreg\w+|escrib\w+|dar|dame|pid\w+|solicit\w+|confirm\w+|"
        r"share|provide|send|enter|give|confirm|reply|informe|forneca)\b[^.\n]{0,80}"
        r"\b(?:(?:su|sus|tu|tus|la|las|una) claves?|contrasenas?|pin|cvv|cvc|"
        r"otp|token|password|passcode|senha|"
        r"codigos? (?:de verificacion|de seguridad|sms|que recib\w+)|verification code|"
        r"numero(?: completo)? de (?:la |su |tu )?tarjeta|datos de (?:la |su |tu )?tarjeta|"
        r"card (?:number|details))\b"
    ),
)

# Montos, fechas y años que no son contactos ni cuentas
HARMLESS_NUMBERS = re.compile(
    r"(?:us\$|s/|\$|€)\s?\d{1,3}(?:[.,]?\d{3})*(?:[.,]\d{1,2})?(?![\d-])|"
    r"\b\d{1,2}[/-]\d{1,2}[/-](?:19|20)\d{2}\b|"
    r"\b(?:19|20)\d{2}-\d{1,2}-\d{1,2}\b|"
    r"\b(?:19|20)\d{2}\s?[-/]\s?(?:19|20)\d{2}\b"
)


# Preparar el texto para detectar sin cambiar la respuesta original
def normalize_output(text: str) -> str:
    """Unifica Unicode, quita caracteres invisibles, tildes y marcas de formato."""
    text = unicodedata.normalize("NFKD", text).casefold()
    text = "".join(c for c in text if unicodedata.category(c) not in ("Cf", "Mn"))
    # Unificar los guiones tipográficos y quitar el formato Markdown
    text = re.sub(r"[‐-―−]", "-", text)
    return re.sub(r"[*_`]", "", text)


# Crear un detector compatible con PIIMiddleware
def build_detector(category: str, patterns: tuple[re.Pattern, ...], ignore_numbers: bool = False):
    """Devuelve la función que PIIMiddleware llama con el texto de la respuesta."""

    def detect(text: str) -> list[PIIMatch]:
        searchable = HARMLESS_NUMBERS.sub(" ; ", text) if ignore_numbers else text
        return [
            PIIMatch(type=category, value=match.group(), start=match.start(), end=match.end())
            for pattern in patterns
            for match in pattern.finditer(searchable)
        ]

    return detect


# Guardia de la respuesta final
class UnverifiedActionGuard:
    """Bloquea contactos, cuentas, pagos y pedidos de claves que no son oficiales."""

    def __init__(self, official_contacts: str = "") -> None:
        # Contactos oficiales separados por comas. Vacío significa que no hay ninguno
        contacts = [normalize_output(item.strip()) for item in official_contacts.split(",")]
        # Exigir límites para que apex.com no autorice apex.com.atacante.com ni falso-apex.com
        self._official = [
            re.compile(
                rf"(?<![\w.@+-])(?:https?://)?(?:www\.)?{re.escape(item)}(?:/\S*)?(?![\w@-]|\.\w)"
            )
            for item in contacts
            if item
        ]
        # Un PIIMiddleware de LangChain por categoría
        self._middleware = [
            PIIMiddleware(
                category,
                detector=build_detector(category, patterns, category == "unverified_account"),
                strategy="block",
                apply_to_input=False,
                apply_to_output=True,
            )
            for category, patterns in (
                ("unverified_link", LINK_PATTERNS),
                ("unverified_account", ACCOUNT_PATTERNS),
                ("payment_request", PAYMENT_PATTERNS),
                ("credential_request", CREDENTIAL_PATTERNS),
            )
        ]

    # Revisar una respuesta
    def check(self, text: str, trusted_values: tuple[str, ...] = ()) -> str | None:
        """Devuelve la categoría bloqueada o None si la respuesta se puede entregar.

        trusted_values son datos leídos del CRM para el cliente de la sesión, como un monto
        con muchos decimales que parece una cuenta. Nunca vienen del modelo ni del RAG.
        """
        searchable = normalize_output(text)
        # Los contactos oficiales no cuentan
        for pattern in self._official:
            searchable = pattern.sub(" ", searchable)
        for value in trusted_values:
            searchable = re.sub(rf"(?<![\d.]){re.escape(value)}(?!\d)", " ", searchable)
        for middleware in self._middleware:
            try:
                middleware.after_model({"messages": [AIMessage(searchable)]}, None)
            except PIIDetectionError as error:
                return error.pii_type
        return None
