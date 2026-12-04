from dataclasses import dataclass
from typing import Protocol

from ..schemas import Observation


class OCRReader(Protocol):
    def read(self, source_id: str) -> tuple[Observation, ...]: ...


class DocumentExtractor(Protocol):
    def extract(self, source_id: str, text: tuple[Observation, ...]) -> tuple[Observation, ...]: ...


class ObjectCounter(Protocol):
    def count(self, source_id: str) -> tuple[Observation, ...]: ...


class SpeechRecognizer(Protocol):
    def transcribe(self, source_id: str) -> tuple[Observation, ...]: ...


class ImageQualityReader(Protocol):
    def observe(self, source_id: str) -> tuple[Observation, ...]: ...


@dataclass(frozen=True)
class ImageInspection:
    source_image_id: str
    observations: tuple[Observation, ...]
    abstain_reason: str | None = None
    next_step: str | None = None

    @property
    def usable(self) -> bool:
        return self.abstain_reason is None
