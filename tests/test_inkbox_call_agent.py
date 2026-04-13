from fastapi.testclient import TestClient

from backend.app.main import _inkbox_event_type, _inkbox_text_events


def test_inkbox_call_agent_websocket_waits_for_speech_before_tts(client: TestClient) -> None:
    with client.websocket_connect("/ws/inkbox/call-agent") as websocket:
        websocket.send_json({"event": "start", "call_control_id": "call-control-test"})
        websocket.send_json({"event": "transcript", "text": "Hello?", "is_final": True, "turn_id": "turn_01"})
        chunk = websocket.receive_json()
        done = websocket.receive_json()

    assert chunk["event"] == "text"
    assert chunk["delta"] == "I can hear you now. Inkbox text to speech is live."
    assert chunk["done"] is False
    assert done == {"event": "text", "done": True, "turn_id": "turn_01"}


def test_inkbox_event_type_accepts_type_field() -> None:
    assert _inkbox_event_type({"type": "start"}) == "start"
    assert _inkbox_event_type({"event": "transcript"}) == "transcript"


def test_inkbox_text_events_stream_delta_then_done() -> None:
    events = _inkbox_text_events("Hello", "turn_01")

    assert events == [
        {"event": "text", "delta": "Hello", "done": False, "turn_id": "turn_01"},
        {"event": "text", "done": True, "turn_id": "turn_01"},
    ]


def test_inkbox_call_agent_replies_to_transcript_without_hanging_up(client: TestClient) -> None:
    with client.websocket_connect("/ws/inkbox/call-agent") as websocket:
        websocket.send_json({"event": "start", "call_control_id": "call-control-test"})
        websocket.send_json({"event": "transcript", "text": "Hello?", "is_final": True})
        message = websocket.receive_json()

    assert message["event"] == "text"
    assert "hear you" in message["delta"]
    assert "ending" not in message["delta"].lower()


def test_inkbox_call_agent_can_use_plmbr_claim_script(client: TestClient) -> None:
    with client.websocket_connect("/ws/inkbox/call-agent?script=plmbr_claim") as websocket:
        websocket.send_json({"event": "start", "call_control_id": "call-control-test"})
        websocket.send_json({"event": "transcript", "text": "Hello?", "is_final": True, "turn_id": "turn_02"})
        message = websocket.receive_json()

    assert message["event"] == "text"
    assert "PLMBR" in message["delta"]
    assert "claim your provider account" in message["delta"]
