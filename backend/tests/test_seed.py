import csv
import json
import wave
from pathlib import Path
from uuid import UUID

import pytest
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.db import make_engine
from backend.app.models import Decision, Delivery, DeliveryLine, POLine, ScheduleActivity, Spot, StorageRecord
from backend.app.qr import decode_anchor, encode_anchor
from backend.app.schemas import Observation
from backend.app.seed import seed_project
from data.generate import generate


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def kit(tmp_path_factory):
    output = tmp_path_factory.mktemp("sample_project")
    generate(output)
    return output


def test_generation_is_repeatable(kit, tmp_path):
    generate(tmp_path)
    original = {path.relative_to(kit): path.read_bytes() for path in kit.rglob("*") if path.is_file()}
    regenerated = {path.relative_to(tmp_path): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    assert regenerated == original


def test_seed_is_idempotent_and_preserves_staged_records(kit, tmp_path):
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    assert seed_project(database_url, kit) == seed_project(database_url, kit)
    engine = make_engine(database_url)
    try:
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(POLine)) == 40
            assert session.scalar(select(func.count(POLine.po.distinct()))) == 8
            assert session.scalar(select(func.count()).select_from(Delivery)) == 6
            assert session.scalar(select(func.count()).select_from(StorageRecord)) == 38
            assert session.scalar(select(func.count()).select_from(Decision)) == 0
            assert session.get(DeliveryLine, ("DEL-003", "PO-26003", 1)).qty_recv == 10
            assert session.get(POLine, ("PO-26003", 1)).qty == 12
            assert session.get(ScheduleActivity, "ACT-044").spot_id == "l4-plant"
            assert session.get(Spot, "l3-plant").parent_id == "l3"
            assert UUID(session.get(Delivery, "DEL-003").carrier_device_id).version == 4
            all_items = set(session.scalars(select(POLine.item)))
            placed_items = set(session.scalars(select(StorageRecord.item)))
            assert all_items - placed_items == {"ITEM-021", "ITEM-039"}
    finally:
        engine.dispose()


def test_anchors_and_drawing_cells_match_project_records(kit):
    manifest = read_json(kit / "manifest.json")
    records = read_json(kit / "records/project.json")
    assert len(manifest["anchors"]) == 6
    anchors = {row["id"]: row["anchor_code"] for row in records["spots"]}
    for spot, anchor in manifest["anchors"].items():
        assert decode_anchor(anchor["qr_payload"]) == spot
        assert anchor["qr_payload"] == anchors[spot]
        with Image.open(kit / anchor["path"]) as image:
            assert image.format == "PNG"
            assert image.width >= 400
    assert len(manifest["drawings"]) == 2
    for record in records["equipment_tags"]:
        drawing = manifest["drawings"][record["drawing_sheet"]]
        cell = drawing["grids"][record["grid"]]
        assert (cell["tag"], cell["spot_id"]) == (record["tag"], record["spot_id"])
        with Image.open(kit / drawing["path"]) as image:
            left, top, right, bottom = cell["bbox"]
            assert 0 <= left < right <= image.width
            assert 0 <= top < bottom <= image.height


@pytest.mark.parametrize("payload", ["", "HP2|spot:l3-plant|00000000", "HP1|spot:l3-plant|00000000"])
def test_invalid_anchor_is_rejected(payload):
    assert decode_anchor(payload) is None
    assert decode_anchor(encode_anchor("l3-plant").replace("l3-plant", "l4-plant")) is None


def test_all_media_have_typed_fixture_payloads(kit):
    fixtures = {
        **read_json(kit / "fixtures/photos.json"), **read_json(kit / "fixtures/audio.json"),
    }
    media = [*(kit / "photos").glob("*.png"), *(kit / "audio").glob("*.wav")]
    assert fixtures.keys() == {path.relative_to(kit).as_posix() for path in media}
    ids = set()
    for relative_path, payloads in fixtures.items():
        for value in payloads:
            observation = Observation.model_validate(value)
            assert observation.source_image_id == relative_path
            assert observation.id not in ids
            ids.add(observation.id)


def test_only_the_staged_delivery_lines_disagree(kit):
    with (kit / "records/po_lines.csv").open(encoding="utf-8", newline="") as stream:
        po_lines = {(line["po"], int(line["line"])): line for line in csv.DictReader(stream)}
    photos = read_json(kit / "fixtures/photos.json")
    shortages, wrong_models = [], []
    for slip_asset, observations in photos.items():
        if not slip_asset.endswith("-packing-slip.png"):
            continue
        slip = observations[1]["value"]
        frame_asset = slip_asset.replace("-packing-slip.png", "-counts.png")
        counts = {row["line"]: row["qty"] for row in photos[frame_asset][1]["value"]}
        for line in slip["lines"]:
            line_id = line["line"]
            order = po_lines[slip["po"], line_id]
            delta = int(order["qty"]) - counts[line_id]
            if delta:
                shortages.append((slip["delivery_id"], line_id, delta))
            if line["model"] != order["model"]:
                wrong_models.append((slip["delivery_id"], line_id))
    assert shortages == [("DEL-003", 1, 2)]
    assert wrong_models == [("DEL-005", 1)]


def test_audio_transcripts_reference_playable_ranges(kit):
    fixtures = read_json(kit / "fixtures/audio.json")
    assert set(fixtures) == {
        "audio/site-walk-01.wav", "audio/site-walk-02.wav", "audio/warehouse-query.wav",
    }
    for asset, observations in fixtures.items():
        audio = kit / asset
        transcript = read_json(audio.with_suffix(".transcript.json"))
        assert transcript["recording"] == asset
        assert observations[0]["value"] == transcript["segments"]
        with wave.open(str(audio), "rb") as recording:
            seconds = recording.getnframes() / recording.getframerate()
            assert any(recording.readframes(recording.getnframes()))
        for segment in transcript["segments"]:
            assert 0 <= segment["t_start"] < segment["t_end"] <= seconds
    swap = fixtures["audio/site-walk-02.wav"][0]["value"][1]
    assert "10:42" in swap["text"] and "CH-04 to the L3 plant room" in swap["text"]
