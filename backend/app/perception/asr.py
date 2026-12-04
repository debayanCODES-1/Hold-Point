from dataclasses import dataclass

from ..schemas import Observation
from .fixtures import FixtureStore


@dataclass
class FixtureASR:
    store: FixtureStore

    def transcribe(self, source_id: str) -> tuple[Observation, ...]:
        return self.store.read(source_id, {"transcript"}, media="audio")
