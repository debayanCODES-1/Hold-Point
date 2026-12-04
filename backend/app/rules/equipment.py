from datetime import UTC

from ..resolver import normalize
from .registry import Receipt, RuleResult


def po_receipt(line):
    return Receipt("po_line", line.po, f"Line {line.line}",
                   f"{line.item} · {line.description} · {line.model} · ordered {line.qty} · {line.dest_spot_id}")


def equipment_rules(fields, tag, line, submittals, activities, spot, checked_at, overrides, photo, drawing):
    evidence = (photo, drawing) + ((po_receipt(line),) if line else ())
    approved = [row for row in submittals if row.status.lower() == "approved"]
    sub_receipts = tuple(Receipt("submittal", row.id, f"{row.po} / line {row.line}",
                                 f"{row.model} · {row.status} · {row.approved_spot_id or 'project-wide'}")
                         for row in submittals)
    identity_evidence = evidence + sub_receipts
    checks = []
    for observed, expected, code in (
        ("tag", [tag.tag], "TAG_MISMATCH"),
        ("model", [tag.model] + ([line.model] if line else []) + [row.model for row in approved], "MODEL_MISMATCH"),
        ("serial", [tag.serial_expected] if tag.serial_expected else [], "SERIAL_MISMATCH"),
    ):
        value = fields.get(observed)
        mismatches = [model for model in expected if value and normalize(value) != normalize(model)]
        if mismatches:
            checks.append(RuleResult("identity", "FAIL", code,
                                     f"Observed {observed} {value}. The record specifies {mismatches[0]}.",
                                     identity_evidence))
    if not checks:
        if not line or not approved or not fields.get("model") or (tag.serial_expected and not fields.get("serial")):
            checks.append(RuleResult("identity", "UNVERIFIABLE", "INCOMPLETE_IDENTITY",
                                     "Equipment identity could not be confirmed against the approved records.",
                                     identity_evidence, "Capture the complete nameplate and confirm the approved PO and submittal."))
        else:
            checks.append(RuleResult("identity", "PASS", "IDENTITY_MATCH",
                                     f"{tag.tag} matches the approved {tag.model} nameplate.", identity_evidence))

    planned = {tag.spot_id}
    if line:
        planned.add(line.dest_spot_id)
    planned.update(row.approved_spot_id for row in approved if row.approved_spot_id)
    if overrides:
        record = overrides[0]
        audio = Receipt("recording", record["source_recording"],
                        f'{record["t_start"]:.3f}–{record["t_end"]:.3f} s', record["text"], record["source_recording"])
        checks.append(RuleResult("decision_conflict", "UNVERIFIABLE", "DECISION_OVERRIDES_RECORD",
                                 f"A recorded decision places {tag.tag} at {record['spot_id']}. The project records still disagree.",
                                 evidence + (audio,), "Confirm the revised PO, drawing, and schedule before installation."))
    elif planned != {spot.id}:
        checks.append(RuleResult("location", "FAIL", "LOCATION_MISMATCH",
                                 f"{tag.tag} is anchored at {spot.name}. The records designate {', '.join(sorted(planned))}.",
                                 evidence + sub_receipts))
    else:
        checks.append(RuleResult("location", "PASS", "LOCATION_MATCH", f"{tag.tag} is anchored at its designated spot.", evidence))

    active = [row for row in activities if row.start.replace(tzinfo=UTC) <= checked_at <= row.end.replace(tzinfo=UTC)]
    schedule_receipts = tuple(Receipt("schedule", row.id, f"{row.start.isoformat()} / {row.end.isoformat()}",
                                      f"{row.name} · {row.spot_id}") for row in activities)
    if any(row.spot_id == spot.id for row in active):
        checks.append(RuleResult("schedule", "PASS", "EQUIPMENT_MATCH",
                                 f"{tag.tag} matches the installation records for {spot.name}.", evidence + schedule_receipts))
    elif overrides:
        checks.append(RuleResult("schedule", "UNVERIFIABLE", "SCHEDULE_REVISION_PENDING",
                                 "The recorded change needs an updated installation schedule.", evidence + schedule_receipts,
                                 "Confirm the revised installation window."))
    elif active:
        checks.append(RuleResult("schedule", "FAIL", "SCHEDULE_LOCATION_MISMATCH",
                                 f"The scheduled {tag.tag} installation is at another spot.", evidence + schedule_receipts))
    else:
        checks.append(RuleResult("schedule", "UNVERIFIABLE", "NO_SCHEDULE_ACTIVITY",
                                 "No installation activity covers this tag at the fixture time.", evidence + schedule_receipts,
                                 "Confirm the current installation window with scheduling."))
    return checks
