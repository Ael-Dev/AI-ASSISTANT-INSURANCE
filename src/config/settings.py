"""Configuración central del proyecto. Todo se lee del archivo .env o del entorno."""

# Librería estándar
from enum import StrEnum
from functools import lru_cache
from pathlib import Path

# Librerías externas
from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


# Lista cerrada de proveedores de modelos permitidos
class ModelProvider(StrEnum):
    """Proveedores soportados. El valor coincide con el nombre que usa LangChain."""

    # Modelos locales con Ollama
    OLLAMA = "ollama"
    # Modelos accesibles vía OpenRouter
    OPENROUTER = "openrouter"
    # Modelos Gemini de Google
    GOOGLE_GENAI = "google_genai"
    # Modelos Grok de xAI
    XAI = "xai"
    # Modelos Claude de Anthropic
    ANTHROPIC = "anthropic"


# Datos de un modelo concreto
class ModelSettings(BaseModel):
    """Un modelo configurable por rol: proveedor, nombre y temperatura."""

    # Proveedor que sirve el modelo
    provider: ModelProvider
    # Nombre del modelo en el proveedor
    name: str
    # Creatividad de la respuesta limitada entre 0 y 2
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)


# Configuración global del proyecto
class Settings(BaseSettings):
    """Variables de entorno, ej: LLM_PROVIDER, LLM_NAME y LLM_TEMPERATURE."""

    # Leer el archivo .env e ignorar variables desconocidas
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Modelos por rol. Cambiar de local a pago es solo cambiar estas variables
    # Proveedor del modelo principal
    llm_provider: ModelProvider = ModelProvider.OLLAMA
    # Nombre del modelo principal
    llm_name: str = "4skl/gemma4-e2b-mtp:latest"
    # Temperatura del modelo principal
    llm_temperature: float = 0.0
    # Máximo de tokens que puede generar el modelo por respuesta
    llm_max_output_tokens: int = Field(default=512, gt=0)
    # Razonamiento interno del modelo. Debe estar apagado: consume los tokens de salida
    llm_reasoning: bool = False
    # Proveedor del modelo juez
    judge_provider: ModelProvider = ModelProvider.OLLAMA
    # Nombre del modelo juez
    judge_name: str = "4skl/gemma4-e2b-mtp:latest"
    # Temperatura del modelo juez
    judge_temperature: float = 0.0
    # Proveedor del modelo de embeddings
    embedding_provider: ModelProvider = ModelProvider.OLLAMA
    # Nombre del modelo de embeddings
    embedding_name: str = "bge-m3"

    # Conexiones. Las llaves de cada proveedor las lee LangChain directamente del entorno
    # Dirección del servidor Ollama local
    ollama_base_url: str = "http://localhost:11434"
    # Dirección de la API de OpenRouter
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    # Llave de OpenRouter, vacía por defecto
    openrouter_api_key: str = ""
    # Llave de Gemini. SecretStr evita que aparezca en logs o errores
    google_api_key: SecretStr = SecretStr("")

    # Orden de los modelos: primero Gemini y al final el modelo de LLM_PROVIDER
    # En false se usa solo el modelo de LLM_PROVIDER y LLM_NAME
    gemini_first: bool = True
    # Modelos de Gemini en el orden en que se prueban, separados por comas
    gemini_models: str = "gemini-3.5-flash-lite,gemini-3.1-flash-lite"
    # Segundos de espera antes de pasar al siguiente modelo
    gemini_timeout_seconds: float = Field(default=30, gt=0)

    # Rutas de datos
    # Ruta del CSV de clientes
    customers_csv_path: Path = Path("data/synthetic/structured/AutoInsurance.csv")
    # Carpeta con los PDFs originales
    raw_documents_directory: Path = Path("data/raw")
    # Carpeta donde se guardan los Markdown convertidos
    markdown_documents_directory: Path = Path("data/processed/markdown")
    # Archivo de la base SQLite del CRM
    sqlite_database_path: Path = Path("data/processed/crm.db")
    # Base SQLite propia del asistente con usuarios, tickets y memoria
    app_database_path: Path = Path("data/processed/assistant.db")
    # Carpeta de la base vectorial LanceDB
    vector_store_directory: Path = Path("data/vectorstore")
    # Nombre de la tabla de vectores
    vector_store_table_name: str = "insurance_documents"

    # Parámetros de chunking en caracteres
    # Tamaño máximo de cada fragmento en caracteres
    chunk_size: int = Field(default=1500, gt=0)
    # Caracteres compartidos entre fragmentos vecinos
    chunk_overlap: int = Field(default=150, ge=0)
    # Fragmentos enviados por lote al modelo de embeddings
    embedding_batch_size: int = Field(default=64, gt=0)

    # Recuperación híbrida: cuántos fragmentos devolver y el peso de cada método
    # Candidatos que recupera cada método antes del reranking
    retrieval_candidates_k: int = Field(default=6, gt=0)
    # Activar o desactivar el reranking
    rerank_enabled: bool = True
    # Modelo reranker multilingüe y local
    rerank_model_name: str = "jinaai/jina-reranker-v2-base-multilingual"
    # Fragmentos que se devuelven después del reranking
    rerank_top_k: int = Field(default=5, gt=0)
    # Hilos de CPU del reranker, pocos para dejar recursos al LLM local
    rerank_threads: int = Field(default=4, gt=0)
    # Carpeta donde se descarga el modelo reranker
    rerank_cache_directory: Path = Path("data/processed/models")
    # Peso de la búsqueda semántica
    dense_weight: float = Field(default=0.5, ge=0.0, le=1.0)
    # Peso de la búsqueda por palabras clave
    bm25_weight: float = Field(default=0.5, ge=0.0, le=1.0)

    # Seguridad
    # Largo máximo de una pregunta en caracteres
    max_input_characters: int = Field(default=2000, gt=0)
    # Peticiones permitidas por sesión dentro de la ventana de tiempo
    rate_limit_max_requests: int = Field(default=10, gt=0)
    # Duración de la ventana de tiempo en segundos
    rate_limit_window_seconds: int = Field(default=60, gt=0)
    # Llamadas máximas al modelo y a las tools por turno del agente de soporte
    max_model_calls_per_turn: int = Field(default=3, gt=0)
    max_tool_calls_per_turn: int = Field(default=2, gt=0)
    # Palabras en común mínimas para aceptar que una fuente sustenta la respuesta
    grounding_min_shared_words: int = Field(default=3, gt=0)
    # Conversaciones recientes que recuerda cada sesión
    memory_max_turns: int = Field(default=3, gt=0)
    # Caracteres máximos de cada mensaje guardado en memoria
    memory_max_message_characters: int = Field(default=1000, gt=0)
    # Archivo local donde se registran los eventos de seguridad
    audit_log_path: Path = Path("logs/security_audit.log")
    # Interruptor de todos los controles. False solo para medir la línea base sin defensas
    security_controls: bool = True
    # Archivo local con la traza completa de cada consulta: pregunta, documentos, tools y respuesta
    trace_log_path: Path = Path("logs/trazas.jsonl")

    # Usuarios y tickets
    # Usuario por defecto para probar el asistente en local
    default_username: str = "cliente.demo"
    # Clave del usuario por defecto. Solo se lee del .env, nunca se escribe en el código
    # Si falta, se genera una clave aleatoria y se muestra una sola vez en la consola
    default_password: SecretStr | None = None
    # Cliente del CRM al que pertenece el usuario por defecto
    default_customer_id: str = "BU79786"
    # Minutos que dura una sesión iniciada
    session_ttl_minutes: int = Field(default=60, gt=0)
    # Intentos de login permitidos por usuario dentro de la ventana
    login_max_attempts: int = Field(default=5, gt=0)
    # Duración de la ventana de intentos de login en segundos
    login_window_seconds: int = Field(default=300, gt=0)
    # Tickets que un cliente puede crear por día
    max_tickets_per_day: int = Field(default=3, gt=0)

    # API
    # Host donde escuchará la API. Solo local por defecto
    api_host: str = "127.0.0.1"
    # Puerto de la API
    api_port: int = 8000

    # Contactos oficiales que el asistente puede mostrar, separados por comas
    # Vacío bloquea todo enlace, correo, teléfono o cuenta
    official_contacts: str = ""

    # Revisión opcional de la respuesta con un modelo de decisión. Sin GOOGLE_API_KEY no se usa
    decision_guard_enabled: bool = True
    # Modelo de decisión de Gemini
    decision_guard_model: str = "gemini-decision-1"
    # Probabilidad desde la que se bloquea. El modelo nunca pasa de 0.99
    decision_guard_threshold: float = Field(default=0.5, gt=0, le=0.99)
    # Segundos de espera antes de omitir esta revisión
    decision_guard_timeout_seconds: float = Field(default=10, gt=0)

    # Nivel de detalle de los logs
    log_level: str = "INFO"

    # Usar como atributo en lugar de método
    @property
    # Agrupar los datos del modelo principal
    def llm(self) -> ModelSettings:
        # Construir el objeto con los valores configurados
        return ModelSettings(
            provider=self.llm_provider, name=self.llm_name, temperature=self.llm_temperature
        )

    # Usar como atributo en lugar de método
    @property
    # Agrupar los datos del modelo juez
    def judge(self) -> ModelSettings:
        # Construir el objeto con los valores configurados
        return ModelSettings(
            provider=self.judge_provider, name=self.judge_name, temperature=self.judge_temperature
        )

    # Usar como atributo en lugar de método
    @property
    # Agrupar los datos del modelo de embeddings
    def embedding(self) -> ModelSettings:
        # Construir el objeto de embeddings con proveedor y nombre
        return ModelSettings(provider=self.embedding_provider, name=self.embedding_name)


# Evitar leer el entorno más de una vez
@lru_cache
# Punto único para obtener la configuración
def get_settings() -> Settings:
    """Devuelve una única instancia de la configuración."""
    # Crear la configuración leyendo el entorno
    return Settings()
