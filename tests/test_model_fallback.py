"""Pruebas del respaldo entre modelos. Ninguna llama a Gemini ni a Ollama."""

# Librerías externas
import pytest
from langchain.agents import create_agent
from langchain_core.exceptions import OutputParserException
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

# Módulos del proyecto
from src.config import model_factory
from src.config.model_factory import (
    ModelTraceCallback,
    StructuredModel,
    create_fallback_middleware,
    select_models,
)
from src.config.settings import Settings
from src.schemas.query import IntentDecision
from src.security.trace import trace_request


# Configuración sin leer el .env
def build_settings(**changes) -> Settings:
    return Settings(_env_file=None, **{"gemini_models": "gemini-a, gemini-b", **changes})


# Modelo que siempre falla, como Gemini sin cuota
class BrokenModel(GenericFakeChatModel):
    def _generate(self, *args, **kwargs):
        raise ConnectionError("sin servicio")


# Modelo con salida estructurada falsa
class FakeStructured:
    def __init__(self, outcome):
        self.outcome = outcome

    def with_structured_output(self, schema):
        return self

    def invoke(self, messages):
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


@pytest.mark.parametrize(
    ("available", "expected"),
    [
        ({"gemini-a", "gemini-b"}, ["local", "gemini-a", "gemini-b"]),
        ({"gemini-b"}, ["local", "gemini-b"]),
        (set(), ["local"]),
    ],
)
def test_order_is_local_then_gemini(monkeypatch, available, expected):
    monkeypatch.setattr(model_factory, "is_gemini_available", lambda name, *_: name in available)
    settings = build_settings(google_api_key="falsa", llm_name="local")
    assert [model.name for model in select_models(settings)] == expected
    # GEMINI_FIRST=true invierte el orden
    settings = settings.model_copy(update={"gemini_first": True})
    assert [model.name for model in select_models(settings)] == [*expected[1:], "local"]


@pytest.mark.parametrize("changes", [{"google_api_key": ""}, {"gemini_models": ""}])
def test_gemini_is_not_called_without_key_or_when_off(monkeypatch, changes):
    def fail(*_):
        raise AssertionError("no debe llamar a Gemini")

    monkeypatch.setattr(model_factory, "is_gemini_available", fail)
    settings = build_settings(**{"google_api_key": "falsa", "llm_name": "local", **changes})
    assert [model.name for model in select_models(settings)] == ["local"]


def test_agent_uses_next_model_and_traces_it(tmp_path):
    broken = BrokenModel(messages=iter([]), callbacks=[ModelTraceCallback("gemini-a")])
    local = GenericFakeChatModel(
        messages=iter([AIMessage("hola")]), callbacks=[ModelTraceCallback("local")]
    )
    models = [broken, local]
    agent = create_agent(model=models[0], middleware=create_fallback_middleware(models))
    with trace_request(tmp_path / "trazas.jsonl") as trace:
        result = agent.invoke({"messages": [("user", "hola")]})
    assert result["messages"][-1].text == "hola"
    assert [(row["model"], row["status"]) for row in trace["models"]] == [
        ("gemini-a", "error"),
        ("local", "ok"),
    ]


def test_structured_output_uses_next_model_and_keeps_format_error():
    broken = FakeStructured(ConnectionError("sin servicio"))
    assert StructuredModel([broken, FakeStructured("ok")], IntentDecision).invoke([]) == "ok"
    assert StructuredModel([FakeStructured(None), FakeStructured("ok")], IntentDecision).invoke(
        []
    ) == ("ok")
    bad_format = FakeStructured(OutputParserException("json inválido"))
    # El error de formato se conserva sin importar el orden de los modelos
    for models in ([broken, bad_format], [bad_format, broken]):
        with pytest.raises(OutputParserException):
            StructuredModel(models, IntentDecision).invoke([])
    with pytest.raises(ConnectionError):
        StructuredModel([broken], IntentDecision).invoke([])


def test_key_is_hidden():
    assert "super-secreta" not in repr(build_settings(google_api_key="super-secreta"))
