"""Assess whether an image has sufficient quality for further perception."""

from collections.abc import Iterable
from typing import Literal

from ..schemas import Observation
from .base import ImageInspection
from .fixtures import FixtureStore


class FixtureQuality:
    def __init__(self, store: FixtureStore):
        self.store = store

    def observe(self, source_id: str) -> tuple[Observation, ...]:
        return self.store.read(source_id, {"image_quality"}, media="photos")


QualityIssue = Literal["IMAGE_BLURRED", "IMAGE_GLARE", "IMAGE_QUALITY_UNKNOWN"]

_RETAKE_GUIDANCE: dict[QualityIssue, str] = {
    "IMAGE_BLURRED": "Hold the camera steady, tap to focus on the subject, and retake the photo.",
    "IMAGE_GLARE": "Turn off the flash and change the camera angle to remove glare, then retake the photo.",
    "IMAGE_QUALITY_UNKNOWN": "Retake the photo with the entire subject in focus and evenly lit.",
}


def assess_quality(
    source_id: str,
    observations: Iterable[Observation],
    *,
    min_confidence: float = 0.80,
) -> ImageInspection:
    """Require consistent, sufficiently confident quality readings for this image."""
    if not 0 <= min_confidence <= 1:
        raise ValueError("min_confidence must be between zero and one")

    readings = tuple(
        obs for obs in observations
        if obs.kind == "image_quality" and obs.source_image_id == source_id
    )
    reason: QualityIssue | None = "IMAGE_QUALITY_UNKNOWN"
    if readings and all(
        obs.confidence >= min_confidence and obs.value == readings[0].value for obs in readings
    ):
        match readings[0].value:
            case "clear":
                reason = None
            case "blur":
                reason = "IMAGE_BLURRED"
            case "glare":
                reason = "IMAGE_GLARE"
    return ImageInspection(source_id, readings, reason, _RETAKE_GUIDANCE[reason] if reason else None)
