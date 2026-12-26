# TRACE

**Temporal Reconstruction & Artifact Confidence Engine**: recovers damaged and fragmented files, and states plainly which bytes are original and which were rebuilt.

Built for the CalmStacks 24H Hackathon (Cybersecurity & AI track).

## What it does

- **Reassembles fragmented PDFs** from shuffled 256-byte blocks, using the format's own structure.
- **Repairs damaged files**: PDF, JPEG, PNG, DOCX, ZIP and MP4.
- **Traces every reconstructed byte** back to its fragment and offset in the source media.
- **Reports outcomes honestly.** A repaired file is never labelled as the original, altered bytes are reported as corrupted, and unknown losses are shown as unknown.
- **Works offline.** Google Gemini is optional and is used only when you set an API key.

## Run it

Needs Python 3.11 or newer.

Windows (PowerShell):

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run_trace.py
```

Linux or macOS:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run_trace.py
```

Open <http://127.0.0.1:8000/investigations> and click a test fixture. The API reference is at `/docs`.

### Things to try

| Fixture | What you should see |
| --- | --- |
| Judge A, complete | Original bytes recovered and verified |
| Judge B, missing fragments | 80% coverage, repaired copy, not verified |
| Judge C, corrupted | Corrupted, with the offset of the first altered byte |

The [judge demo guide](docs/JUDGE_DEMO_GUIDE.md) walks through each one.

## Configuration

Copy `.env.example` to `.env`. The main settings:

| Variable | Default | Purpose |
| --- | --- | --- |
| `GEMINI_API_KEY` | empty | Turns on the AI features |
| `TRACE_MAX_EVIDENCE_BYTES` | 64 MB | Largest accepted upload |
| `TRACE_PERSIST_SESSIONS` | `true` in `run_trace.py` | Keep sessions on disk under `api/var/` |

TRACE has no login. Keep it on `127.0.0.1` unless you put authentication in front of it.

## How it fits together

| Part | Folder | Role |
| --- | --- | --- |
| Recovery engine | `evidence/src/trace_evidence/` | Scan, profile, order, reconstruct, repair, verify |
| Format handlers | `trace/recovery/` | JPEG, PNG, DOCX, ZIP, MP4 and disk images |
| Intelligence | `trace/intel/`, `trace/ai/`, `trace/ml/` | Contract checks, optional Gemini, local classifier |
| API and web UI | `api/app/` | FastAPI service and investigator pages |
| Contracts | `trace/contracts/`, `shared/schemas/` | JSON schemas the parts agree on |

There is also a command line tool: `python trace_cli.py --help`.

## Tests

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest
```

Generated fixtures are built on the first run. Tests that need `TRACE_105block_one_missing.bin` are skipped when that file is absent, because it is not in the repository and has no generator.

## Limits

- PDF reassembly expects fragments aligned to 256-byte blocks.
- "Verified" means a match against a known original, or an intact upload that needed no repair. It is not a legal certification.
