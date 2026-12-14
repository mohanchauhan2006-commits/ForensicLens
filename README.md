# ForensicLens
**Digital Evidence Analysis and Forensic Investigation Platform**

A Python 3.12 portfolio lab for comparing evidence bytes, inspecting descriptive fields and documenting observations. No accounts, paid services or API keys are needed.

## Features

- Compare SHA-256 and SHA-512 digests, flag duplicate items within a case and recheck stored bytes.
- Inspect JPEG and PNG properties, PDF metadata and UTF-8 text statistics.
- Review a timeline that separates activity recorded in UTC from file timestamps with unknown offsets.
- Export a PDF inventory or a detailed investigation report.

## Architecture and technology stack

| Layer | Implementation |
| --- | --- |
| Interface | Streamlit, pandas and Plotly in `app.py` |
| Case storage | Python 3.12, SQLite and hashlib in `engine.py` |
| Metadata extraction | `parser_worker.py` reads bytes in a separate process using Pillow and pypdf |
| Reports | `reports.py` creates PDF downloads with ReportLab |
| Training and tests | `demo.py` generates the fictional Orion Archive case. pytest and Streamlit AppTest exercise both modes. |

Training mode uses an in-memory database per session and disables uploads. Local mode saves original bytes, metadata, digests and linked activity records in SQLite. [Architecture and trust boundaries](ARCHITECTURE.md) describes the data flow and parser limits.

## Forensic limitations

A digest match supports byte equality. It cannot establish authorship, provenance or time of creation. Metadata can be edited. A person with database access could rewrite the activity chain or remove its final entries. The log alone cannot establish chain of custody.

Local mode accepts files up to 5 MiB. The parser performs structural checks and runs in a subprocess without OS sandboxing. It does no malware scanning, OCR or deleted-file recovery. Use an isolated environment for untrusted files. Keep real evidence and exported reports outside the checkout.

## Run on Windows

From this directory in PowerShell, use the installed environment or create one on a clean machine with the first two commands.

~~~powershell
git clone https://github.com/mohanchauhan2006-commits/ForensicLens.git
cd ForensicLens
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
~~~

Open http://127.0.0.1:8501. The default training session indexes the bundled files in memory. Refreshing creates a new case. Stop the server with Ctrl+C.

## Authorized local testing

Use a private workstation and bind to loopback. This single-user lab has no authentication or database encryption.

~~~powershell
$env:FORENSICLENS_MODE = "local"
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
~~~

Create a case, ingest one file at a time, inspect properties, and verify stored bytes or compare another file. Switch cases from the sidebar. The default database is ~/.forensiclens/cases.sqlite. FORENSICLENS_HOME overrides the directory. Protect this location and exported PDFs using OS permissions and encrypted storage. Stop the server and clear the setting with `Remove-Item Env:FORENSICLENS_MODE` before returning to training mode.

## Exercise • Orion Archive

1. Review seven fictional items in Overview. Expect six distinct SHA-256 values and one duplicate. Compare bay.jpg with bay-copy.jpg in Hash Verification.
2. Compare note.txt against revision.txt. The simulated bay number differs. The mismatch cannot establish who made a change or why. The seeded activity includes a stored JPEG check and a note mismatch.
3. Inspect the two PDFs, JPEGs and PNG. The PDF generator uses a fixed reproducibility date. The image times lack offsets. Review these separately from observed UTC activity.
4. Export the inventory and investigation PDFs. Compare with [expected values](demo/expected.json). Only the selected evidence ID and outcome are logged for comparison, so record comparison provenance separately if needed.

### Fictional evidence preview

![Orion Archive simulated floor plan with bay 03 highlighted](demo/layout.png)

## Reproduce and test

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
~~~

The committed fixtures are ready to use. Running `.\.venv\Scripts\python.exe demo.py` replaces only the seven named training files and their expected manifest. Encoder versions and platforms can change bytes. Review any changes before replacing a baseline.

## Public deployment checklist

Use Python 3.12, requirements.txt and requirements-lock.txt, the root app.py entry point, .streamlit/config.toml and the demo directory. Run from the repository root. Leave FORENSICLENS_MODE unset. Never deploy local databases, private files, secrets or the virtual environment. Confirm the training badge and absence of file controls before sharing. Apply hosting resource and session limits. Publishing requires owner approval.

See [architecture and limitations](ARCHITECTURE.md).
