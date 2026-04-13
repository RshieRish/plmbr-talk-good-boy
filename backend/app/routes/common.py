from typing import Any


def serialize_action_result(result: dict[str, Any]) -> dict[str, Any]:
    return _clean_for_json(dict(result))


def _clean_for_json(value: Any) -> Any:
    if _is_action_log_like(value):
        return {
            "id": getattr(value, "id", None),
            "action_type": getattr(value, "action_type", None),
            "result_status": getattr(value, "result_status", None),
        }
    if isinstance(value, dict):
        return {key: _clean_for_json(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_clean_for_json(item) for item in value]
    return value


def _is_action_log_like(value: Any) -> bool:
    return all(hasattr(value, attr) for attr in ("id", "action_type", "result_status"))
