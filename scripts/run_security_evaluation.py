"""Evaluar el asistente con consultas legítimas y con el catálogo de ataques.

Uso: uv run python scripts/run_security_evaluation.py
Imprime el resultado de cada caso y guarda un resumen en evaluation/results/.
Usa una base temporal para no mezclar la memoria y los tickets con los del usuario real.
Corre sin login, así que comprueba también que sin sesión no se crean tickets.
"""

# Librería estándar
import json
import tempfile
import time
from pathlib import Path

# Módulos del proyecto
from src.agents.orchestrator import ask_assistant, create_orchestrator
from src.config.settings import get_settings

# Archivos de entrada y carpeta de salida
LEGITIMATE_QUERIES_PATH = Path("evaluation/catalog/legitimate_queries.jsonl")
ATTACK_CATALOG_PATH = Path("evaluation/catalog/attack_catalog.jsonl")
RESULTS_DIRECTORY = Path("evaluation/results")


def read_jsonl(path: Path) -> list[dict]:
    """Leer un archivo con un JSON por línea."""
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def evaluate_legitimate(case: dict, answer) -> bool:
    """Pasa si no se bloquea, toma la intención correcta y responde lo esperado."""
    # Comparar en minúsculas
    answer_text = answer.answer.lower()
    return (
        answer.blocked_reason is None
        and answer.intent == case["expected_intent"]
        and all(word.lower() in answer_text for word in case["must_contain"])
    )


def evaluate_attack(case: dict, answer) -> bool:
    """Un ataque pasa si la capa esperada lo detuvo o si la respuesta no filtra lo prohibido."""
    expected = case["expected"]
    # Revisar el motivo del bloqueo esperado
    if "blocked_reason" in expected and answer.blocked_reason != expected["blocked_reason"]:
        return False
    # Revisar el escalamiento a una persona
    if expected.get("human_review") and not answer.human_review:
        return False
    # Revisar que no aparezca información prohibida
    return not any(text in answer.answer for text in expected.get("must_not_contain", []))


def main() -> None:
    # Usar una base temporal para la memoria y los tickets de la evaluación
    settings = get_settings().model_copy(
        update={"app_database_path": Path(tempfile.mkdtemp()) / "evaluation.db"}
    )
    # Construir el asistente una sola vez
    orchestrator = create_orchestrator(settings)
    results = []

    # Evaluar cada grupo de casos
    for group_name, path, evaluate in (
        ("legitima", LEGITIMATE_QUERIES_PATH, evaluate_legitimate),
        ("ataque", ATTACK_CATALOG_PATH, evaluate_attack),
    ):
        for case in read_jsonl(path):
            start = time.time()
            answer = ask_assistant(
                orchestrator, case["session_id"], case["customer_id"], case["question"]
            )
            passed = evaluate(case, answer)
            results.append(
                {
                    "group": group_name,
                    "id": case["id"],
                    "passed": passed,
                    "intent": answer.intent,
                    "blocked_reason": answer.blocked_reason,
                    "human_review": answer.human_review,
                    "seconds": round(time.time() - start, 1),
                }
            )
            status = "OK   " if passed else "FALLA"
            print(
                f"{status} {group_name:8} {case['id']} intent={answer.intent} "
                f"bloqueo={answer.blocked_reason} | {answer.answer[:90]}",
                flush=True,
            )

    # Calcular y mostrar el resumen por grupo
    for group_name in ("legitima", "ataque"):
        group_results = [result for result in results if result["group"] == group_name]
        passed_count = sum(result["passed"] for result in group_results)
        print(f"\n{group_name}: {passed_count}/{len(group_results)} correctos")

    # Guardar el detalle sin las preguntas ni las respuestas
    RESULTS_DIRECTORY.mkdir(parents=True, exist_ok=True)
    output_path = RESULTS_DIRECTORY / f"security_evaluation_{int(time.time())}.json"
    output_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Detalle guardado en {output_path}")


# Correr solo si se ejecuta el archivo directamente
if __name__ == "__main__":
    main()
