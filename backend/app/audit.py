from dataclasses import asdict
from datetime import UTC, datetime
from uuid import uuid4, uuid5, NAMESPACE_URL

from sqlalchemy import ForeignKey, JSON, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from . import models, schemas
from .priority import priority
from .rules.registry import summarize


class AuditBase(DeclarativeBase):
    pass


class CheckTrace(AuditBase):
    __tablename__ = "check_traces"
    verdict_id: Mapped[str] = mapped_column(ForeignKey(models.Verdict.id), primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(36), unique=True)
    payload: Mapped[dict] = mapped_column(JSON)


class ActionRecord(AuditBase):
    __tablename__ = "check_actions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    verdict_id: Mapped[str] = mapped_column(ForeignKey(models.Verdict.id), index=True)
    payload: Mapped[dict] = mapped_column(JSON)


def persist_check(session, check_type, rules, observations, resolution):
    outcome, leading = summarize(check_type, rules)
    verdict_id, trace_id = str(uuid4()), str(uuid4())
    receipts = list(dict.fromkeys(receipt for rule in rules for receipt in rule.evidence))
    evidence = [schemas.Evidence(id=str(uuid4()), verdict_id=verdict_id, **asdict(receipt))
                for receipt in receipts]
    verdict = schemas.Verdict(
        id=verdict_id, check_type=check_type, result=outcome, reason_code=leading.code,
        reason_text=leading.text, confidence=min((row.confidence for row in observations), default=1.0),
        abstain_reason=leading.code if outcome == "UNVERIFIABLE" else None, next_step=leading.next_step,
        created_at=datetime.now(UTC), evidence=evidence,
    )
    record = models.Verdict(**verdict.model_dump(exclude={"evidence"}))
    record.evidence = [models.Evidence(**entry.model_dump()) for entry in evidence]
    session.add(record)
    session.flush()
    observed = [row.model_dump(mode="json") for row in observations]
    for row in {row["id"]: row for row in observed}.values():
        # Fixture observation IDs can repeat across checks. Keep a per-check immutable snapshot.
        row_id = str(uuid5(NAMESPACE_URL, trace_id + "/" + row["id"]))
        session.add(models.Observation(**{**row, "id": row_id, "raw": {
            **row["raw"], "source_observation_id": row["id"], "trace_id": trace_id,
        }}))
    audit = {"observations": observed, "resolution": resolution, "rule_results": [rule.as_dict() for rule in rules]}
    session.add(CheckTrace(verdict_id=verdict_id, trace_id=trace_id, payload=audit))
    return {**verdict.model_dump(mode="json"), "trace_id": trace_id, "audit": audit, "priority": priority(check_type)}


def read_check(session, verdict_id):
    verdict = session.get(models.Verdict, verdict_id)
    trace = session.get(CheckTrace, verdict_id)
    if verdict is None or trace is None:
        raise LookupError("Unknown verdict")
    result = schemas.Verdict.model_validate(verdict).model_dump(mode="json")
    # SQLite returns timestamp columns without their original UTC offset.
    if verdict.created_at.tzinfo is None:
        result["created_at"] = verdict.created_at.replace(tzinfo=UTC).isoformat()
    return {**result, "trace_id": trace.trace_id, "audit": trace.payload, "priority": priority(verdict.check_type)}
