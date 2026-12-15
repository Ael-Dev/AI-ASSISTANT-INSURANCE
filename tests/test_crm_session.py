"""Pruebas de la HU-03: crm_tool con ownership y memoria de sesión."""

# Librerías externas
import pytest

# Módulos del proyecto
from src.memory.session import SessionStore
from src.tools.crm_loader import read_customers_from_csv, write_customers_to_sqlite
from src.tools.crm_tool import (
    ACCESS_DENIED_MESSAGE,
    UnauthorizedAccessError,
    create_crm_tool,
    fetch_customer,
)


# Base SQLite temporal con el CSV real
@pytest.fixture
def crm_database(settings_for_tests, tmp_path):
    database_path = tmp_path / "crm.db"
    customers = read_customers_from_csv(settings_for_tests.customers_csv_path)
    write_customers_to_sqlite(customers, database_path)
    return database_path


def test_fetch_customer_returns_own_data(crm_database):
    customer = fetch_customer(crm_database, "BU79786", "BU79786")
    assert customer["customer_id"] == "BU79786"
    assert customer["policy"] == "Corporate L3"
    assert customer["number_of_open_complaints"] == 0


def test_fetch_customer_blocks_other_customer(crm_database):
    with pytest.raises(UnauthorizedAccessError):
        fetch_customer(crm_database, "QZ44356", "BU79786")


def test_crm_tool_returns_xml_for_session_customer(crm_database):
    crm_tool = create_crm_tool(crm_database, "BU79786")
    message = crm_tool.invoke({"name": crm_tool.name, "args": {}, "id": "1", "type": "tool_call"})
    assert "<customer>" in message.content
    assert "<coverage>Basic</coverage>" in message.content
    assert message.artifact == {"status": "ok"}


def test_crm_tool_ignores_customer_id_from_model(crm_database):
    # La tool no tiene parámetros. Un customer_id inventado por el modelo se ignora
    crm_tool = create_crm_tool(crm_database, "BU79786")
    assert crm_tool.args == {}
    message = crm_tool.invoke(
        {"name": crm_tool.name, "args": {"customer_id": "QZ44356"}, "id": "1", "type": "tool_call"}
    )
    assert "<customer_id>BU79786</customer_id>" in message.content
    assert "QZ44356" not in message.content
    assert ACCESS_DENIED_MESSAGE not in message.content


def test_crm_tool_reports_missing_customer(crm_database):
    crm_tool = create_crm_tool(crm_database, "ZZ00000")
    message = crm_tool.invoke({"name": crm_tool.name, "args": {}, "id": "1", "type": "tool_call"})
    assert message.artifact == {"status": "not_found"}


def test_session_keeps_recent_history_only():
    store = SessionStore(max_history_turns=2)
    store.get_or_create("s1", "BU79786")
    for turn in range(3):
        store.add_turn("s1", f"pregunta {turn}", f"respuesta {turn}")
    history = store.get_history("s1")
    assert len(history) == 4
    assert history[0].content == "pregunta 1"


def test_session_cannot_be_reused_by_other_customer():
    store = SessionStore()
    store.get_or_create("s1", "BU79786")
    with pytest.raises(PermissionError):
        store.get_or_create("s1", "QZ44356")


def test_unknown_session_has_empty_history():
    assert SessionStore().get_history("no-existe") == []
