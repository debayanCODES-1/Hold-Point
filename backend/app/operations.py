"""Transactional application services for the offline project."""

import json
import re
from datetime import datetime
from uuid import NAMESPACE_URL, uuid4, uuid5

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import models
from .audit import ActionRecord, AuditBase, persist_check, read_check
from .db import make_engine
from .ledger import ingest_decisions, list_decisions, matching_overrides
from .perception import get_perception
from .qr import decode_anchor
from .resolver import resolve_equipment, resolve_item
from .rules.equipment import equipment_rules, po_receipt
from .rules.quantity import delivery_rules
from .rules.registry import Receipt, RuleResult


def _anchor(session, code):
    key = decode_anchor(code or "")
    spot = session.get(models.Spot, key) if key else None
    if not spot or spot.anchor_code != code:
        evidence = Receipt("photo", "Spot anchor", "QR scan", "No registered spot matched a valid QR checksum.")
        return None, RuleResult("anchor", "UNVERIFIABLE", "NO_ANCHOR", "The site spot could not be verified.",
                                (evidence,), "Scan the printed QR at the spot.")
    evidence = Receipt("photo", spot.id, "QR scan", f"{spot.name} · {spot.anchor_code}")
    return spot, RuleResult("anchor", "PASS", "ANCHOR_MATCH", f"QR resolved to {spot.name}.", (evidence,))


def _photo(inspection):
    if not inspection.observations:
        return Receipt("photo", "Capture request", "Image lookup", "No usable project image reading was found.")
    rows = inspection.observations
    source = rows[0].source_image_id
    key_fields = [f"{row.kind}: {row.value}" for row in rows if row.kind in {"tag", "model", "serial", "image_quality"}]
    return Receipt("photo", source, "Capture", " · ".join(key_fields) or "Registered project image.", source)


def _capture_issue(inspection):
    return RuleResult("perception", "UNVERIFIABLE", inspection.abstain_reason,
                      {
                          "IMAGE_BLURRED": "Blur obscures the capture.",
                          "IMAGE_GLARE": "Glare obscures the capture.",
                          "LOW_OCR_CONFIDENCE": "The text reading has low confidence.",
                      }.get(inspection.abstain_reason, "This capture could not be verified."),
                      (_photo(inspection),), inspection.next_step)


class Operations:
    def __init__(self, settings):
        self.settings = settings
        self.perception = get_perception(settings)
        self.manifest = json.loads((settings.kit_path / "manifest.json").read_text(encoding="utf-8"))
        self.clock = datetime.fromisoformat(self.manifest["fixture_time"])
        self.engine = make_engine(settings.database_url)
        AuditBase.metadata.create_all(self.engine)

    def close(self):
        self.engine.dispose()

    def resolve_spot(self, spot_qr):
        with Session(self.engine) as session:
            spot, _ = _anchor(session, spot_qr)
            if spot is None:
                raise ValueError("Scan a registered spot QR with a valid checksum.")
            return {**{column.key: getattr(spot, column.key) for column in spot.__table__.columns},
                    "trace_id": str(uuid4())}

    def equipment(self, spot_qr, image):
        inspection = self.perception.inspect_image(image)
        with Session(self.engine) as session, session.begin():
            spot, anchor = _anchor(session, spot_qr)
            checks = [anchor]
            resolution = {"spot_id": spot.id if spot else None}
            fields = {row.kind: row.value for row in inspection.observations if row.kind in {"tag", "model", "serial"}}
            if not inspection.usable:
                checks.append(_capture_issue(inspection))
            elif spot:
                equipment = session.scalars(select(models.EquipmentTag)).all()
                tag, issue, candidates = resolve_equipment(fields, equipment)
                resolution.update(tag=tag.tag if tag else None, candidates=candidates)
                if issue:
                    checks.append(RuleResult("identity", "UNVERIFIABLE", issue,
                                             "The nameplate could not be linked to a single equipment record.",
                                             (_photo(inspection),), "Capture the full tag, model, and serial number."))
                else:
                    lines = session.scalars(select(models.POLine).where(models.POLine.tag == tag.tag)).all()
                    line = lines[0] if len(lines) == 1 else None
                    subs = session.scalars(select(models.Submittal).where(
                        models.Submittal.po == line.po, models.Submittal.line == line.line)).all() if line else []
                    activities = session.scalars(select(models.ScheduleActivity).where(models.ScheduleActivity.tag == tag.tag)).all()
                    drawing = Receipt("drawing", tag.drawing_sheet, tag.grid, f"{tag.tag} · {tag.model} · {tag.spot_id}",
                                      self.manifest["drawings"].get(tag.drawing_sheet, {}).get("path"))
                    overrides = matching_overrides(session, tag.tag, spot.id)
                    checks.extend(equipment_rules(fields, tag, line, subs, activities, spot, self.clock,
                                                  overrides, _photo(inspection), drawing))
            return persist_check(session, "equipment", checks, inspection.observations, resolution)

    def delivery(self, spot_qr, packing_slip_image, frames):
        slip_image = self.perception.inspect_image(packing_slip_image)
        captures = [self.perception.inspect_image(source) for source in dict.fromkeys(frames or ())]
        observations = [*slip_image.observations, *(row for frame in captures for row in frame.observations)]
        slip = next((row.value for row in slip_image.observations if row.kind == "packing_slip"), {})
        with Session(self.engine) as session, session.begin():
            spot, anchor = _anchor(session, spot_qr)
            base = [anchor]
            if not slip_image.usable:
                base.append(_capture_issue(slip_image))
            if not slip or not slip.get("lines"):
                if slip_image.usable:
                    base.append(RuleResult("perception", "UNVERIFIABLE", "MISSING_PACKING_SLIP",
                                           "A packing slip could not be read from this image.", (_photo(slip_image),),
                                           "Capture the packing slip with its PO and line numbers visible."))
                verdicts = [persist_check(session, "delivery", base, observations, {"spot_id": spot.id if spot else None})]
                return self._delivery_response(verdicts)
            delivery = session.get(models.Delivery, slip["delivery_id"])
            counts, count_issue = self._frame_counts(captures, slip["delivery_id"])
            evidence = (_photo(slip_image), *(_photo(capture) for capture in captures))
            verdicts = []
            for row in slip["lines"]:
                checks = list(base)
                resolution = {"spot_id": spot.id if spot else None, "delivery_id": slip["delivery_id"],
                              "po": slip["po"], "line": row["line"]}
                line = session.get(models.POLine, (slip["po"], row["line"]))
                booked = session.get(models.DeliveryLine, (slip["delivery_id"], slip["po"], row["line"]))
                if not line or not booked or not delivery or delivery.po != slip["po"]:
                    checks.append(RuleResult("identity", "UNVERIFIABLE", "NO_MATCHING_RECORD",
                                             "This delivery line could not be linked to its receiving and PO records.",
                                             evidence, "Confirm the delivery ID, PO, and line with receiving."))
                elif spot:
                    others = session.execute(select(models.DeliveryLine, models.Delivery).join(
                        models.Delivery, models.Delivery.id == models.DeliveryLine.delivery_id).where(
                        models.DeliveryLine.po == line.po, models.DeliveryLine.line == line.line,
                        models.Delivery.id != delivery.id, models.Delivery.date <= delivery.date)).all()
                    if count_issue:
                        checks.append(count_issue)
                    if any(other.date == delivery.date for _, other in others):
                        checks.append(RuleResult("quantity", "UNVERIFIABLE", "RECEIPT_ORDER_UNKNOWN",
                                                 "Multiple receipts share this date and the receipt order is unknown.",
                                                 evidence + (po_receipt(line),), "Confirm which receipts came before this delivery."))
                        count = None
                    else:
                        count = counts.get(line.line)
                    checks.extend(delivery_rules(line, row, delivery, booked, [receipt for receipt, _ in others],
                                                 count, evidence))
                verdicts.append(persist_check(session, "delivery", checks, observations, resolution))
            return self._delivery_response(verdicts)

    @staticmethod
    def _frame_counts(captures, delivery_id):
        quantities = {}
        for capture in captures:
            if not capture.usable:
                return {}, _capture_issue(capture)
            for row in capture.observations:
                if row.kind != "counts":
                    continue
                receipt = (_photo(capture),)
                # The registered frame includes the printed delivery ID in its fixture key.
                if row.source_image_id != f"photos/{delivery_id.lower()}-counts.png":
                    return {}, RuleResult("quantity", "UNVERIFIABLE", "FRAME_DELIVERY_MISMATCH",
                                          "The count frame belongs to another delivery.", receipt,
                                          "Select the unloading frame for the displayed delivery.")
                if row.confidence < 0.90:
                    return {}, RuleResult("quantity", "UNVERIFIABLE", "LOW_COUNT_CONFIDENCE",
                                          "The unloading count has low confidence.", receipt,
                                          "Retake the entire unloading frame and count each unit.")
                for item in row.value:
                    key, qty = item["line"], item["qty"]
                    if key in quantities and quantities[key] != qty:
                        return {}, RuleResult("quantity", "UNVERIFIABLE", "CONFLICTING_COUNTS",
                                              "Count frames disagree for this line.", receipt,
                                              "Retake the complete load in one frame.")
                    quantities[key] = qty
        return quantities, None

    @staticmethod
    def _delivery_response(verdicts):
        note = "\n".join(item["reason_text"] for item in verdicts if item["result"] != "GO")
        return {"trace_id": verdicts[0]["trace_id"], "verdicts": verdicts, "draft_note": note}

    def whereabouts(self, text, audio=None):
        evidence = [Receipt("storage", "Project inventory", "Item lookup", "Searched PO item, model, tag, and description keys.")]
        observations = ()
        if audio:
            observations = self.perception.asr.transcribe(audio)
            for row in observations:
                for segment in row.value:
                    evidence.append(Receipt("recording", row.source_image_id, f'{segment["t_start"]:.3f}–{segment["t_end"]:.3f} s',
                                            segment["text"], row.source_image_id))
        with Session(self.engine) as session, session.begin():
            lines = session.scalars(select(models.POLine)).all()
            if audio and not text:
                tokens = " ".join(segment["text"] for row in observations for segment in row.value).upper()
                spoken_keys = set(re.findall(r"(?<![\w-])[A-Z0-9]+(?:-[A-Z0-9]+)+(?![\w-])", tokens))
                matches = [line for line in lines if spoken_keys.intersection({line.tag, line.item, line.model})]
                text = matches[0].item if len(matches) == 1 else ""
            line, issue, candidates = resolve_item(text, lines)
            resolution = {"item": line.item if line else None, "candidates": candidates}
            if not line:
                rule = RuleResult("whereabouts", "UNVERIFIABLE", issue, "No single inventory item matched the query.",
                                  tuple(evidence), "Search with the exact item ID, model, or equipment tag.")
            else:
                evidence.append(po_receipt(line))
                records = session.scalars(select(models.StorageRecord).where(models.StorageRecord.item == line.item)
                                          .order_by(models.StorageRecord.scanned_at.desc())).all()
                if not records:
                    rule = RuleResult("whereabouts", "UNVERIFIABLE", "NO_PUTAWAY_RECORD",
                                      f"No putaway record exists for {line.item} ({line.model}).", tuple(evidence),
                                      "Check the receiving area and scan the bay when the item is located.")
                else:
                    newest = [row for row in records if row.scanned_at == records[0].scanned_at]
                    for row in newest:
                        evidence.append(Receipt("storage", row.item, row.scanned_at.isoformat(),
                                                f"{row.qty} units scanned at {row.bay_spot_id} against {row.po} line {row.line}."))
                    bays = {row.bay_spot_id for row in newest}
                    if len(bays) > 1:
                        rule = RuleResult("whereabouts", "UNVERIFIABLE", "AMBIGUOUS_STORAGE", "Latest scans name multiple bays.",
                                          tuple(evidence), "Confirm the bay with a new putaway scan.")
                    else:
                        bay = session.get(models.Spot, newest[0].bay_spot_id)
                        rule = RuleResult("whereabouts", "PASS", "ITEM_LOCATED",
                                          f"{line.item} ({line.model}) was last scanned at {bay.name}.", tuple(evidence))
                        resolution["bay_spot_id"] = bay.id
            result = persist_check(session, "whereabouts", [rule], observations, resolution)
            return {**result, "answer": result["reason_text"]}

    def ingest(self, audio):
        with Session(self.engine) as session, session.begin():
            decisions = ingest_decisions(session, self.perception, audio, self.settings.kit_path)
            return {"trace_id": str(uuid4()), "decisions": decisions}

    def decisions(self):
        with Session(self.engine) as session:
            return {"trace_id": str(uuid4()), "decisions": list_decisions(session)}

    def verdict(self, verdict_id):
        with Session(self.engine) as session:
            return read_check(session, verdict_id)

    def history(self):
        with Session(self.engine) as session:
            ids = session.scalars(select(models.Verdict.id).order_by(models.Verdict.created_at.desc()).limit(100))
            return {"trace_id": str(uuid4()), "verdicts": [read_check(session, key) for key in ids]}

    def action(self, action_type, verdict_id):
        names = {"hold_tag": "Hold tag", "discrepancy_note": "Draft discrepancy note",
                 "rfi_draft": "Draft RFI", "notify": "Notification draft"}
        action_type = action_type.replace("-", "_")
        if action_type not in names:
            raise ValueError("Unsupported action type")
        key = str(uuid5(NAMESPACE_URL, f"holdpoint/{verdict_id}/{action_type}"))
        with Session(self.engine) as session, session.begin():
            existing = session.get(ActionRecord, key)
            if existing:
                return existing.payload
            verdict = read_check(session, verdict_id)
            references = "\n".join(f"• {row['ref']} / {row['locator']} — {row['excerpt']}" for row in verdict["evidence"])
            text = f"{names[action_type]}\n{verdict['result']} · {verdict['reason_text']}\n{references}"
            payload = {"trace_id": verdict["trace_id"], "id": key, "type": action_type, "verdict_id": verdict_id,
                       "text": text, "evidence": verdict["evidence"], "status": "issued" if action_type == "hold_tag" else "draft"}
            try:
                with session.begin_nested():
                    session.add(ActionRecord(id=key, verdict_id=verdict_id, payload=payload))
                    session.flush()
            except IntegrityError:
                existing = session.get(ActionRecord, key)
                if not existing:
                    raise
                return existing.payload
            return payload
