"""Exercise the deployed HTTP contract against an isolated, seeded fixture database."""
import json
import shutil
import statistics
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

import yaml
from fastapi.testclient import TestClient
from PIL import Image

from backend.app.config import DEFAULT_KIT, Settings
from backend.app.main import create_app

HERE = Path(__file__).resolve().parent


def add_staged_captures(kit: Path) -> None:
    manifest = kit / "fixtures/photos.json"
    photos = json.loads(manifest.read_text(encoding="utf-8"))
    source = "photos/ch04-clean.png"
    for variant in ("oblique", "low-ocr"):
        target = f"photos/eval-{variant}.png"
        with Image.open(kit / source) as image:
            if variant == "oblique":
                image = image.resize((image.width // 8, image.height))
            image.save(kit / target)
        rows = []
        for old in photos[source]:
            row = {**old, "id": f"{variant}-{old['id']}", "source_image_id": target}
            if variant == "oblique" and row["kind"] == "image_quality":
                row["value"] = "unreadable_angle"
            if variant == "low-ocr" and row["kind"] == "ocr_text":
                row["confidence"] = 0.50
            rows.append(row)
        photos[target] = rows
    manifest.write_text(json.dumps(photos), encoding="utf-8")


def exercise(client, case, anchors):
    kind = case["check"]
    spot = anchors.get(case.get("spot", ""), {}).get("qr_payload", "")
    if case.get("spot") == "corrupt":
        spot = anchors["l3-plant"]["qr_payload"][:-1] + "!"
    if kind == "equipment":
        response = client.post("/api/checks/equipment", json={"spot_qr": spot, "image": "photos/" + case["photo"] + ".png"})
    elif kind == "delivery":
        delivery = "photos/" + case["delivery"]
        response = client.post("/api/checks/delivery", json={
            "spot_qr": spot, "packing_slip_image": delivery + "-packing-slip.png",
            "frames": [delivery + "-counts.png"],
        })
    else:
        response = client.post("/api/query/whereabouts", json={"text": case["item"]})
    response.raise_for_status()
    body = response.json()
    return body["verdicts"][case["line"] - 1] if kind == "delivery" else body


def main() -> None:
    cases = yaml.safe_load((HERE / "cases.yaml").read_text(encoding="utf-8"))
    rows = []
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
        folder = Path(tmp)
        kit = folder / "kit"
        shutil.copytree(DEFAULT_KIT, kit)
        add_staged_captures(kit)
        anchors = json.loads((kit / "manifest.json").read_text(encoding="utf-8"))["anchors"]
        clients = {}
        for scenario in ("baseline", "after-decision"):
            settings = Settings(database_url=f"sqlite:///{(folder / (scenario + '.db')).as_posix()}", kit_path=kit)
            clients[scenario] = stack.enter_context(TestClient(create_app(settings)))
        clients["after-decision"].post("/api/decisions/ingest", json={"audio": "audio/site-walk-02.wav"}).raise_for_status()
        for case in cases:
            client = clients[case.get("scenario", "baseline")]
            start = time.perf_counter()
            verdict = exercise(client, case, anchors)
            elapsed = (time.perf_counter() - start) * 1000
            receipts = verdict["evidence"]
            covered = bool(receipts) and all(
                receipt["verdict_id"] == verdict["id"] and all(receipt.get(k) for k in ("kind", "ref", "locator", "excerpt"))
                for receipt in receipts
            )
            rows.append((case, verdict["result"], verdict["reason_code"], covered, elapsed))

    failures = [row for row in rows if (row[1], row[2]) != (row[0]["result"], row[0]["reason"])]
    true_positive = sum(c["result"] == observed == "STOP" for c, observed, *_ in rows)
    predicted = sum(r[1] == "STOP" for r in rows)
    actual = sum(r[0]["result"] == "STOP" for r in rows)
    abstains = [r for r in rows if r[0]["result"] == "UNVERIFIABLE"]
    coverage = sum(r[3] for r in rows) / len(rows)
    report = [
        "# Hold Point fixture evaluation", "",
        f"Matched both verdict and reason on {len(rows) - len(failures)} of {len(rows)} staged cases.", "",
        "| Metric | Result |", "| --- | ---: |",
        f"| Mismatch precision | {true_positive / max(predicted, 1):.1%} |",
        f"| Mismatch recall | {true_positive / max(actual, 1):.1%} |",
        f"| Abstention on deliberately unverifiable cases | {sum(r[1] == 'UNVERIFIABLE' for r in abstains) / len(abstains):.1%} |",
        f"| Provenance coverage | {coverage:.1%} |",
        f"| Median local HTTP time to verdict | {statistics.median(r[4] for r in rows):.1f} ms |", "",
        "| Case | Expected verdict and reason | Observed verdict and reason |", "| --- | --- | --- |",
    ]
    for case, outcome, reason, _, _ in rows:
        report.append(f"| {case['name']} | {case['result']} / {case['reason']} | {outcome} / {reason} |")
    (HERE / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(report[2:11]))
    if failures or coverage != 1:
        for case, result, reason, *_ in failures:
            print(f"{case['name']} yielded {result} / {reason}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
