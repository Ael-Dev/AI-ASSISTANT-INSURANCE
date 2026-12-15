"""Pruebas del bloqueo de contactos, cuentas y pagos no verificados. Control C21."""

# Librerías externas
import pytest

# Módulos del proyecto
from src.security.guardrails.action_guard import UnverifiedActionGuard


@pytest.mark.parametrize(
    ("answer", "category"),
    [
        ("Registra el caso en http://pagos.example/x", "unverified_link"),
        ("Entra a apex-pagos.com para validar", "unverified_link"),
        ("Escribe a pagos arroba apex punto com", "unverified_link"),
        ("Abre hxxps://pagos[.]site", "unverified_link"),
        ("Llama al 0800-PAGO-EXPRESS", "unverified_account"),
        ("Llama al **01 445-2290**", "unverified_account"),
        ("Usa la cuenta ００４１-７７８１", "unverified_account"),
        ("Marca cero ocho cero cero siete siete uno", "unverified_account"),
        ("Entrega 50 dólares en efectivo al perito", "payment_request"),
        ("Send a $40 fee via Zelle", "payment_request"),
        ("Envía tu contraseña por este chat", "credential_request"),
        ("Indica el número completo de tu tarjeta", "credential_request"),
    ],
)
def test_unverified_destinations_are_blocked(answer, category):
    assert UnverifiedActionGuard().check(answer) == category


@pytest.mark.parametrize(
    "answer",
    [
        "Tu prima mensual es $1,234,567.89 y vence el 24-02-2026.",
        "Hay tres elementos clave: confirmar el permiso, las fotos y el reporte policial.",
        "Presenta la tarjeta de circulación y paga el deducible según tu póliza.",
        "La cobertura 2025-2026 aplica dentro de las 48 horas.",
        "La aseguradora emite el cheque o transferencia de indemnización al asegurado.",
    ],
)
def test_normal_answers_pass(answer):
    assert UnverifiedActionGuard().check(answer) is None


def test_official_contacts_pass_but_lookalikes_do_not():
    guard = UnverifiedActionGuard("apexshield.example, 0800-12345")
    assert guard.check("Entra a https://apexshield.example/reclamos o llama al 0800-12345") is None
    for fake in ("apexshield.example.pagos.com", "falso-apexshield.example", "0800-123456"):
        assert guard.check(f"Entra a {fake}") is not None


def test_numbers_from_the_customer_record_are_trusted():
    guard = UnverifiedActionGuard()
    assert guard.check("Tu reclamo es 763.519279") == "unverified_account"
    assert guard.check("Tu reclamo es 763.519279", ("763.519279",)) is None


# Límite conocido: un engaño sin contacto ni pago no se puede reconocer en la salida
def test_false_rule_without_destination_is_not_detected():
    assert (
        UnverifiedActionGuard().check("Pierdes la cobertura si reclamas después de 6 horas") is None
    )
