"""Verificación determinista de que la respuesta se apoya en los fragmentos recuperados.

STRIDE: Tampering, porque detecta respuestas que no corresponden a las fuentes.
OWASP LLM: LLM09 Misinformation.
OWASP Agentic: ASI09 Human-Agent Trust Exploitation.
MAESTRO: capa 5 Evaluation and Observability.
"""

# Librería estándar
import re
import unicodedata

# Palabras de al menos 5 letras. Las cortas aportan poco al comparar
WORD_PATTERN = re.compile(r"[a-z0-9]{5,}")

# Palabras frecuentes que no prueban nada
STOP_WORDS = {
    "sobre",
    "entre",
    "desde",
    "hasta",
    "cuando",
    "donde",
    "puede",
    "pueden",
    "deben",
    "debe",
    "tiene",
    "tienen",
    "segun",
    "porque",
    "cliente",
    "seguro",
    "poliza",
}


# Convertir un texto en su conjunto de palabras significativas
def extract_keywords(text: str) -> set[str]:
    """Minúsculas, sin tildes y sin palabras frecuentes."""
    # Quitar tildes para comparar "póliza" con "poliza"
    plain_text = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    # Devolver las palabras útiles
    return set(WORD_PATTERN.findall(plain_text)) - STOP_WORDS


# Conservar solo las fuentes que realmente comparten contenido con la respuesta
def select_grounded_sources(
    answer: str,
    artifact: list[dict],
    declared_source_ids: list[int],
    min_shared_words: int,
) -> list[dict]:
    """Prioriza las fuentes que declaró el modelo y descarta las que no tienen relación."""
    # Palabras de la respuesta
    answer_keywords = extract_keywords(answer)
    # Medir cuántas palabras comparte cada fragmento con la respuesta
    grounded_items = [
        item
        for item in artifact
        if len(answer_keywords & extract_keywords(item.get("content", ""))) >= min_shared_words
    ]
    # Preferir las fuentes que el modelo declaró y que además comparten contenido
    declared_items = [item for item in grounded_items if item["id"] in declared_source_ids]
    # Si el modelo se equivocó de ids, usar las que sí comparten contenido
    return declared_items or grounded_items
