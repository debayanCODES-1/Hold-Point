import datetime as dt

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db import Base


class Spot(Base):
    __tablename__ = "spots"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    level: Mapped[str] = mapped_column(String(32), index=True)
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("spots.id"), index=True)
    anchor_code: Mapped[str] = mapped_column(String(100), unique=True, index=True)


class POLine(Base):
    __tablename__ = "po_lines"
    __table_args__ = (CheckConstraint("qty > 0"),)

    po: Mapped[str] = mapped_column(String(64), primary_key=True)
    line: Mapped[int] = mapped_column(primary_key=True)
    item: Mapped[str] = mapped_column(String(80), index=True)
    description: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(String(100), index=True)
    qty: Mapped[int]
    dest_spot_id: Mapped[str] = mapped_column(ForeignKey("spots.id"), index=True)
    tag: Mapped[str | None] = mapped_column(ForeignKey("equipment_tags.tag"), index=True)


class Delivery(Base):
    __tablename__ = "deliveries"
    __table_args__ = (UniqueConstraint("id", "po"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    po: Mapped[str] = mapped_column(String(64), index=True)
    date: Mapped[dt.date] = mapped_column(index=True)
    carrier_device_id: Mapped[str] = mapped_column(String(36))


class DeliveryLine(Base):
    __tablename__ = "delivery_lines"
    __table_args__ = (
        ForeignKeyConstraint(["delivery_id", "po"], ["deliveries.id", "deliveries.po"]),
        ForeignKeyConstraint(["po", "line"], ["po_lines.po", "po_lines.line"]),
        CheckConstraint("qty_recv >= 0"),
        Index("ix_delivery_lines_po_line", "po", "line"),
    )

    delivery_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    po: Mapped[str] = mapped_column(String(64), primary_key=True)
    line: Mapped[int] = mapped_column(primary_key=True)
    qty_recv: Mapped[int]


class Submittal(Base):
    __tablename__ = "submittals"
    __table_args__ = (
        ForeignKeyConstraint(["po", "line"], ["po_lines.po", "po_lines.line"]),
        Index("ix_submittals_po_line", "po", "line"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    po: Mapped[str] = mapped_column(String(64))
    line: Mapped[int]
    model: Mapped[str] = mapped_column(String(100), index=True)
    status: Mapped[str] = mapped_column(String(24))
    approved_spot_id: Mapped[str | None] = mapped_column(ForeignKey("spots.id"), index=True)


class EquipmentTag(Base):
    __tablename__ = "equipment_tags"

    tag: Mapped[str] = mapped_column(String(64), primary_key=True)
    model: Mapped[str] = mapped_column(String(100), index=True)
    serial_expected: Mapped[str | None] = mapped_column(String(100), index=True)
    drawing_sheet: Mapped[str] = mapped_column(String(64), index=True)
    grid: Mapped[str] = mapped_column(String(24))
    spot_id: Mapped[str] = mapped_column(ForeignKey("spots.id"), index=True)


class ScheduleActivity(Base):
    __tablename__ = "schedule_activities"
    __table_args__ = (CheckConstraint('"end" >= start'),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    spot_id: Mapped[str] = mapped_column(ForeignKey("spots.id"), index=True)
    tag: Mapped[str | None] = mapped_column(ForeignKey("equipment_tags.tag"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    start: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), index=True)
    end: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    predecessor_id: Mapped[str | None] = mapped_column(
        ForeignKey("schedule_activities.id"), index=True
    )


class StorageRecord(Base):
    __tablename__ = "storage_records"
    __table_args__ = (
        ForeignKeyConstraint(["po", "line"], ["po_lines.po", "po_lines.line"]),
        CheckConstraint("qty >= 0"),
        Index("ix_storage_records_item_scanned_at", "item", "scanned_at"),
        Index("ix_storage_records_po_line", "po", "line"),
    )

    item: Mapped[str] = mapped_column(String(80), primary_key=True)
    po: Mapped[str] = mapped_column(String(64), primary_key=True)
    line: Mapped[int] = mapped_column(primary_key=True)
    bay_spot_id: Mapped[str] = mapped_column(ForeignKey("spots.id"), primary_key=True, index=True)
    qty: Mapped[int]
    scanned_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    scanner_device_id: Mapped[str] = mapped_column(String(36))


class Decision(Base):
    __tablename__ = "decisions"
    __table_args__ = (CheckConstraint("t_start >= 0 AND t_end > t_start"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    text: Mapped[str] = mapped_column(Text)
    spot_id: Mapped[str | None] = mapped_column(ForeignKey("spots.id"), index=True)
    entity_refs: Mapped[list[str]] = mapped_column(JSON)
    source_recording: Mapped[str] = mapped_column(String(255), index=True)
    t_start: Mapped[float]
    t_end: Mapped[float]
    speaker_role: Mapped[str] = mapped_column(String(64))
    supersedes_id: Mapped[str | None] = mapped_column(ForeignKey("decisions.id"), index=True)
    status: Mapped[str] = mapped_column(String(32), index=True)


class Observation(Base):
    __tablename__ = "observations"
    __table_args__ = (CheckConstraint("confidence >= 0 AND confidence <= 1"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(64), index=True)
    value: Mapped[object] = mapped_column(JSON)
    confidence: Mapped[float]
    source_image_id: Mapped[str] = mapped_column(String(255), index=True)
    bbox: Mapped[list[int] | None] = mapped_column(JSON(none_as_null=True))
    t: Mapped[float | None]
    raw: Mapped[dict] = mapped_column(JSON)


class Verdict(Base):
    __tablename__ = "verdicts"
    __table_args__ = (
        CheckConstraint("result IN ('GO', 'STOP', 'UNVERIFIABLE')"),
        CheckConstraint("confidence >= 0 AND confidence <= 1"),
        CheckConstraint(
            "(result = 'UNVERIFIABLE' AND abstain_reason IS NOT NULL AND next_step IS NOT NULL)"
            " OR (result <> 'UNVERIFIABLE' AND abstain_reason IS NULL)"
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    check_type: Mapped[str] = mapped_column(String(64), index=True)
    result: Mapped[str] = mapped_column(String(16), index=True)
    reason_code: Mapped[str] = mapped_column(String(64))
    reason_text: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float]
    abstain_reason: Mapped[str | None] = mapped_column(String(64))
    next_step: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), index=True)
    evidence: Mapped[list["Evidence"]] = relationship(back_populates="verdict", lazy="selectin")


class Evidence(Base):
    __tablename__ = "evidence"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('po_line', 'drawing', 'schedule', 'submittal', 'recording', 'photo', 'storage')"
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    verdict_id: Mapped[str] = mapped_column(ForeignKey("verdicts.id"), index=True)
    kind: Mapped[str] = mapped_column(String(24))
    ref: Mapped[str] = mapped_column(String(255), index=True)
    locator: Mapped[str] = mapped_column(String(255))
    excerpt: Mapped[str] = mapped_column(Text)
    crop_path: Mapped[str | None] = mapped_column(String(255))
    verdict: Mapped[Verdict] = relationship(back_populates="evidence")
