"""Resumen rápido del log de auditoría: quién hizo qué y qué agente actuó.

Uso:
  uv run python scripts/audit_report.py
  uv run python scripts/audit_report.py --actor cliente.demo
  uv run python scripts/audit_report.py --request 3f2a9c1b7d4e
"""

# Librería estándar
import argparse
import json
from collections import Counter

# Módulos del proyecto
from src.config.settings import get_settings


def main() -> None:
    # Leer los filtros opcionales
    parser = argparse.ArgumentParser(description="Resumen del log de auditoría")
    parser.add_argument("--actor", help="Mostrar solo los eventos de este usuario")
    parser.add_argument("--request", help="Mostrar el recorrido completo de una petición")
    arguments = parser.parse_args()

    # Leer cada línea JSON e ignorar las que no lo sean
    records = []
    log_path = get_settings().audit_log_path
    if not log_path.exists():
        print(f"No existe {log_path}. Usa el asistente primero.")
        return
    for line in log_path.read_text(encoding="utf-8").splitlines():
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue

    # Aplicar los filtros
    if arguments.actor:
        records = [record for record in records if record.get("actor") == arguments.actor]
    if arguments.request:
        records = [record for record in records if record.get("request_id") == arguments.request]
        # Mostrar el recorrido paso a paso
        for record in records:
            print(
                f"{record['time']}  {record['agent']:<18} {record['event']:<24} {record['status']}"
            )
        return

    # Contar por usuario, agente, evento y bloqueos
    print(f"Eventos: {len(records)}\n")
    for title, key in (("Por usuario", "actor"), ("Por agente", "agent"), ("Por evento", "event")):
        print(title)
        for value, total in Counter(record.get(key) for record in records).most_common():
            print(f"  {value:<28} {total}")
        print()
    # Mostrar los motivos de bloqueo
    blocked = Counter(
        record["status"] for record in records if record.get("event") == "input_rejected"
    )
    print("Entradas bloqueadas por motivo")
    for reason, total in blocked.most_common():
        print(f"  {reason:<28} {total}")


# Correr solo si se ejecuta el archivo directamente
if __name__ == "__main__":
    main()
