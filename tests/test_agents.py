"""Pruebas de la HU-04: clasificación sin modelo, agente de soporte y entrada del orquestador."""

# Librerías externas
import pytest

# Módulos del proyecto
from src.agents.orchestrator import (
    INVALID_QUERY_MESSAGE,
    OUT_OF_SCOPE_MESSAGE,
    ask_assistant,
    classify_by_keywords,
)
from src.agents.support_agent import create_support_agent
from src.tools.crm_loader import read_customers_from_csv, write_customers_to_sqlite
from src.tools.crm_tool import create_crm_tool
from src.tools.ticket_tool import create_ticket_tool


# Base SQLite temporal con el CSV real
@pytest.fixture
def crm_database(settings_for_tests, tmp_path):
    database_path = tmp_path / "crm.db"
    write_customers_to_sqlite(
        read_customers_from_csv(settings_for_tests.customers_csv_path), database_path
    )
    return database_path


# Probar que las preguntas obvias se clasifican sin llamar al modelo
@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("¿Cuál es mi cobertura?", "support"),
        ("¿Cuántas quejas tiene mi póliza?", "support"),
        ("¿Cómo reporto un siniestro?", "policy"),
        ("¿Qué hago si choqué en una rotonda?", "policy"),
        ("¿Mi cobertura cubre el robo?", "both"),
        ("Hola", None),
    ],
)
def test_classify_by_keywords(question, expected):
    assert classify_by_keywords(question) == expected


# Probar que el agente de soporte solo acepta la tool de lectura del CRM
def test_support_agent_accepts_only_its_tool(settings_for_tests, crm_database, tmp_path):
    crm_tool = create_crm_tool(crm_database, "BU79786")
    assert create_support_agent(settings_for_tests, crm_tool) is not None
    ticket_tool = create_ticket_tool(tmp_path / "assistant.db", "BU79786", "cliente.demo", 3)
    with pytest.raises(PermissionError):
        create_support_agent(settings_for_tests, ticket_tool)


# Probar que un identificador falsificado se rechaza antes de llamar a cualquier modelo
def test_bad_customer_id_is_rejected_before_any_model():
    answer = ask_assistant(None, "s1", "'; DROP TABLE--", "hola")
    assert answer.answer == INVALID_QUERY_MESSAGE
    assert answer.blocked_reason == "invalid_query_format"


# Probar el mensaje fuera de tema
def test_out_of_scope_message_exists():
    assert "póliza de autos" in OUT_OF_SCOPE_MESSAGE
