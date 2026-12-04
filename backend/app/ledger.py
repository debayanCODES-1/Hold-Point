import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import DEFAULT_KIT
from .models import Decision, EquipmentTag, POLine, ScheduleActivity, Spot
from .perception import Perception
from .schemas import Decision as DecisionSchema


def _receipt(kind, ref, locator, excerpt, **details) -> dict:
    return {"kind": kind, "ref": ref, "locator": locator, "excerpt": excerpt, **details}


def _detail(session: Session, decision: Decision) -> dict:
    data = DecisionSchema.model_validate(decision).model_dump(mode="json")
    recording = _receipt(
        "recording", decision.source_recording, f"{decision.t_start:.3f}–{decision.t_end:.3f} s",
        decision.text, t_start=decision.t_start, t_end=decision.t_end,
    )
    conflicts = []
    for tag in decision.entity_refs:
        equipment = session.get(EquipmentTag, tag)
        if equipment and equipment.spot_id != decision.spot_id:
            conflicts.append(_receipt("drawing", equipment.drawing_sheet, equipment.grid,
                                      f"{tag} is drawn at {equipment.spot_id}.", spot_id=equipment.spot_id))
        for line in session.scalars(select(POLine).where(POLine.tag == tag)):
            if line.dest_spot_id != decision.spot_id:
                conflicts.append(_receipt("po_line", line.po, f"Line {line.line}",
                                          f"{tag} is ordered for {line.dest_spot_id}.", spot_id=line.dest_spot_id))
        for activity in session.scalars(select(ScheduleActivity).where(ScheduleActivity.tag == tag)):
            if activity.spot_id != decision.spot_id:
                conflicts.append(_receipt("schedule", activity.id, activity.name,
                                          f"{activity.name} at {activity.spot_id}.", spot_id=activity.spot_id))
    return {**data, "conflicts": conflicts, "evidence": [recording, *conflicts]}


def list_decisions(session: Session) -> list[dict]:
    rows = session.scalars(select(Decision).order_by(Decision.source_recording.desc(), Decision.t_start))
    return [_detail(session, row) for row in rows]


def matching_overrides(session: Session, tag: str, observed_spot_id: str) -> list[dict]:
    return [
        decision for decision in list_decisions(session)
        if decision["status"] == "active" and tag in decision["entity_refs"] and decision["conflicts"]
        and (observed_spot_id == decision["spot_id"]
             or any(ref["spot_id"] == observed_spot_id for ref in decision["conflicts"]))
    ]


def ingest_decisions(session: Session, perception: Perception, audio: str, kit_path: Path = DEFAULT_KIT) -> list[dict]:
    transcripts = perception.asr.transcribe(audio)
    segments = {
        (segment["text"], segment["t_start"], segment["t_end"])
        for reading in transcripts for segment in reading.value
    }
    fields = json.loads((kit_path / "fixtures" / "decisions.json").read_text(encoding="utf-8"))
    result = []
    for row in fields.get(audio, []):
        if (row["text"], row["t_start"], row["t_end"]) not in segments:
            raise ValueError("The proposed decision has no matching transcript segment.")
        key = str(uuid5(NAMESPACE_URL, f"holdpoint/{audio}/{row['t_start']}/{row['text']}"))
        record = DecisionSchema.model_validate({**row, "id": key, "source_recording": audio, "status": "active"})
        if not session.get(Spot, record.spot_id) or not record.entity_refs or any(
            session.get(EquipmentTag, tag) is None for tag in record.entity_refs
        ):
            raise ValueError("The proposed decision references an unknown spot or equipment tag.")
        prior = session.get(Decision, record.supersedes_id) if record.supersedes_id else None
        if record.supersedes_id and (prior is None or not set(record.entity_refs).intersection(prior.entity_refs)):
            raise ValueError("The superseded decision must refer to the same equipment.")
        current = session.get(Decision, key)
        if current is None:
            try:
                with session.begin_nested():
                    current = Decision(**record.model_dump())
                    session.add(current)
                    session.flush()
                    if prior:
                        prior.status = "superseded"
            except IntegrityError:
                current = session.get(Decision, key)
                if current is None:
                    raise
        result.append(_detail(session, current))
    return result
