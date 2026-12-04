from collections.abc import Collection
from pathlib import Path
from typing import Literal

from pydantic import TypeAdapter, ValidationError

from ...schemas import Observation


Media = Literal["photos", "audio"]
_MANIFEST = TypeAdapter(dict[str, tuple[Observation, ...]])


class FixtureNotFoundError(LookupError):
    """The requested source has no entry in the selected fixture manifest."""


class FixtureDataError(ValueError):
    """A shipped fixture is missing or inconsistent with its source."""


class FixtureStore:
    def __init__(self, kit_path: Path):
        self._kit_path = kit_path.resolve()
        self._indexes: dict[str, dict[str, tuple[Observation, ...]]] = {}
        seen_ids: set[str] = set()
        for media in ("photos", "audio"):
            manifest = self._kit_path / "fixtures" / f"{media}.json"
            try:
                index = _MANIFEST.validate_json(manifest.read_bytes())
            except (OSError, ValidationError) as error:
                raise FixtureDataError(f"Cannot read the {media} fixture manifest") from error

            for source_id, observations in index.items():
                relative = Path(source_id)
                if relative.parts[:1] != (media,) or ".." in relative.parts or ":" in source_id:
                    raise FixtureDataError(f"Invalid source ID in the {media} fixture manifest")
                for observation in observations:
                    if observation.source_image_id != source_id:
                        raise FixtureDataError(f"Observation {observation.id} has a mismatched source ID")
                    if observation.id in seen_ids:
                        raise FixtureDataError(f"Duplicate observation ID {observation.id}")
                    seen_ids.add(observation.id)
            self._indexes[media] = index

    def read(
        self, source_id: str, kinds: Collection[str], *, media: Media
    ) -> tuple[Observation, ...]:
        try:
            observations = self._indexes[media][source_id]
        except KeyError as error:
            raise FixtureNotFoundError(f"Unknown {media} fixture: {source_id}") from error

        asset = (self._kit_path / source_id).resolve()
        if not asset.is_relative_to(self._kit_path / media) or not asset.is_file():
            raise FixtureDataError(f"Missing or invalid fixture asset: {source_id}")

        # Nested JSON values are mutable even on a frozen Pydantic model.
        return tuple(item.model_copy(deep=True) for item in observations if item.kind in kinds)
