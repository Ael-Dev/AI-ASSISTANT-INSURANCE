"""Fábrica de modelos. El resto del código nunca importa un proveedor concreto.

Orden de uso: el modelo de LLM_PROVIDER, que es Ollama por defecto, y después Gemini si hay llave.
Con GEMINI_FIRST=true el orden se invierte.
Los modelos de Gemini se prueban al iniciar. Si uno falla en una consulta responde el siguiente.
"""

# Librería estándar
import logging
from functools import lru_cache

# Librerías externas
from langchain.agents.middleware import ModelFallbackMiddleware
from langchain.chat_models import init_chat_model
from langchain.embeddings import init_embeddings
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.embeddings import Embeddings
from langchain_core.exceptions import OutputParserException
from langchain_core.language_models import BaseChatModel
from pydantic import BaseModel, ValidationError

# Módulos del proyecto
from src.config.settings import ModelProvider, ModelSettings, Settings
from src.security.trace import add_to_trace

logger = logging.getLogger(__name__)


# Anotar en la traza qué modelo respondió y cuál falló
class ModelTraceCallback(BaseCallbackHandler):
    """Guarda el nombre del modelo y el tipo de error. Nunca el mensaje, que puede traer datos."""

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name

    def on_llm_end(self, response, **kwargs) -> None:
        add_to_trace("models", {"model": self.model_name, "status": "ok"})

    def on_llm_error(self, error, **kwargs) -> None:
        logger.warning("El modelo %s falló: %s", self.model_name, type(error).__name__)
        add_to_trace(
            "models",
            {"model": self.model_name, "status": "error", "error": type(error).__name__},
        )


# Crear un modelo de chat de cualquier proveedor
def create_chat_model(model_settings: ModelSettings, settings: Settings) -> BaseChatModel:
    """Crea un modelo de chat para cualquier proveedor soportado."""
    # Argumentos extra según el proveedor
    extra_arguments: dict = {}

    # Ollama necesita saber donde corre el servidor local
    # Solo Ollama necesita la dirección del servidor
    if model_settings.provider == ModelProvider.OLLAMA:
        # Agregar la dirección del servidor local
        extra_arguments["base_url"] = settings.ollama_base_url
        # Ollama limita la salida con num_predict
        extra_arguments["num_predict"] = settings.llm_max_output_tokens
        # Apagar el razonamiento para que no consuma los tokens de la respuesta
        extra_arguments["reasoning"] = settings.llm_reasoning
    # Los demás proveedores limitan la salida con max_tokens
    else:
        extra_arguments["max_tokens"] = settings.llm_max_output_tokens
    # Gemini recibe su llave desde la configuración y no reintenta, para pasar rápido al siguiente
    if model_settings.provider == ModelProvider.GOOGLE_GENAI:
        extra_arguments["api_key"] = settings.google_api_key.get_secret_value()
        extra_arguments["timeout"] = settings.gemini_timeout_seconds
        extra_arguments["max_retries"] = 1

    # Devolver el modelo ya configurado
    return init_chat_model(
        model_settings.name,
        model_provider=model_settings.provider.value,
        temperature=model_settings.temperature,
        callbacks=[ModelTraceCallback(model_settings.name)],
        **extra_arguments,
    )


# Crear un modelo de embeddings
def create_embedding_model(model_settings: ModelSettings, settings: Settings) -> Embeddings:
    """Crea un modelo de embeddings. Solo algunos proveedores ofrecen embeddings."""
    # Guardar el proveedor para compararlo
    provider = model_settings.provider

    # Caso embeddings locales
    if provider == ModelProvider.OLLAMA:
        # Devolver el modelo de embeddings configurado
        return init_embeddings(
            model_settings.name,
            provider="ollama",
            base_url=settings.ollama_base_url,
        )

    # Caso embeddings de Gemini
    if provider == ModelProvider.GOOGLE_GENAI:
        # Embeddings de Gemini con la llave del entorno
        return init_embeddings(
            model_settings.name,
            provider="google_genai",
            google_api_key=settings.google_api_key.get_secret_value(),
        )

    # OpenRouter expone embeddings con la API compatible de OpenAI
    # Caso embeddings vía OpenRouter
    if provider == ModelProvider.OPENROUTER:
        # Devolver el modelo de embeddings configurado
        return init_embeddings(
            model_settings.name,
            provider="openai",
            base_url=settings.openrouter_base_url,
            api_key=settings.openrouter_api_key,
            check_embedding_ctx_length=False,
        )

    # Error claro si el proveedor no ofrece embeddings
    raise ValueError(
        f"El proveedor '{provider.value}' no ofrece embeddings. "
        "Usa ollama, google_genai u openrouter."
    )


# Probar una sola vez por proceso si un modelo de Gemini responde
@lru_cache
def is_gemini_available(name: str, api_key: str, timeout: float) -> bool:
    """Envía un saludo mínimo. Detecta llave inválida, modelo inexistente, cuota o red caída."""
    try:
        init_chat_model(
            name,
            model_provider=ModelProvider.GOOGLE_GENAI.value,
            api_key=api_key,
            timeout=timeout,
            max_retries=1,
        ).invoke("Responde solo: ok")
        return True
    # Cualquier error significa que no se puede usar. Solo se anota su tipo
    except Exception as error:
        logger.warning("Gemini %s no está disponible: %s", name, type(error).__name__)
        return False


# Elegir los modelos en el orden en que se usarán
def select_models(settings: Settings) -> list[ModelSettings]:
    """El de LLM_PROVIDER y los de Gemini que responden, en el orden que indica GEMINI_FIRST."""
    models: list[ModelSettings] = []
    api_key = settings.google_api_key.get_secret_value()
    # Sin llave no se intenta usar Gemini
    if api_key:
        names = [name.strip() for name in settings.gemini_models.split(",") if name.strip()]
        models = [
            ModelSettings(
                provider=ModelProvider.GOOGLE_GENAI,
                name=name,
                temperature=settings.llm_temperature,
            )
            for name in names
            if is_gemini_available(name, api_key, settings.gemini_timeout_seconds)
        ]
    # No repetir el modelo configurado si ya es uno de Gemini
    models = [model for model in models if model.name != settings.llm.name]
    return [*models, settings.llm] if settings.gemini_first else [settings.llm, *models]


# Crear los modelos en orden de uso
def create_llm_chain(settings: Settings) -> list[BaseChatModel]:
    """El primero es el principal y los demás son su respaldo."""
    return [create_chat_model(model, settings) for model in select_models(settings)]


# Middleware de respaldo para los agentes de create_agent
def create_fallback_middleware(models: list[BaseChatModel]) -> list[ModelFallbackMiddleware]:
    """Lista vacía si solo hay un modelo."""
    return [ModelFallbackMiddleware(*models[1:])] if len(models) > 1 else []


# Modelo con salida validada por Pydantic y respaldo
class StructuredModel:
    """Prueba cada modelo en orden hasta que uno responda.

    No usa with_fallbacks porque lanza el primer error. Si todos fallan y alguno fue un error
    de formato se lanza ese, porque los agentes lo manejan con una abstención.
    """

    def __init__(self, models: list[BaseChatModel], schema: type[BaseModel]) -> None:
        self._models = [model.with_structured_output(schema) for model in models]

    def invoke(self, messages):
        format_error: Exception | None = None
        last_error: Exception | None = None
        for model in self._models:
            try:
                result = model.invoke(messages)
            except Exception as error:
                logger.warning("Falló un modelo: %s", type(error).__name__)
                last_error = error
                if isinstance(error, OutputParserException | ValidationError):
                    format_error = error
                continue
            # Una respuesta vacía también pasa al siguiente
            if result is not None:
                return result
        # Nadie respondió. Sin errores significa que todas las respuestas llegaron vacías
        if last_error is None:
            return None
        raise format_error or last_error


# Atajo para el modelo juez
def create_judge_model(settings: Settings) -> BaseChatModel:
    """Modelo juez para evaluar respuestas, independiente del principal."""
    # Usar la configuración del rol judge
    return create_chat_model(settings.judge, settings)


# Atajo para el modelo de embeddings
def create_default_embeddings(settings: Settings) -> Embeddings:
    """Embeddings usados tanto en la ingesta como en la consulta."""
    # Usar la configuración del rol embedding
    return create_embedding_model(settings.embedding, settings)
