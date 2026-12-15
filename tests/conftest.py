# Librerías externas
import pytest

# Módulos del proyecto
from src.config.settings import Settings


# Recurso reutilizable entre pruebas
@pytest.fixture
# Configuración aislada para pruebas
def settings_for_tests(tmp_path) -> Settings:
    """Configuración que escribe el vector store en una carpeta temporal."""
    # Usar una carpeta temporal y fragmentos pequeños
    return Settings(
        vector_store_directory=tmp_path / "vectorstore",
        chunk_size=400,
        chunk_overlap=50,
        # Evitar descargar el modelo reranker en las pruebas
        rerank_enabled=False,
        # Nunca llamar a Gemini en las pruebas
        google_api_key="",
    )
