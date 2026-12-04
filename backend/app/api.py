import json
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .schemas import Decision, Evidence, Verdict


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


Reference = Annotated[str, Field(max_length=180)]


class AnchorInput(Input):
    qr_payload: Reference


class EquipmentInput(Input):
    spot_qr: Reference = ""
    image: Reference


class DeliveryInput(Input):
    spot_qr: Reference = ""
    packing_slip_image: Reference
    frames: list[Reference] = Field(default_factory=list, max_length=32)
    unloading_video: Reference | None = None


class QueryInput(Input):
    text: Reference | None = None
    audio: Reference | None = None

    @model_validator(mode="after")
    def one_source(self):
        if bool(self.text) == bool(self.audio):
            raise ValueError("Provide either inventory text or a synthetic recording.")
        return self


class IngestInput(Input):
    audio: Reference


class ActionInput(Input):
    verdict_id: Reference


class Reply(BaseModel):
    model_config = ConfigDict(extra="allow")
    trace_id: str


class SpotReply(Reply):
    id: str
    name: str
    level: str
    anchor_code: str


class VerdictReply(Verdict):
    model_config = ConfigDict(extra="allow")
    trace_id: str


class DeliveryReply(Reply):
    verdicts: Annotated[list[VerdictReply], Field(min_length=1)]
    draft_note: str | None


class HistoryReply(Reply):
    verdicts: list[VerdictReply]


class LedgerDecision(Decision):
    conflicts: list[dict]
    evidence: Annotated[list[dict], Field(min_length=1)]


class LedgerReply(Reply):
    decisions: list[LedgerDecision]


class DraftReply(Reply):
    id: str
    type: str
    verdict_id: str
    text: str
    evidence: Annotated[list[Evidence], Field(min_length=1)]


class Catalog(Reply):
    project: str
    fixture_time: str
    anchors: dict
    drawings: dict
    photos: list[str]
    audio: list[str]
    items: list[dict]


def read_catalog(kit: Path) -> dict:
    manifest = json.loads((kit / "manifest.json").read_text(encoding="utf-8"))
    project = json.loads((kit / "records/project.json").read_text(encoding="utf-8"))
    spots = {row["id"]: row for row in project["spots"]}
    anchors = {key: {**spots[key], **value} for key, value in manifest["anchors"].items()}
    def assets(directory, pattern):
        return sorted(path.relative_to(kit).as_posix() for path in (kit / directory).glob(pattern))
    return {
        **manifest, "anchors": anchors, "items": project["po_lines"],
        "photos": assets("photos", "*.png"), "audio": assets("audio", "*.wav"),
    }


router = APIRouter()


@router.get("/catalog", response_model=Catalog)
def catalog(request: Request):
    return {**request.app.state.catalog, "trace_id": str(uuid4())}


@router.post("/spots/resolve", response_model=SpotReply)
def resolve_spot(data: AnchorInput, request: Request):
    return request.app.state.ops.resolve_spot(data.qr_payload)


def _anchor(request: Request, value: str) -> str:
    return value if value in request.app.state.anchor_codes else ""


def _photo(request: Request, value: str) -> str:
    return value if value in request.app.state.catalog["photos"] else "camera/unverified"


def _audio(request: Request, value: str) -> str:
    if value not in request.app.state.catalog["audio"]:
        raise HTTPException(422, "Choose a synthetic recording from the project kit.")
    return value


@router.post("/checks/equipment", response_model=VerdictReply)
def equipment(data: EquipmentInput, request: Request):
    return request.app.state.ops.equipment(_anchor(request, data.spot_qr), _photo(request, data.image))


@router.post("/checks/delivery", response_model=DeliveryReply)
def delivery(data: DeliveryInput, request: Request):
    frames = data.frames or ([data.unloading_video] if data.unloading_video else [])
    return request.app.state.ops.delivery(
        _anchor(request, data.spot_qr), _photo(request, data.packing_slip_image),
        [_photo(request, frame) for frame in frames],
    )


@router.post("/query/whereabouts", response_model=VerdictReply)
def whereabouts(data: QueryInput, request: Request):
    audio = _audio(request, data.audio) if data.audio else None
    return request.app.state.ops.whereabouts(data.text or "", audio)


@router.post("/decisions/ingest", response_model=LedgerReply)
def ingest(data: IngestInput, request: Request):
    return request.app.state.ops.ingest(_audio(request, data.audio))


@router.get("/decisions", response_model=LedgerReply)
def decisions(request: Request):
    return request.app.state.ops.decisions()


@router.get("/verdicts", response_model=HistoryReply)
def history(request: Request):
    return request.app.state.ops.history()


@router.get("/verdicts/{verdict_id}", response_model=VerdictReply)
def verdict(verdict_id: str, request: Request):
    return request.app.state.ops.verdict(verdict_id)


@router.post("/actions/{action_type}", response_model=DraftReply)
def action(action_type: str, data: ActionInput, request: Request):
    return request.app.state.ops.action(action_type, data.verdict_id)
