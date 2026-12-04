import argparse
import csv
import json
import shutil
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from backend.app.perception.fixture_text import OCR_FIELD_KINDS, fixture_ocr_text
from backend.app.schemas import Observation

from .project import FIXTURE_TIME, PRINTABLE_SPOTS, PROJECT_NAME, SEED, make_records


DATA_DIR = Path(__file__).resolve().parent
DEFAULT_OUTPUT = DATA_DIR / "sample_project"
INK = "#142C3A"
MUTED = "#49616B"


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def label(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, size: int, color: str = INK) -> None:
    draw.text(xy, text, font=ImageFont.load_default(size=size), fill=color)


def make_qr_images(output: Path, spots: list[dict]) -> dict:
    printable = {}
    for spot in spots:
        if spot["id"] not in PRINTABLE_SPOTS:
            continue
        code = qrcode.QRCode(box_size=10, border=4)
        code.add_data(spot["anchor_code"])
        image = code.make_image().convert("RGB")
        card = Image.new("RGB", (420, image.height + 94), "white")
        card.paste(image, ((card.width - image.width) // 2, 56))
        draw = ImageDraw.Draw(card)
        label(draw, (22, 16), spot["name"], 24)
        label(draw, (22, card.height - 31), "HOLD POINT  /  SYNTHETIC PROJECT", 15, MUTED)
        path = f"qr/{spot['id']}.png"
        card.save(output / path, dpi=(150, 150))
        printable[spot["id"]] = {"path": path, "qr_payload": spot["anchor_code"]}
    return printable


def make_drawings(output: Path, equipment: list[dict], spots: dict) -> dict:
    drawings = {}
    for record in equipment:
        sheet = record["drawing_sheet"]
        grid = record["grid"]
        tag = record["tag"]
        spot = spots[record["spot_id"]]
        image = Image.new("RGB", (1040, 750), "#F8FBFC")
        draw = ImageDraw.Draw(image)
        label(draw, (48, 26), f"{sheet}  /  {spot['name'].upper()}", 31)
        label(draw, (48, 68), f"{PROJECT_NAME}  |  Mechanical equipment layout", 18, MUTED)
        x, y, cell_width, cell_height = 84, 130, 300, 175
        for col in range(3):
            label(draw, (x + col * cell_width + 141, 102), "ABC"[col], 19)
            for row in range(3):
                left, top = x + col * cell_width, y + row * cell_height
                draw.rectangle((left, top, left + cell_width, top + cell_height), outline="#A9BDC4", width=2)
        for row in range(3):
            label(draw, (49, y + row * cell_height + 76), str(row + 1), 19)
        draw.rectangle((x + 25, y + 25, x + 874, y + 499), outline=MUTED, width=4)
        draw.line((x + 55, y + 125, x + 818, y + 125), fill="#7A9CA4", width=4)
        draw.line((x + 55, y + 156, x + 818, y + 156), fill="#7A9CA4", width=4)
        left = x + "ABC".index(grid[0]) * cell_width
        top = y + (int(grid[1]) - 1) * cell_height
        draw.rounded_rectangle((left + 41, top + 38, left + 251, top + 132), radius=7,
                               fill="#DEF2EF", outline="#146B66", width=4)
        label(draw, (left + 58, top + 49), tag, 29)
        label(draw, (left + 58, top + 87), record["model"], 21)
        label(draw, (48, 688), "SYNTHETIC DRAWING  /  REV 01  /  FOR DEMONSTRATION", 16, MUTED)
        path = f"drawings/{sheet}.png"
        image.save(output / path)
        drawings[sheet] = {"path": path, "grids": {grid: {
            "tag": tag, "spot_id": record["spot_id"],
            "bbox": [left, top, left + cell_width, top + cell_height],
        }}}
    return drawings


def observation(asset: str, kind: str, value, confidence: float, **details) -> dict:
    return {
        "id": f"{Path(asset).stem}-{kind}", "kind": kind, "value": value,
        "confidence": confidence, "source_image_id": asset, **details,
    }


def plate_image(fields: dict[str, str]) -> Image.Image:
    image = Image.new("RGB", (800, 460), "#203943")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((37, 38, 763, 425), radius=18, fill="#D8DEE0", outline="#91A4AB", width=4)
    draw.rounded_rectangle((52, 53, 748, 410), radius=9, outline="#8D9BA2", width=2)
    for x, y in ((73, 74), (729, 74), (73, 390), (729, 390)):
        draw.ellipse((x - 6, y - 6, x + 6, y + 6), fill="#52636C")
    label(draw, (112, 78), "NORTHBANK MECHANICAL", 31)
    label(draw, (112, 117), "Water-cooled chiller  /  Equipment nameplate", 19, MUTED)
    for index, field in enumerate(("tag", "model", "serial")):
        y = 176 + index * 61
        draw.line((112, y - 5, 679, y - 5), fill="#A5B1B8", width=2)
        label(draw, (112, y + 6), field.upper(), 22, MUTED)
        label(draw, (303, y), fields.get(field, ""), 35)
    label(draw, (112, 374), "TRAINING EQUIPMENT  /  SYNTHETIC NAMEPLATE", 14, MUTED)
    return image


def make_nameplates(output: Path, equipment: list[dict]) -> dict:
    tag03, tag04 = (
        {"tag": row["tag"], "model": row["model"], "serial": row["serial_expected"]}
        for row in equipment
    )
    cases = (
        ("ch03-clean", tag03, "clear", 0.99),
        ("ch04-clean", tag04, "clear", 0.99),
        ("ch04-blurred", tag04, "blur", 0.36),
        ("ch04-glare", tag04, "glare", 0.43),
        ("ch04-rotated", tag04, "clear", 0.97),
        ("chiller-model-only", {"model": "YK-450"}, "clear", 0.98),
        ("unlisted-chiller", {"tag": "CH-99", "model": "ZZ-900", "serial": "NB-UNKNOWN-900"}, "clear", 0.98),
    )
    fixtures = {}
    for name, fields, quality, confidence in cases:
        image = plate_image(fields)
        rotated = name.endswith("-rotated")
        if quality == "blur":
            image = image.filter(ImageFilter.GaussianBlur(radius=8))
        elif quality == "glare":
            glare = Image.new("RGB", image.size, "black")
            glare_mask = Image.new("L", image.size, 0)
            ImageDraw.Draw(glare_mask).polygon([(296, 391), (391, 106), (675, 151), (603, 392)], fill=236)
            glare.paste("white", (0, 0, image.width, image.height))
            image = Image.composite(glare, image, glare_mask.filter(ImageFilter.GaussianBlur(radius=14)))
        if rotated:
            image = image.transpose(Image.Transpose.ROTATE_90)

        asset = f"photos/{name}.png"
        image.save(output / asset)
        readings = [observation(asset, "image_quality", quality, 1.0, raw={"fixture": True})]
        for index, field in enumerate(("tag", "model", "serial")):
            if field not in fields:
                continue
            y = 176 + index * 61
            bbox = [303, y, 640, y + 46]
            if rotated:
                bbox = [y, 800 - 640, y + 46, 800 - 303]
            readings.append(observation(asset, field, fields[field], confidence, bbox=bbox, raw={"fixture": True}))
        fixtures[asset] = readings
    return fixtures


def make_delivery_images(output: Path, deliveries: list[dict]) -> dict:
    fixtures = {}
    for delivery in deliveries:
        delivery_id = delivery["id"]
        lines = delivery["lines"]
        slip = Image.new("RGB", (900, 450), "#F8F6ED")
        draw = ImageDraw.Draw(slip)
        label(draw, (44, 34), "NORTHBANK MATERIALS  /  PACKING SLIP", 27)
        label(draw, (44, 84), f"{delivery_id}     {delivery['po']}     Gate A", 26)
        label(draw, (44, 156), "LINE               DESCRIPTION                         MODEL                  SHIPPED", 20)
        slip_fields = []
        count_fields = []
        frame = Image.new("RGB", (900, 610), "#DDE6E9")
        frame_draw = ImageDraw.Draw(frame)
        label(frame_draw, (32, 17), f"{delivery_id}  /  Gate A unload", 26)
        for index, line in enumerate(lines):
            y = 200 + index * 68
            draw.line((44, y - 10, 856, y - 10), fill="#9CACA5", width=2)
            label(draw, (46, y), str(line["line"]), 22)
            label(draw, (133, y), line["description"], 22)
            label(draw, (525, y), line["model"], 22)
            label(draw, (785, y), str(line["shipped_qty"]), 22)
            slip_fields.append({key: line[key] for key in ("line", "model", "shipped_qty")})
            count_fields.append({"line": line["line"], "qty": line["counted_qty"]})

            start = 60 + index * 250
            label(frame_draw, (32, start), f"Line {line['line']}  /  {line['model']}", 24)
            for box in range(line["counted_qty"]):
                x, y = 42 + (box % 6) * 140, start + 35 + (box // 6) * 84
                frame_draw.rectangle((x, y + 65, x + 100, y + 74), fill="#8C5732")
                frame_draw.rectangle((x + 4, y, x + 96, y + 65), fill="#D4A263", outline="#966737", width=3)
                frame_draw.rectangle((x + 21, y + 18, x + 75, y + 43), fill="#FAF4E5")
                label(frame_draw, (x + 26, y + 21), f"{line['line']}-{box + 1:02}", 14)
        label(draw, (44, 387), "SYNTHETIC DOCUMENT", 16, MUTED)
        for kind, image, value in (
            ("packing_slip", slip, {"delivery_id": delivery_id, "po": delivery["po"], "lines": slip_fields}),
            ("counts", frame, count_fields),
        ):
            asset = f"photos/{delivery_id.lower()}-{kind.replace('_', '-')}.png"
            image.save(output / asset)
            fixtures[asset] = [
                observation(asset, "image_quality", "clear", 1.0, raw={"fixture": True}),
                observation(asset, kind, value, 0.99, raw={"fixture": True}),
            ]
    return fixtures


def make_audio(output: Path) -> dict:
    source = DATA_DIR / "tts"
    with (source / "transcripts.json").open(encoding="utf-8") as stream:
        transcripts = json.load(stream)
    fixtures = {}
    for clip, segments in transcripts.items():
        asset = f"audio/{clip}.wav"
        shutil.copyfile(source / f"{clip}.wav", output / asset)
        write_json(output / "audio" / f"{clip}.transcript.json", {"recording": asset, "segments": segments})
        fixtures[asset] = [
            observation(asset, "transcript", segments, 1.0, raw={"fixture": True, "synthetic_tts": True}),
        ]
    return fixtures


def generate(output: Path = DEFAULT_OUTPUT, seed: int = SEED) -> None:
    for name in ("audio", "drawings", "fixtures", "photos", "qr", "records"):
        (output / name).mkdir(parents=True, exist_ok=True)

    records, deliveries = make_records(seed)
    write_json(output / "records" / "project.json", records)
    po_lines = records["po_lines"]
    with (output / "records" / "po_lines.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=tuple(po_lines[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(po_lines)

    equipment = records["equipment_tags"]
    spots = {spot["id"]: spot for spot in records["spots"]}
    write_json(output / "manifest.json", {
        "project": PROJECT_NAME, "seed": seed, "fixture_time": FIXTURE_TIME,
        "anchors": make_qr_images(output, records["spots"]),
        "drawings": make_drawings(output, equipment, spots),
    })
    photos = {
        **make_nameplates(output, equipment), **make_delivery_images(output, deliveries),
    }
    for readings in photos.values():
        fields = [Observation.model_validate(row) for row in readings if row["kind"] in OCR_FIELD_KINDS]
        readings.extend(fixture_ocr_text(field).model_dump(mode="json", exclude_none=True) for field in fields)
    write_json(output / "fixtures" / "photos.json", photos)
    audio = make_audio(output)
    write_json(output / "fixtures" / "audio.json", audio)
    decisions = {}
    for clip, tag, spot, role in (
        ("audio/site-walk-01.wav", "CH-03", "l3-plant", "mechanical lead"),
        ("audio/site-walk-02.wav", "CH-04", "l3-plant", "owner representative"),
    ):
        segment = audio[clip][0]["value"][1]
        decisions[clip] = [{
            **segment, "entity_refs": [tag], "spot_id": spot, "speaker_role": role,
            "supersedes_id": None,
        }]
    write_json(output / "fixtures" / "decisions.json", decisions)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate the synthetic Hold Point project kit.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    generate(args.output, args.seed)
    print(f"Generated {PROJECT_NAME} in {args.output} (seed {args.seed})")


if __name__ == "__main__":
    main()
