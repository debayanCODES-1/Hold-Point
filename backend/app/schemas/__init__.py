from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints, model_validator


NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Confidence = Annotated[float, Field(ge=0, le=1)]
Pixel = Annotated[int, Field(ge=0)]


class Schema(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid", frozen=True)


class EvidenceKind(StrEnum):
    PO_LINE = "po_line"
    DRAWING = "drawing"
    SCHEDULE = "schedule"
    SUBMITTAL = "submittal"
    RECORDING = "recording"
    PHOTO = "photo"
    STORAGE = "storage"


class VerdictOutcome(StrEnum):
    GO = "GO"
    STOP = "STOP"
    UNVERIFIABLE = "UNVERIFIABLE"


class Evidence(Schema):
    id: NonEmptyText
    verdict_id: NonEmptyText
    kind: EvidenceKind
    ref: NonEmptyText
    locator: NonEmptyText
    excerpt: NonEmptyText
    crop_path: str | None = None


class Verdict(Schema):
    id: NonEmptyText
    check_type: NonEmptyText
    result: VerdictOutcome
    reason_code: NonEmptyText
    reason_text: NonEmptyText
    confidence: Confidence
    abstain_reason: NonEmptyText | None = None
    next_step: NonEmptyText | None = None
    created_at: datetime
    evidence: Annotated[tuple[Evidence, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def validate_receipts(self) -> "Verdict":
        if any(receipt.verdict_id != self.id for receipt in self.evidence):
            raise ValueError("Each evidence record must belong to this verdict")
        if self.result == VerdictOutcome.UNVERIFIABLE:
            if self.abstain_reason is None or self.next_step is None:
                raise ValueError("Unverifiable verdicts need an abstain reason and next step")
        elif self.abstain_reason is not None:
            raise ValueError("Only unverifiable verdicts can carry an abstain reason")
        return self


class Observation(Schema):
    id: NonEmptyText
    kind: NonEmptyText
    value: JsonValue
    confidence: Confidence
    source_image_id: NonEmptyText
    bbox: tuple[Pixel, Pixel, Pixel, Pixel] | None = None
    t: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None = None
    raw: dict[str, JsonValue] = Field(default_factory=dict)


class Decision(Schema):
    id: NonEmptyText
    text: NonEmptyText
    spot_id: str | None = None
    entity_refs: list[NonEmptyText]
    source_recording: NonEmptyText
    t_start: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    t_end: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    speaker_role: NonEmptyText
    supersedes_id: str | None = None
    status: NonEmptyText

    @model_validator(mode="after")
    def validate_timestamps(self) -> "Decision":
        if self.t_end <= self.t_start:
            raise ValueError("Decision end must follow its start")
        return self
