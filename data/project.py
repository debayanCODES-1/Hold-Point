from random import Random
from uuid import UUID

from backend.app.qr import encode_anchor


SEED = 450
PROJECT_NAME = "Northbank Hospital East Wing"
PROJECT_DATE = "2026-05-14"
FIXTURE_TIME = f"{PROJECT_DATE}T10:45:00+00:00"
PRINTABLE_SPOTS = ("gate-a", "warehouse-c01", "warehouse-c02", "l3-plant", "l4-plant", "l3-corridor")


def make_spots() -> list[dict]:
    definitions = [
        ("east-wing", PROJECT_NAME, "site", None),
        ("gate-a", "Gate A", "ground", "east-wing"),
        ("warehouse", "Warehouse", "ground", "east-wing"),
        ("l3", "Level 3", "L3", "east-wing"),
        ("l4", "Level 4", "L4", "east-wing"),
        ("l3-plant", "L3 Plant Room", "L3", "l3"),
        ("l4-plant", "L4 Plant Room", "L4", "l4"),
        ("l3-corridor", "L3 Corridor", "L3", "l3"),
    ]
    definitions.extend(
        (f"warehouse-c{bay:02}", f"Warehouse Bay C-{bay:02}", "ground", "warehouse")
        for bay in range(1, 21)
    )
    return [
        {"id": spot, "name": name, "level": level, "parent_id": parent, "anchor_code": encode_anchor(spot)}
        for spot, name, level, parent in definitions
    ]


CATALOG = (
    (("Water-cooled chiller", "YK-450-A", 1), ("Water-cooled chiller", "YK-450-AX", 1),
     ("Isolation valve", "IV-100", 5), ("Vibration mount", "VM-24", 8), ("Flow switch", "FS-08", 2)),
    (("Supply air handler", "AHU-S36", 2), ("Return air handler", "AHU-R24", 2),
     ("Filter cassette", "FC-600", 8), ("Roof curb", "RC-900", 2), ("Flexible duct collar", "FDC-12", 6)),
    (("Fire damper", "FD-24", 12), ("Fire damper actuator", "FDA-24", 4),
     ("Fire damper", "FD-18", 8), ("Access door", "AD-18", 6), ("Smoke damper", "SD-36", 5)),
    (("Conduit carton", "EMT-25", 5), ("Conduit coupling carton", "EC-25", 6),
     ("Conduit carton", "EMT-32", 14), ("Connector carton", "CC-32", 12), ("Pull box", "PB-12", 10)),
    (("Variable-speed circulation pump", "PMP-VS80", 2), ("Circulation pump", "PMP-CS40", 2),
     ("Check valve", "CV-65", 5), ("Pump strainer", "PS-80", 8), ("Pressure gauge", "PG-16", 6)),
    (("Steel pipe bundle", "SP-100", 4), ("Steel elbow carton", "SE-100", 5),
     ("Steel pipe bundle", "SP-80", 12), ("Steel flange carton", "SF-80", 8), ("Gasket carton", "GK-80", 7)),
    (("Balancing valve", "BV-65", 4), ("Globe valve", "GV-40", 5),
     ("Butterfly valve", "BF-100", 8), ("Ball valve", "BL-32", 6), ("Valve actuator", "VA-24", 9)),
    (("Copper pipe bundle", "CP-22", 5), ("Copper elbow carton", "CE-22", 6),
     ("Copper tee carton", "CT-28", 5), ("Pipe hanger carton", "PH-28", 7), ("Pipe sleeve", "PVS-50", 8)),
)


def make_records(seed: int) -> tuple[dict, list[dict]]:
    rng = Random(seed)
    carrier_id = str(UUID(int=rng.getrandbits(128), version=4))
    scanner_id = str(UUID(int=rng.getrandbits(128), version=4))
    equipment = [
        {"tag": "CH-03", "model": "YK-450-A", "serial_expected": "NB-CH03-6217",
         "drawing_sheet": "M-301", "grid": "B2", "spot_id": "l3-plant"},
        {"tag": "CH-04", "model": "YK-450-AX", "serial_expected": "NB-CH04-6218",
         "drawing_sheet": "M-401", "grid": "C3", "spot_id": "l4-plant"},
    ]
    records = {
        "spots": make_spots(), "equipment_tags": equipment, "po_lines": [],
        "deliveries": [], "delivery_lines": [], "submittals": [], "storage_records": [],
        "schedule_activities": [
            {"id": "ACT-040", "spot_id": "l4-plant", "tag": None, "name": "Clear chiller access",
             "start": f"{PROJECT_DATE}T08:00:00+00:00", "end": f"{PROJECT_DATE}T09:30:00+00:00",
             "predecessor_id": None},
            {"id": "ACT-043", "spot_id": "l3-plant", "tag": "CH-03", "name": "Set CH-03",
             "start": f"{PROJECT_DATE}T10:00:00+00:00", "end": f"{PROJECT_DATE}T12:00:00+00:00",
             "predecessor_id": None},
            {"id": "ACT-044", "spot_id": "l4-plant", "tag": "CH-04", "name": "Set CH-04",
             "start": f"{PROJECT_DATE}T10:00:00+00:00", "end": f"{PROJECT_DATE}T12:00:00+00:00",
             "predecessor_id": "ACT-040"},
        ],
    }
    delivery_captures = []
    for order, products in enumerate(CATALOG, 1):
        po = f"PO-26{order:03}"
        delivery_id = f"DEL-{order:03}"
        lines = []
        for line, (description, model, qty) in enumerate(products, 1):
            item = f"ITEM-{(order - 1) * len(products) + line:03}"
            tag = equipment[line - 1] if order == 1 and line <= len(equipment) else None
            destination = tag["spot_id"] if tag else ("l3-corridor" if order in {3, 4} else "l4-plant")
            key = {"po": po, "line": line}
            records["po_lines"].append({
                **key, "item": item, "description": description, "model": model, "qty": qty,
                "dest_spot_id": destination, "tag": tag["tag"] if tag else None,
            })
            records["submittals"].append({
                **key, "id": f"SUB-{order:03}-{line}", "model": model, "status": "approved",
                "approved_spot_id": destination if tag else None,
            })
            received_qty = 10 if (order, line) == (3, 1) else qty
            if item not in {"ITEM-021", "ITEM-039"}:
                records["storage_records"].append({
                    **key, "item": item, "bay_spot_id": f"warehouse-c{rng.randint(1, 20):02}",
                    "qty": received_qty, "scanned_at": f"{PROJECT_DATE}T09:{order:02}:{line:02}+00:00",
                    "scanner_device_id": scanner_id,
                })
            if order <= 6 and line <= 2:
                records["delivery_lines"].append({**key, "delivery_id": delivery_id, "qty_recv": received_qty})
                lines.append({
                    "line": line, "description": description, "shipped_qty": qty, "counted_qty": received_qty,
                    "model": "PMP-VS65" if (order, line) == (5, 1) else model,
                })
        if lines:
            records["deliveries"].append({
                "id": delivery_id, "po": po, "date": PROJECT_DATE, "carrier_device_id": carrier_id,
            })
            delivery_captures.append({"id": delivery_id, "po": po, "lines": lines})
    return records, delivery_captures
