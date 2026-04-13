from typing import Any


def serialize_action_result(result: dict[str, Any]) -> dict[str, Any]:
    clean = dict(result)
    logs = clean.get("logs")
    if isinstance(logs, list):
        clean["logs"] = [
            {
                "id": getattr(log, "id", None),
                "action_type": getattr(log, "action_type", None),
                "result_status": getattr(log, "result_status", None),
            }
            for log in logs
        ]
    return clean
