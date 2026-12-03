# Hold Point

Hold Point is a construction-site pre-flight check for actions that are costly to reverse. Phase 1 provides the database schema, API health endpoint, and an offline synthetic project kit for the fictional Northbank Hospital East Wing.

## Run Phase 1

From the `holdpoint` directory with Python 3.11 and GNU Make available, activate a Python 3.11 virtual environment and run these commands.

```sh
python -m pip install -r backend/requirements.txt
make seed
make test
make dev
```

After dependency installation, seeding, tests, and the dev server run offline with `FIXTURE_MODE=1`, the default. An optional `.env` can override settings from `.env.example`. `make seed` regenerates the kit and upserts the fictional project records into `data/holdpoint.db`.

On Windows without GNU Make, run the same targets using these commands from the activated environment.

```powershell
python -m data.generate
python -m backend.app.seed
python -m pytest -q backend/tests
python -m uvicorn backend.app.main:app --reload
```

The API exposes `/health`, `/docs`, and `/openapi.json` on `127.0.0.1:8000`. Use `make PYTHON=path/to/python` with any target to select a different Python executable.

## Synthetic project kit

- `data/sample_project/records/` contains 40 PO lines across eight purchase orders, six deliveries, approved submittals, equipment tags, schedule rows, and storage scans. `ITEM-021` and `ITEM-039` have no putaway records.
- `data/sample_project/qr/` contains six printable spot anchors. Each encodes `HP1|spot:<spot_id>|<checksum>`, where the checksum is the eight-digit uppercase CRC-32 of `HP1|spot:<spot_id>`.
- `data/sample_project/drawings/` includes CH-03 at M-301/B2 in L3 and CH-04 at M-401/C3 in L4. The kit manifest records grid-cell coordinates and the staged schedule time, May 14, 2026 at 10:45 UTC.
- `data/sample_project/photos/` includes clean, blurred, glare, and rotated nameplates, plus packing slips and unloading frames. `DEL-003` has 10 of 12 fire dampers. `DEL-005` shows pump `PMP-VS65` where the PO calls for `PMP-VS80`.
- `data/sample_project/audio/` contains two synthetic WAVs and timestamped transcripts. Site walk 02 records the scripted CH-04 move to L3 at 10:42 site time. The decision stays in the source transcript until the decision-ledger ingestion phase.
- `data/sample_project/fixtures/` contains precomputed observation payloads for every sample photo and audio clip. The verdict response schema requires evidence and validates that every receipt belongs to that verdict.

The generator uses seed `450` for the synthetic inventory placement and device UUIDs. Use `python -m data.generate --seed 450 --output path/to/kit` to reproduce the kit separately. The bundled WAVs in `data/tts/` are copied byte for byte. To reauthor them from text, run `python -m data.make_tts --library path/to/libespeak-ng.dll` with a local eSpeak NG library, then regenerate the kit. If the voice data lives separately, pass `--data-dir` with the directory containing `espeak-ng-data`. [eSpeak NG project](https://github.com/espeak-ng/espeak-ng)

See [PRIVACY.md](PRIVACY.md) for what Phase 1 stores.
