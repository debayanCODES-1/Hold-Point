from dataclasses import dataclass

from ..schemas import Observation
from .fixtures import FixtureStore


@dataclass
class FixtureCounter:
    store: FixtureStore

    def count(self, source_id: str) -> tuple[Observation, ...]:
        return self.store.read(source_id, {"counts"}, media="photos")
