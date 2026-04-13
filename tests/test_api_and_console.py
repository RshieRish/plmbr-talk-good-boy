from fastapi.testclient import TestClient

from backend.app.routes.common import serialize_action_result


class _LogStub:
    id = 42
    action_type = "investor_email_sent"
    result_status = "ok"


def test_console_html_exposes_operator_ui_hooks(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    html = response.text
    assert "Inkbox Operator" in html
    assert "data-panel=\"contacts\"" in html
    assert "data-panel=\"threads\"" in html
    assert "data-panel=\"pending-questions\"" in html
    assert "data-panel=\"action-logs\"" in html
    assert "data-panel=\"settings\"" in html
    assert "data-panel=\"stale-threads\"" in html
    assert "data-panel=\"plmbr\"" in html
    assert "id=\"replicate-plmbr\"" in html
    assert "id=\"real-demo-call\"" in html
    assert "Demo Call" in html


def test_required_api_routes_work(client: TestClient) -> None:
    import_response = client.post(
        "/internal/import-gmail-history",
        json={
            "messages": [
                {
                    "external_message_id": "api-gmail-1",
                    "direction": "inbound",
                    "sender_email": "emily@northstar.vc",
                    "sender_name": "Emily Chen",
                    "subject": "Deck",
                    "body_text": "Can you send the deck?",
                }
            ]
        },
    )

    assert import_response.status_code == 200
    assert client.get("/api/contacts").status_code == 200
    assert client.get("/api/threads").status_code == 200
    assert client.get("/api/pending-questions").status_code == 200
    assert client.get("/api/action-logs").status_code == 200
    assert client.get("/api/settings").status_code == 200
    blocked_replication = client.post("/internal/plmbr/replicate-provider-outreach", json={"limit": 1})
    assert blocked_replication.status_code == 200
    assert blocked_replication.json()["status"] == "blocked"

    command_response = client.post(
        "/internal/process-founder-command",
        json={"text": "email Emily the deck"},
    )
    assert command_response.status_code == 200
    assert command_response.json()["status"] == "sent"

    contacts = client.get("/api/contacts").json()
    contact_id = contacts[0]["id"]
    assert client.post(f"/api/contacts/{contact_id}/send-followup").status_code == 200
    assert client.post(f"/api/contacts/{contact_id}/place-call").status_code == 200

    threads = client.get("/api/threads").json()
    thread_id = threads[0]["id"]
    assert client.post(f"/api/threads/{thread_id}/pause").status_code == 200
    assert client.post(f"/api/threads/{thread_id}/resume").status_code == 200
    assert client.post(f"/api/threads/{thread_id}/set-mode", json={"mode": "manual"}).status_code == 200

    demo_response = client.post("/internal/plmbr/real-demo-call", json={"provider_phone": "9788720080"})
    assert demo_response.status_code == 200
    assert demo_response.json()["status"] == "call_not_accepted"


def test_serialize_action_result_cleans_nested_logs() -> None:
    result = {
        "status": "auto_replied",
        "result": {
            "status": "sent",
            "logs": [_LogStub()],
        },
    }

    assert serialize_action_result(result) == {
        "status": "auto_replied",
        "result": {
            "status": "sent",
            "logs": [
                {
                    "id": 42,
                    "action_type": "investor_email_sent",
                    "result_status": "ok",
                }
            ],
        },
    }
