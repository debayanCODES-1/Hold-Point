from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateIndex, CreateTable

from backend.app.db import Base, make_engine
from backend.app.main import app
from backend.app.models import Spot
from backend.app.schemas import Decision, Observation, Verdict, VerdictOutcome


TABLE_COLUMNS = {
    "spots": "id name level parent_id anchor_code",
    "po_lines": "po line item description model qty dest_spot_id tag",
    "deliveries": "id po date carrier_device_id",
    "delivery_lines": "delivery_id po line qty_recv",
    "submittals": "id po line model status approved_spot_id",
    "equipment_tags": "tag model serial_expected drawing_sheet grid spot_id",
    "schedule_activities": "id spot_id tag name start end predecessor_id",
    "storage_records": "item po line bay_spot_id qty scanned_at scanner_device_id",
    "decisions": "id text spot_id entity_refs source_recording t_start t_end speaker_role supersedes_id status",
    "observations": "id kind value confidence source_image_id bbox t raw",
    "verdicts": "id check_type result reason_code reason_text confidence abstain_reason next_step created_at",
    "evidence": "id verdict_id kind ref locator excerpt crop_path",
}


def test_relational_schema_creates_in_sqlite_and_compiles_for_postgres():
    engine = make_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        database = inspect(engine)
        assert set(database.get_table_names()) == TABLE_COLUMNS.keys()
        for name, columns in TABLE_COLUMNS.items():
            assert {column["name"] for column in database.get_columns(name)} == set(columns.split())
            table = Base.metadata.tables[name]
            assert str(CreateTable(table).compile(dialect=postgresql.dialect()))
            for index in table.indexes:
                assert str(CreateIndex(index).compile(dialect=postgresql.dialect()))
        assert {tuple(index["column_names"]) for index in database.get_indexes("po_lines")} >= {
            ("item",), ("model",), ("tag",),
        }
        assert any(index["column_names"] == ["anchor_code"] and index["unique"]
                   for index in database.get_indexes("spots"))
    finally:
        engine.dispose()


def test_sqlite_enforces_foreign_keys():
    engine = make_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            session.add(Spot(id="orphan", name="Orphan", level="L3", parent_id="unknown", anchor_code="test"))
            with pytest.raises(IntegrityError):
                session.commit()
    finally:
        engine.dispose()


@pytest.fixture
def verdict_data():
    return {
        "id": "verdict-1", "check_type": "equipment", "result": "STOP", "reason_code": "WRONG_SPOT",
        "reason_text": "The drawing places CH-04 on Level 4.", "confidence": 0.99,
        "created_at": datetime(2026, 5, 14, 10, 45, tzinfo=UTC),
        "evidence": [{"id": "receipt-1", "verdict_id": "verdict-1", "kind": "drawing",
                      "ref": "M-401", "locator": "C3", "excerpt": "CH-04, L4 Plant Room"}],
    }


@pytest.mark.parametrize("result", list(VerdictOutcome))
def test_every_verdict_requires_evidence(verdict_data, result):
    verdict_data["result"] = result
    verdict_data["evidence"] = []
    if result is VerdictOutcome.UNVERIFIABLE:
        verdict_data.update(abstain_reason="MISSING_ANCHOR", next_step="Scan the spot QR.")
    with pytest.raises(ValidationError, match="evidence"):
        Verdict.model_validate(verdict_data)


def test_evidence_must_belong_to_verdict(verdict_data):
    assert Verdict.model_validate(verdict_data).evidence[0].locator == "C3"
    verdict_data["evidence"][0]["verdict_id"] = "other-verdict"
    with pytest.raises(ValidationError, match="belong to this verdict"):
        Verdict.model_validate(verdict_data)


def test_abstention_requires_a_reason_and_next_step(verdict_data):
    verdict_data["result"] = "UNVERIFIABLE"
    with pytest.raises(ValidationError, match="abstain reason and next step"):
        Verdict.model_validate(verdict_data)
    verdict_data.update(abstain_reason="MISSING_ANCHOR", next_step="Scan the spot QR.")
    assert Verdict.model_validate(verdict_data).next_step == "Scan the spot QR."


def test_observation_confidence_is_bounded():
    with pytest.raises(ValidationError, match="confidence"):
        Observation(id="ocr-1", kind="model", value="YK-450-A", confidence=1.01, source_image_id="plate.png")


def test_decision_timestamps_are_ordered():
    with pytest.raises(ValidationError, match="end must follow"):
        Decision(id="decision-1", text="Move CH-04 to L3.", entity_refs=["CH-04"],
                 source_recording="site-walk-02.wav", t_start=9, t_end=8, speaker_role="owner", status="active")


def test_api_returns_a_trace_and_exposes_openapi(monkeypatch):
    monkeypatch.setenv("FIXTURE_MODE", "1")
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["fixture_mode"] is True
        assert UUID(response.json()["trace_id"]).version == 4
        assert "/health" in client.get("/openapi.json").json()["paths"]


def test_fixture_mode_has_an_offline_default(monkeypatch):
    from backend.app.config import get_settings

    monkeypatch.delenv("FIXTURE_MODE", raising=False)
    monkeypatch.setattr("backend.app.config.load_dotenv", lambda _path: None)
    assert get_settings().fixture_mode is True
