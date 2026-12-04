from pydantic import BaseModel, ValidationError

from ..schemas import NonEmptyText, Observation
from .fixtures import FixtureDataError


OCR_FIELD_KINDS = frozenset({"tag", "model", "serial", "packing_slip"})


class _SlipLine(BaseModel):
    line: int
    model: NonEmptyText
    shipped_qty: int


class _PackingSlip(BaseModel):
    delivery_id: NonEmptyText
    po: NonEmptyText
    lines: list[_SlipLine]


def ocr_text_id(field_id: str) -> str:
    return f"{field_id}-ocr-text"


def fixture_ocr_text(reading: Observation) -> Observation:
    """Render the same OCR text for a freshly generated or older fixture receipt."""
    if reading.kind == "packing_slip":
        try:
            slip = _PackingSlip.model_validate(reading.value, strict=True)
        except ValidationError as error:
            raise FixtureDataError(f"Invalid packing slip fields in {reading.id}") from error
        rows = [f"{slip.delivery_id}  {slip.po}", "LINE  MODEL  SHIPPED"]
        rows.extend(f"{row.line}  {row.model}  {row.shipped_qty}" for row in slip.lines)
        text = "\n".join(rows)
    elif reading.kind in OCR_FIELD_KINDS and isinstance(reading.value, str) and reading.value.strip():
        text = f"{reading.kind.upper()} {reading.value}"
    else:
        raise FixtureDataError(f"Invalid OCR fixture field in {reading.id}")

    return reading.model_copy(deep=True, update={
        "id": ocr_text_id(reading.id),
        "kind": "ocr_text",
        "value": text,
    })
