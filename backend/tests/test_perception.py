import json
import shutil
import socket

import pytest

from backend.app.config import DEFAULT_KIT, Settings
from backend.app.perception import get_perception
from backend.app.schemas import Observation


@pytest.fixture
def perception():
    return get_perception(Settings(fixture_mode=True))


@pytest.fixture
def editable_kit(tmp_path):
    return shutil.copytree(DEFAULT_KIT, tmp_path / "kit")


@pytest.mark.parametrize("variant,confidence", [("clean", 0.99), ("rotated", 0.97)])
def test_nameplate_ocr_and_extraction_preserve_source_readings(perception, variant, confidence):
    source = f"photos/ch04-{variant}.png"
    text = perception.ocr.read(source)
    assert isinstance(text, tuple) and text
    assert all(isinstance(row, Observation) and row.kind == "ocr_text" for row in text)
    assert "YK-450-AX" in "\n".join(row.value for row in text)

    fields = perception.extractor.extract(source, text)
    assert isinstance(fields, tuple)
    assert all(isinstance(row, Observation) for row in fields)
    assert {row.kind: row.value for row in fields} == {
        "tag": "CH-04", "model": "YK-450-AX", "serial": "NB-CH04-6218",
    }
    for observation in text + fields:
        assert observation.source_image_id == source
        assert observation.confidence == confidence
        assert observation.bbox is not None

    inspected = perception.inspect_image(source)
    assert inspected.abstain_reason is None
    assert all(observation in inspected.observations for observation in text + fields)


def test_delivery_fixture_adapters_preserve_counts_and_slip_fields(perception):
    frame = "photos/del-003-counts.png"
    slip = "photos/del-005-packing-slip.png"

    counts = perception.counter.count(frame)
    assert isinstance(counts, tuple)
    count, = counts
    assert isinstance(count, Observation)
    assert (count.kind, count.source_image_id) == ("counts", frame)
    assert {row["line"]: row["qty"] for row in count.value} == {1: 10, 2: 4}

    slip_text = perception.ocr.read(slip)
    assert all(row.kind == "ocr_text" for row in slip_text)
    assert "PMP-VS65" in "\n".join(row.value for row in slip_text)
    fields = perception.extractor.extract(slip, slip_text)
    assert isinstance(fields, tuple)
    packing_slip, = fields
    assert isinstance(packing_slip, Observation)
    assert (packing_slip.kind, packing_slip.source_image_id) == ("packing_slip", slip)
    assert packing_slip.value["po"] == "PO-26005"
    assert packing_slip.value["lines"][0]["model"] == "PMP-VS65"

    assert perception.counter.count(slip) == ()
    assert perception.ocr.read(frame) == ()
    assert count in perception.inspect_image(frame).observations
    assert packing_slip in perception.inspect_image(slip).observations


@pytest.mark.parametrize("clip", ["site-walk-01", "site-walk-02"])
def test_asr_preserves_timestamps_and_recording_reference(perception, clip):
    source = f"audio/{clip}.wav"
    observations = perception.asr.transcribe(source)
    transcript_path = DEFAULT_KIT / "audio" / f"{clip}.transcript.json"
    expected = json.loads(transcript_path.read_text(encoding="utf-8"))

    assert isinstance(observations, tuple)
    transcript, = observations
    assert isinstance(transcript, Observation)
    assert (transcript.kind, transcript.source_image_id) == ("transcript", source)
    assert transcript.value == expected["segments"]
    assert transcript.raw["synthetic_tts"] is True


@pytest.mark.parametrize(
    "variant,quality,reason",
    [("blurred", "blur", "IMAGE_BLURRED"), ("glare", "glare", "IMAGE_GLARE")],
)
def test_quality_gate_short_circuits_bad_images(perception, monkeypatch, variant, quality, reason):
    def unexpected_read(*args, **kwargs):
        pytest.fail("Poor image quality must stop OCR, extraction, and counting")

    monkeypatch.setattr(type(perception.ocr), "read", unexpected_read)
    monkeypatch.setattr(type(perception.extractor), "extract", unexpected_read)
    monkeypatch.setattr(type(perception.counter), "count", unexpected_read)
    source = f"photos/ch04-{variant}.png"
    inspected = perception.inspect_image(source)

    assert inspected.abstain_reason == reason
    assert inspected.next_step and inspected.next_step.strip()
    observation, = inspected.observations
    assert isinstance(observation, Observation)
    assert (observation.kind, observation.value, observation.source_image_id) == (
        "image_quality", quality, source,
    )


@pytest.mark.parametrize(
    "quality_readings",
    [[], [("unrecognized", 1.0)], [("clear", 1.0), ("glare", 1.0)], [("clear", 0.79)]],
    ids=["missing", "unknown", "contradictory", "low-confidence"],
)
def test_incomplete_quality_data_blocks_ocr(editable_kit, quality_readings):
    source = "photos/ch04-clean.png"
    manifest = editable_kit / "fixtures/photos.json"
    fixtures = json.loads(manifest.read_text(encoding="utf-8"))
    quality, *fields = fixtures[source]
    fixtures[source] = [
        dict(quality, id=f"quality-{index}", value=value, confidence=confidence)
        for index, (value, confidence) in enumerate(quality_readings)
    ] + fields
    manifest.write_text(json.dumps(fixtures), encoding="utf-8")

    inspected = get_perception(Settings(fixture_mode=True, kit_path=editable_kit)).inspect_image(source)
    assert inspected.abstain_reason == "IMAGE_QUALITY_UNKNOWN"
    assert inspected.next_step and inspected.next_step.strip()
    assert all(observation.kind == "image_quality" for observation in inspected.observations)


@pytest.mark.parametrize("confidence,reason", [(0.899, "LOW_OCR_CONFIDENCE"), (0.90, None)])
def test_ocr_threshold_applies_before_extraction(editable_kit, monkeypatch, confidence, reason):
    source = "photos/ch04-clean.png"
    manifest = editable_kit / "fixtures/photos.json"
    fixtures = json.loads(manifest.read_text(encoding="utf-8"))
    reading = next(row for row in fixtures[source] if row["kind"] == "ocr_text")
    reading["confidence"] = confidence
    manifest.write_text(json.dumps(fixtures), encoding="utf-8")
    perception = get_perception(Settings(fixture_mode=True, kit_path=editable_kit))

    if reason:
        def unexpected_extraction(*args, **kwargs):
            pytest.fail("Low-confidence OCR must stop extraction")

        monkeypatch.setattr(type(perception.extractor), "extract", unexpected_extraction)

    inspected = perception.inspect_image(source)
    assert inspected.abstain_reason == reason
    assert Observation.model_validate(reading) in inspected.observations
    if reason:
        assert inspected.next_step and "retake" in inspected.next_step.lower()
    else:
        assert any(row.kind == "serial" for row in inspected.observations)


def test_unknown_asset_ids_fail_closed(perception):
    for read, source in (
        (perception.ocr.read, "photos/missing.png"),
        (perception.counter.count, "photos/missing.png"),
        (perception.asr.transcribe, "audio/missing.wav"),
    ):
        with pytest.raises((ValueError, LookupError)):
            read(source)

    inspected = perception.inspect_image("photos/missing.png")
    assert inspected.abstain_reason
    assert inspected.next_step


def test_existing_manifest_entry_requires_the_media_file(editable_kit):
    source = "photos/ch04-clean.png"
    perception = get_perception(Settings(fixture_mode=True, kit_path=editable_kit))
    (editable_kit / source).unlink()
    with pytest.raises((ValueError, LookupError)):
        perception.ocr.read(source)


def test_phase_one_fixtures_still_provide_source_backed_extraction(editable_kit):
    manifest = editable_kit / "fixtures/photos.json"
    fixtures = json.loads(manifest.read_text(encoding="utf-8"))
    for source, rows in fixtures.items():
        fixtures[source] = [row for row in rows if row["kind"] != "ocr_text"]
    manifest.write_text(json.dumps(fixtures), encoding="utf-8")

    perception = get_perception(Settings(fixture_mode=True, kit_path=editable_kit))
    for source in ("photos/ch04-clean.png", "photos/del-005-packing-slip.png"):
        text = perception.ocr.read(source)
        assert text and all(row.source_image_id == source and row.kind == "ocr_text" for row in text)
        fields = perception.extractor.extract(source, text)
        expected = [Observation.model_validate(row) for row in fixtures[source] if row["kind"] != "image_quality"]
        for field, original, reading in zip(fields, expected, text, strict=True):
            assert field.model_dump(exclude={"raw"}) == original.model_dump(exclude={"raw"})
            assert field.raw == {**original.raw, "ocr_observation_id": reading.id}


def test_extraction_rejects_modified_source_text(perception):
    source = "photos/ch04-clean.png"
    text = perception.ocr.read(source)
    modified = text[0].model_copy(update={"value": "TAG CH-03"})
    with pytest.raises(ValueError, match="differs from the recorded fixture receipt"):
        perception.extractor.extract(source, (modified,))


def test_edits_to_returned_transcript_data_do_not_change_later_reads(perception):
    source = "audio/site-walk-02.wav"
    transcript, = perception.asr.transcribe(source)
    original_text = transcript.value[0]["text"]
    transcript.value[0]["text"] = "Modified after the read."
    next_read, = perception.asr.transcribe(source)
    assert next_read.value[0]["text"] == original_text


def test_fixture_mode_works_without_keys_or_network(monkeypatch):
    def unexpected_connection(*args, **kwargs):
        pytest.fail("Fixture mode attempted a network connection")

    monkeypatch.setenv("FIXTURE_MODE", "1")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setattr(socket.socket, "connect", unexpected_connection)
    monkeypatch.setattr(socket, "getaddrinfo", unexpected_connection)
    perception = get_perception()
    assert perception.inspect_image("photos/ch04-clean.png").abstain_reason is None
    assert perception.asr.transcribe("audio/site-walk-02.wav")


def test_live_mode_reports_unsupported_configuration(monkeypatch):
    monkeypatch.setenv("FIXTURE_MODE", "0")
    with pytest.raises(NotImplementedError, match="FIXTURE_MODE=1"):
        get_perception()
