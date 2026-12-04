# Hold Point

Hold Point checks construction equipment, deliveries, and storage locations against the Northbank Hospital East Wing project records. The mobile field console includes an interactive 3D chiller, printable QR anchors, evidence-backed verdicts, a decision ledger, and downloadable action drafts.

## Start the complete app

From the repository root, run `docker compose up --build -d`. Open the [field console](http://localhost:8000). The single service serves the production frontend, HTTP API, synthetic media, and OpenAPI schema. The first build downloads dependencies. The running image works without external network access or keys. SQLite persists in the `holdpoint-data` volume across restarts.

For local development, use Python 3.11, Node.js 22, and GNU Make. Activate a Python virtual environment, then run:

```sh
python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
make seed
make dev
```

`make dev` builds the production PWA and serves it on port 8000. For frontend hot reload, run `npm --prefix frontend run dev` in a second terminal. Vite proxies project data and API requests to port 8000. On Windows without Make, the equivalent commands after dependency installation are:

```powershell
python -m data.generate
python -m backend.app.seed
npm --prefix frontend run build
python -m uvicorn backend.app.main:app --port 8000 --no-access-log
```

## Three-minute walkthrough

Start with a fresh database to see the effect of the first recorded change. Reseeding preserves previously ingested decisions.

1. Open **Scan spot**, choose **L3 Plant Room**, and use its anchor. A phone can scan the printable QR on HTTPS.
2. Open **Equipment check**, select the clean CH-04 nameplate and run the check. **STOP** cites PO-26001 line 2 and sheet M-401, grid C3. Expand the evidence to see the designated location.
3. Open **Decision ledger** and ingest site walk 02. Play the excerpt at **4.000 seconds**. The speaker reports the 10:42 move to L3 pending a PO revision. Repeat the equipment check for **CAN’T VERIFY** and the recording receipt.
4. Select the blurred nameplate. The image-quality gate gives focus and retake guidance. A clear, correctly anchored CH-03 at L3 produces **GO**.
5. Switch to **Gate A** and check delivery **DEL-003**. The first line has 10 of 12 fire dampers. Open the discrepancy action and copy or download the note.
6. In **Warehouse lookup**, search for `ITEM-011` or use the synthetic spoken question. Search for `ITEM-039` to see the missing putaway record. **Check history** reopens saved verdicts and evidence.

## Architecture

```mermaid
flowchart LR
    UI[React field console] --> API[FastAPI]
    QR[Printed spot QR] --> API
    Kit[Synthetic media and fixture readings] --> P[Perception providers]
    P --> O[Typed observations]
    O --> R[Exact and fuzzy entity resolution]
    R --> Rules[Deterministic rule packs]
    DB[(SQLite project graph and decisions)] --> Rules
    API --> P
    Rules --> V[Verdict with receipts]
    V --> DB
    V --> UI
    UI --> A[Hold tags and action drafts]
```

Rules return PASS, FAIL, or UNVERIFIABLE. Any failure produces STOP. Otherwise an unverifiable rule produces CAN’T VERIFY. All passing rules produce GO. Each verdict carries source receipts and a trace linking observations, resolution, and individual rule results. The demo uses a fixed project clock on May 14, 2026 at 10:45 UTC.

The seed creates 40 PO lines across eight orders, 28 spots, six deliveries, six printable anchors, two drawing sheets, 19 images, two site-walk recordings, and a spoken inventory question. `data/sample_project/manifest.json` records drawing-grid coordinates and QR payloads. The generator uses seed 450 for synthetic inventory placement and device identifiers.

## Verification

```sh
make test
make eval
npm --prefix frontend run build
```

The evaluation exercises the HTTP routes against isolated project databases. It checks the expected verdict and reason for each case, calculates mismatch precision and recall, and fails on missing provenance. [Evaluation report](eval/report.md)

## Deployment

The root Dockerfile builds the locked frontend dependencies in a Node stage and runs FastAPI as an unprivileged user in a Python stage. The container listens on `PORT` (default 8000). Mount writable persistent storage at `/var/lib/holdpoint` for the SQLite database. The kit and UI are baked into the image. Use one service replica with SQLite.

Compose binds localhost by default. To use a phone camera at a hosted site, route the HTTPS origin to the service through the host's TLS proxy. Keep the demo on a private or access-controlled origin when sharing mutable ledger and check history. Use `GET /health` for health checks, `/docs` for interactive API documentation, and `/openapi.json` for the schema. Browser installation caches the app shell. Submitting checks requires a connection to the running project server, which can be on the same local network without internet.

The supported deployment uses `FIXTURE_MODE=1`. The printed QR camera uses actual QR decoding. Real photo captures produce an on-device protected preview and an unverifiable response. OCR, ASR, counting, and document extraction use the bundled synthetic readings. [Privacy and data handling](PRIVACY.md)
