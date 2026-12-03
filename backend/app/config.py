import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KIT = ROOT / "data" / "sample_project"
DEFAULT_DATABASE_URL = f"sqlite:///{(ROOT / 'data' / 'holdpoint.db').as_posix()}"


@dataclass(frozen=True)
class Settings:
    database_url: str = DEFAULT_DATABASE_URL
    fixture_mode: bool = True
    anthropic_model: str | None = None
    kit_path: Path = DEFAULT_KIT


def get_settings() -> Settings:
    load_dotenv(ROOT / ".env")
    fixture_mode = os.getenv("FIXTURE_MODE", "1")
    if fixture_mode not in {"0", "1"}:
        raise ValueError("FIXTURE_MODE must be 0 or 1")
    return Settings(
        database_url=os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL),
        fixture_mode=fixture_mode == "1",
        anthropic_model=os.getenv("ANTHROPIC_MODEL") or None,
    )
