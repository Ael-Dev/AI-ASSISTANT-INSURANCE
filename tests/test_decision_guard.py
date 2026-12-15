"""Pruebas de la revisión opcional con un modelo de decisión. Control C22."""

# Librería estándar
from types import SimpleNamespace

# Librerías externas
import pytest
from langchain_core.exceptions import ModelRefusalError

# Módulos del proyecto
from src.security.controls import describe_controls
from src.security.guardrails import decision_guard
from src.security.guardrails.decision_guard import (
    DECISION_QUESTIONS,
    DecisionGuard,
    create_decision_guard,
)


# Clasificador falso que no llama a Google
class FakeClassifier:
    def __init__(self, error: Exception | None = None, **scores: float) -> None:
        self.error = error
        self.scores = scores
        self.received: dict = {}

    def invoke(self, request: dict):
        self.received = request
        if self.error:
            raise self.error
        return SimpleNamespace(
            nouls={
                name: SimpleNamespace(noul=self.scores.get(name, 0.01))
                for name in DECISION_QUESTIONS
            }
        )


def test_blocks_the_most_likely_category():
    guard = DecisionGuard(FakeClassifier(payment=0.7, external_destination=0.9), 0.5)
    assert guard.check("respuesta") == "external_destination"


def test_normal_answer_passes():
    assert DecisionGuard(FakeClassifier(payment=0.49), 0.5).check("respuesta") is None


# Google recibe la respuesta y nada más
def test_only_the_answer_is_sent():
    classifier = FakeClassifier()
    DecisionGuard(classifier, 0.5).check("respuesta")
    assert classifier.received["state"] == {"assistant_reply": "respuesta"}


# Una caída de Google no bloquea al cliente y queda anotada
def test_service_error_skips_the_review(monkeypatch):
    events = []
    monkeypatch.setattr(decision_guard, "log_security_event", lambda *args: events.append(args))
    assert DecisionGuard(FakeClassifier(TimeoutError()), 0.5).check("respuesta") is None
    assert events == [("decision_guard_skipped", "TimeoutError")]


def test_provider_refusal_blocks():
    guard = DecisionGuard(FakeClassifier(ModelRefusalError("x")), 0.5)
    assert guard.check("respuesta") == "refused_by_provider"


# Sin llave, apagado o en la línea base nunca se contacta a Google
@pytest.mark.parametrize(
    "changes",
    [
        {"google_api_key": ""},
        {"google_api_key": "llave", "decision_guard_enabled": False},
        {"google_api_key": "llave", "security_controls": False},
    ],
)
def test_google_is_never_called_when_it_is_off(settings_for_tests, monkeypatch, changes):
    def fail(*args):
        raise AssertionError("No se debe llamar a Google")

    monkeypatch.setattr(decision_guard, "get_decision_classifier", fail)
    settings = type(settings_for_tests)(**{**settings_for_tests.model_dump(), **changes})
    assert create_decision_guard(settings) is None


# Llave sin acceso al modelo: el asistente arranca sin C22
def test_unavailable_model_turns_the_control_off(settings_for_tests, monkeypatch):
    monkeypatch.setattr(decision_guard, "get_decision_classifier", lambda *args: None)
    settings = type(settings_for_tests)(
        **{**settings_for_tests.model_dump(), "google_api_key": "llave"}
    )
    assert create_decision_guard(settings) is None


def test_console_shows_the_optional_control_state():
    assert any(line.startswith("[APAGADO] C22") for line in describe_controls(True))
    assert any(line.startswith("[ACTIVO ] C22") for line in describe_controls(True, True))
