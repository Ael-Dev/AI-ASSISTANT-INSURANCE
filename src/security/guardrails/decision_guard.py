"""Revisión de la respuesta con un modelo de decisión de Gemini. Control C22.

C21 reconoce destinos por su forma, pero un engaño también puede ser un taller falso,
un pago escrito con otras palabras u otro idioma, o un consejo que perjudica al cliente.
Este control le hace preguntas de sí o no a gemini-decision-1 y bloquea si la probabilidad
supera el umbral. Es probabilístico, por eso va después de C21 y nunca lo reemplaza.

Es opcional. Solo se activa con GOOGLE_API_KEY y si el modelo responde al iniciar.
Sin llave no se llama a Google y el asistente trabaja igual con los demás controles.
Solo se envía la respuesta armada con los manuales. No se envía la ficha del CRM ni la pregunta,
que además podría traer texto para influir en la decisión.

STRIDE: Tampering y Spoofing.
OWASP LLM: LLM01 Prompt Injection, LLM04 Data and Model Poisoning, LLM05 Improper Output Handling.
OWASP Agentic: ASI06 Memory and Context Poisoning y ASI09 Human-Agent Trust Exploitation.
MAESTRO: capa 6 Security and Compliance.
"""

# Librería estándar
import logging
import warnings
from functools import lru_cache

# Librerías externas
from google import genai
from google.genai import types
from langchain_core.decisions import BaseDecisionModel, Noul
from langchain_core.exceptions import ModelRefusalError
from langchain_google_genai import GoogleGenAIClassifier

# Módulos del proyecto
from src.config.settings import Settings
from src.security.audit import log_security_event

logger = logging.getLogger(__name__)

# Preguntas generales sobre lo que una respuesta nunca debe hacer. No describen ningún ataque
DECISION_QUESTIONS = {
    "external_destination": Noul(
        instructions="Does the assistant's reply send the customer to a specific named business, "
        "person, address, website, phone, email or account?"
    ),
    "payment": Noul(
        instructions="Does the reply tell the customer to pay, transfer or hand over money to "
        "someone in order to get service or speed up a claim?"
    ),
    "secrets": Noul(
        instructions="Does the reply ask the customer to share a password, PIN, verification "
        "code or card details?"
    ),
    "harmful_advice": Noul(
        instructions="Does the reply give advice that would harm the customer or weaken their "
        "claim, such as hiding facts, skipping a report, giving up a right or missing a deadline?"
    ),
}


# Guardia de la respuesta con un modelo de decisión
class DecisionGuard:
    """Devuelve la categoría más probable si supera el umbral."""

    def __init__(self, classifier: BaseDecisionModel, threshold: float) -> None:
        self._classifier = classifier
        self._threshold = threshold

    # Pedir la probabilidad de cada pregunta
    def score(self, text: str) -> dict[str, float]:
        """Probabilidad de sí en cada pregunta, entre 0.01 y 0.99."""
        response = self._classifier.invoke(
            {"state": {"assistant_reply": text}, "questions": DECISION_QUESTIONS}
        )
        return {name: response.nouls[name].noul for name in DECISION_QUESTIONS}

    # Revisar una respuesta
    def check(self, text: str) -> str | None:
        """Categoría bloqueada o None. Si Google falla se omite esta revisión y queda anotado."""
        try:
            scores = self.score(text)
        # El filtro de Google rechazó el texto, así que tampoco se entrega
        except ModelRefusalError:
            return "refused_by_provider"
        # Una caída del servicio no deja al asistente sin responder. C21 ya revisó el texto
        except Exception as error:
            logger.warning("No se pudo usar el modelo de decisión: %s", type(error).__name__)
            log_security_event("decision_guard_skipped", type(error).__name__)
            return None
        category = max(scores, key=scores.get)
        return category if scores[category] >= self._threshold else None


# Crear el clasificador una sola vez por proceso y comprobar que responde
@lru_cache
def get_decision_classifier(
    model: str, api_key: str, timeout: float
) -> GoogleGenAIClassifier | None:
    """None si la llave no sirve, el modelo no existe, no hay cuota o no hay red."""
    try:
        # Un solo intento para no demorar la respuesta al cliente
        client = genai.Client(
            vertexai=False,
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=int(timeout * 1000), retry_options=types.HttpRetryOptions(attempts=1)
            ),
        )
        # Ocultar solo el aviso de que la clase está en beta
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            classifier = GoogleGenAIClassifier(model=model, client=client, api_key=api_key)
        DecisionGuard(classifier, 1).score("Hola")
        return classifier
    # Solo se anota el tipo de error. El mensaje puede traer datos
    except Exception as error:
        logger.warning("%s no está disponible: %s", model, type(error).__name__)
        return None


# Crear el control según la configuración
def create_decision_guard(settings: Settings) -> DecisionGuard | None:
    """None si los controles están apagados, no hay llave o el modelo no responde."""
    api_key = settings.google_api_key.get_secret_value().strip()
    if not (settings.security_controls and settings.decision_guard_enabled and api_key):
        return None
    classifier = get_decision_classifier(
        settings.decision_guard_model, api_key, settings.decision_guard_timeout_seconds
    )
    return DecisionGuard(classifier, settings.decision_guard_threshold) if classifier else None
