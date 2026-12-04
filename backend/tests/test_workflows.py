from fastapi.testclient import TestClient
import pytest

from backend.app.config import Settings
from backend.app.main import create_app


@pytest.fixture
def field(tmp_path):
    settings = Settings(database_url=f"sqlite:///{(tmp_path / 'project.db').as_posix()}")
    with TestClient(create_app(settings)) as client:
        yield client


def test_full_check_to_ledger_and_persisted_action(field):
    catalog = field.get("/api/catalog").json()
    qr = catalog["anchors"]["l3-plant"]["qr_payload"]
    assert field.post("/spots/resolve", json={"qr_payload": qr}).json()["id"] == "l3-plant"
    assert field.post("/api/spots/resolve", json={"qr_payload": qr + "!"}).status_code == 422
    body = {"spot_qr": qr, "image": "photos/ch04-clean.png"}
    original = field.post("/api/checks/equipment", json=body).json()
    assert original["result"] == "STOP"
    assert any(ref["ref"] == "M-401" and ref["locator"] == "C3" for ref in original["evidence"])
    for action in ("hold_tag", "rfi_draft", "notify", "discrepancy_note"):
        endpoint = "/api/actions/" + action
        payload = {"verdict_id": original["id"]}
        draft = field.post(endpoint, json=payload).json()
        assert draft["id"] == field.post(endpoint, json=payload).json()["id"]
        assert draft["evidence"] and "M-401" in draft["text"]
    clip = {"audio": "audio/site-walk-02.wav"}
    decision, = field.post("/api/decisions/ingest", json=clip).json()["decisions"]
    assert decision["t_start"] == 4 and {c["kind"] for c in decision["conflicts"]} == {"drawing", "po_line", "schedule"}
    assert field.post("/api/decisions/ingest", json=clip).json()["decisions"][0]["id"] == decision["id"]
    assert len(field.get("/api/decisions").json()["decisions"]) == 1
    revised = field.post("/api/checks/equipment", json=body).json()
    assert revised["result"] == "UNVERIFIABLE"
    assert revised["reason_code"] == "DECISION_OVERRIDES_RECORD"
    assert any(e["kind"] == "recording" for e in revised["evidence"])
    replay = field.get("/api/verdicts/" + original["id"]).json()
    assert replay["result"] == "STOP" and replay["trace_id"] == original["trace_id"]
    assert all(r["evidence"] for r in replay["audit"]["rule_results"])


def test_camera_and_spoken_inventory(field):
    qr = field.get("/api/catalog").json()["anchors"]["l3-plant"]["qr_payload"]
    captured = field.post("/api/checks/equipment", json={"spot_qr": qr, "image": "camera/unverified"}).json()
    assert captured["result"] == "UNVERIFIABLE" and captured["next_step"] and captured["evidence"]
    spoken = field.post("/api/query/whereabouts", json={"audio": "audio/warehouse-query.wav"}).json()
    assert spoken["result"] == "GO" and "ITEM-011" in spoken["answer"]
    assert {"storage", "recording"} <= {e["kind"] for e in spoken["evidence"]}
    assert field.get("/kit/audio/warehouse-query.wav").headers["content-type"].startswith("audio/")
    assert field.get("/kit/records/project.json").status_code == 404
