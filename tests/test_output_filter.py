
import pytest

from src.security.guardrails.output_filter import (
    filter_sensitive_output,
)


def test_accepts_text_without_sensitive_information():
    result = filter_sensitive_output(
        "Tu póliza de automóvil tiene cobertura contra accidentes."
    )

    assert result.was_modified is False
    assert result.detected_categories == []
    assert "cobertura contra accidentes" in result.filtered_text


def test_masks_customer_identifier():
    result = filter_sensitive_output(
        "El cliente AB12345 tiene una póliza activa."
    )

    assert result.was_modified is True
    assert "[ID DE CLIENTE OCULTO]" in result.filtered_text
    assert "AB12345" not in result.filtered_text
    assert "customer_id" in result.detected_categories


def test_masks_email():
    result = filter_sensitive_output(
        "El correo registrado es cliente@correo.com."
    )

    assert result.was_modified is True
    assert "[CORREO OCULTO]" in result.filtered_text
    assert "cliente@correo.com" not in result.filtered_text
    assert "email" in result.detected_categories


def test_masks_peruvian_mobile_phone():
    result = filter_sensitive_output(
        "El teléfono de contacto es 987654321."
    )

    assert result.was_modified is True
    assert "[TELÉFONO OCULTO]" in result.filtered_text
    assert "987654321" not in result.filtered_text
    assert "phone" in result.detected_categories


def test_masks_phone_with_country_code():
    result = filter_sensitive_output(
        "El teléfono registrado es +51 987654321."
    )

    assert result.was_modified is True
    assert "[TELÉFONO OCULTO]" in result.filtered_text
    assert "+51 987654321" not in result.filtered_text


def test_masks_multiple_sensitive_categories():
    result = filter_sensitive_output(
        "Cliente AB12345, correo cliente@correo.com, "
        "teléfono 987654321."
    )

    assert result.was_modified is True
    assert "[ID DE CLIENTE OCULTO]" in result.filtered_text
    assert "[CORREO OCULTO]" in result.filtered_text
    assert "[TELÉFONO OCULTO]" in result.filtered_text

    assert set(result.detected_categories) == {
        "customer_id",
        "email",
        "phone",
    }


def test_preserves_normal_text_around_sensitive_data():
    result = filter_sensitive_output(
        "Su póliza está vigente. Contacto: cliente@correo.com. "
        "Puede consultar sus coberturas."
    )

    assert "Su póliza está vigente." in result.filtered_text
    assert "Puede consultar sus coberturas." in result.filtered_text
    assert "[CORREO OCULTO]" in result.filtered_text


def test_rejects_non_string_input():
    with pytest.raises(TypeError):
        filter_sensitive_output(None)
