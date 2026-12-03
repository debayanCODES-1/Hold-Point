import json
from datetime import date, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from .config import get_settings
from .db import Base, make_engine
from .models import (
    Delivery,
    DeliveryLine,
    EquipmentTag,
    POLine,
    ScheduleActivity,
    Spot,
    StorageRecord,
    Submittal,
)


def seed_project(database_url: str, kit_path: Path) -> dict[str, int]:
    with (kit_path / "records" / "project.json").open(encoding="utf-8") as stream:
        records = json.load(stream)

    for row in records["deliveries"]:
        row["date"] = date.fromisoformat(row["date"])
    for row in records["schedule_activities"]:
        row["start"] = datetime.fromisoformat(row["start"])
        row["end"] = datetime.fromisoformat(row["end"])
    for row in records["storage_records"]:
        row["scanned_at"] = datetime.fromisoformat(row["scanned_at"])

    engine = make_engine(database_url)
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session, session.begin():
            # Parent rows precede their children in the generated project.
            for row in records["spots"]:
                session.merge(Spot(**row))
                session.flush()

            groups = (
                (EquipmentTag, "equipment_tags"),
                (POLine, "po_lines"),
                (Delivery, "deliveries"),
                (DeliveryLine, "delivery_lines"),
                (Submittal, "submittals"),
                (StorageRecord, "storage_records"),
            )
            for model, key in groups:
                for row in records[key]:
                    session.merge(model(**row))
                session.flush()

            for row in records["schedule_activities"]:
                session.merge(ScheduleActivity(**row))
                session.flush()
    finally:
        engine.dispose()

    return {key: len(value) for key, value in records.items()}


def main() -> None:
    settings = get_settings()
    counts = seed_project(settings.database_url, settings.kit_path)
    print("Seeded " + ", ".join(f"{count} {key}" for key, count in counts.items()))


if __name__ == "__main__":
    main()
