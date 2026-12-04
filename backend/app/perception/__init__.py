"""Offline perception providers and the quality-gated image entry point."""

from dataclasses import dataclass

from ..config import Settings, get_settings
from .asr import FixtureASR
from .base import DocumentExtractor, ImageInspection, ImageQualityReader, ObjectCounter, OCRReader, SpeechRecognizer
from .counter import FixtureCounter
from .extraction import FixtureDocumentExtractor
from .fixtures import FixtureNotFoundError, FixtureStore
from .ocr import FixtureOCR
from .quality import FixtureQuality, assess_quality


MIN_OCR_CONFIDENCE = 0.90


@dataclass
class Perception:
    ocr: OCRReader
    extractor: DocumentExtractor
    counter: ObjectCounter
    asr: SpeechRecognizer
    quality: ImageQualityReader

    def inspect_image(self, source_id: str) -> ImageInspection:
        """Keep the source observations for audit, and stop extraction on a quality abstention."""
        try:
            quality_readings = self.quality.observe(source_id)
        except FixtureNotFoundError:
            return ImageInspection(source_id, (), "UNKNOWN_IMAGE", "Select a photo from the project kit.")

        quality = assess_quality(source_id, quality_readings)
        if not quality.usable:
            return quality

        text = self.ocr.read(source_id)
        if any(reading.confidence < MIN_OCR_CONFIDENCE for reading in text):
            return ImageInspection(
                source_id, quality.observations + text, "LOW_OCR_CONFIDENCE",
                "Retake a close-up with all letters and numbers in focus.",
            )
        fields = self.extractor.extract(source_id, text) if text else ()
        counts = self.counter.count(source_id)
        readings = quality.observations + text + fields + counts
        if not fields and not counts:
            return ImageInspection(
                source_id, readings, "NO_IMAGE_READINGS",
                "Capture the nameplate, packing slip, or unloading frame again.",
            )
        return ImageInspection(source_id, readings)


def get_perception(settings: Settings | None = None) -> Perception:
    settings = settings if settings is not None else get_settings()
    if not settings.fixture_mode:
        raise NotImplementedError("Live perception is unavailable. Set FIXTURE_MODE=1 to use the project kit.")
    store = FixtureStore(settings.kit_path)
    return Perception(
        ocr=FixtureOCR(store), extractor=FixtureDocumentExtractor(store),
        counter=FixtureCounter(store), asr=FixtureASR(store), quality=FixtureQuality(store),
    )
