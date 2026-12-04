from dataclasses import dataclass

from ..schemas import Observation
from .fixture_text import OCR_FIELD_KINDS, fixture_ocr_text
from .fixtures import FixtureStore


@dataclass
class FixtureOCR:
    store: FixtureStore

    def read(self, source_id: str) -> tuple[Observation, ...]:
        records = self.store.read(source_id, OCR_FIELD_KINDS | {"ocr_text"}, media="photos")
        text = tuple(record for record in records if record.kind == "ocr_text")
        if text:
            return text
        # Phase 1 kits shipped pre-labelled fields before separate OCR text was recorded.
        return tuple(fixture_ocr_text(record) for record in records)
