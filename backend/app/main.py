from uuid import UUID, uuid4

from fastapi import FastAPI

from .config import get_settings
from .schemas import Schema


class HealthResponse(Schema):
    status: str
    fixture_mode: bool
    trace_id: UUID


app = FastAPI(title="Hold Point", version="0.1.0")


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", fixture_mode=get_settings().fixture_mode, trace_id=uuid4())
