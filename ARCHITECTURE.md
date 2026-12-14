# Architecture and trust boundaries

~~~text
Bundled training set  ─┐
                       ├─ Streamlit → engine → isolated-mode Python parser → JSON properties
Local upload only     ─┘                │
                                        ├─ SQLite cases, evidence and events
                                        ├─ Pandas + Plotly views
                                        └─ ReportLab PDF bytes → download
~~~

## Data lifecycle

The default session owns an in-memory SQLite connection. Local mode uses a persistent file outside the repository. UUID-derived case and evidence keys are unique database keys. An immediate write transaction serializes duplicate lookup, evidence insertion and activity recording. SQLite stores original bytes as BLOBs. No user-supplied path is opened. Comparisons are transient and do not replace the original. Application events contain only sequence, IDs, UTC clock reading, action and links.

The per-case SHA-256 link covers a compact JSON array of case ID, evidence ID, timestamp, action and previous digest. The first predecessor is 64 zeroes. Sequence controls ordering. Link validation can expose inconsistent edits. It cannot detect a rewritten chain or reliably detect tail removal. It does not authenticate the operator, clock, case description, metadata or stored hashes. Rehashing the BLOB is a separate check. The log covers case creation, ingestion and verification. This demonstration audit mechanism is neither legally certified nor tamper-proof.

## Input boundary

The app enforces 1 byte through 5 MiB, simple names and a type allowlist. TXT has no universal signature. The parser checks UTF-8 and rejects empty content, most control characters and PDF headers. Printable disguised data can still pass. Pillow restricts decoders by extension, verifies structure, reopens and decodes a single frame within 12 million pixels. PDF parsing checks header, EOF, strict reader, encryption and 1–500 pages. These are structural filters, not malware detection.

The worker takes bytes on stdin and a fixed type argument. It never launches, renders or navigates document content. stderr is discarded. The timeout is ten seconds per file with a 768 MiB address-space limit on Linux. Windows lacks that memory cap. Python isolated mode is not an OS sandbox. Use an offline disposable VM with resource limits for untrusted samples. Do not expose local mode to a network. The public app provides no evidence upload controls. Infrastructure logs, browser caches and downloads are outside the app's audit controls.

## Interpretation

Selected nonbinary EXIF and GPS fields, standard PDF information properties, page counts and text statistics are available. Long values are shortened to 500 characters. No OCR, embedded attachments, XMP reconstruction, carving or recovery is performed. Complete supported EXIF and PDF dates with offsets are normalized to UTC. Unknown-zone dates are displayed separately. Unparseable values remain in metadata. Event sequence reflects insertion order even if the system clock moves. Reports escape non-ASCII characters and wrap long fields. Hash equality alone does not establish provenance, intent or time of creation.
