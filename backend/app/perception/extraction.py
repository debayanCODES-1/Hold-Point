from dataclasses import dataclass

from ..schemas import Observation
from .fixture_text import OCR_FIELD_KINDS, fixture_ocr_text, ocr_text_id
from .fixtures import FixtureStore


@dataclass
class FixtureDocumentExtractor:
    store: FixtureStore

    def extract(self, source_id: str, text: tuple[Observation, ...]) -> tuple[Observation, ...]:
        """Replay parsed fields for the supplied OCR receipts from this source."""
        if any(row.kind != "ocr_text" or row.source_image_id != source_id for row in text):
            raise ValueError("The extractor requires OCR text from the specified source")
        by_id = {reading.id: reading for reading in text}
        records = self.store.read(source_id, OCR_FIELD_KINDS | {"ocr_text"}, media="photos")
        stored_text = {row.id: row for row in records if row.kind == "ocr_text"}
        extracted = []
        for field in records:
            if field.kind not in OCR_FIELD_KINDS:
                continue
            reading = by_id.get(ocr_text_id(field.id))
            if reading is None:
                continue
            expected = stored_text.get(reading.id) if stored_text else fixture_ocr_text(field)
            if expected is None or expected.value != reading.value:
                raise ValueError("The OCR text differs from the recorded fixture receipt")
            extracted.append(field.model_copy(update={
                "confidence": min(reading.confidence, expected.confidence, field.confidence),
                "raw": {**field.raw, "ocr_observation_id": reading.id},
            }))
        return tuple(extracted)
