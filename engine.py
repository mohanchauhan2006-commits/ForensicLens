import hashlib
import json
import re
import sqlite3
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIMIT = 5 * 1024**2
TYPES = {".jpg":"JPEG", ".jpeg":"JPEG", ".png":"PNG", ".pdf":"PDF", ".txt":"TXT"}
NOTICE = ("Embedded metadata can be modified. Embedded times without offsets have unknown time zones. "
          "Observed times use the application clock. Matching hashes indicate byte equality only. "
          "The hash-linked log is a demonstration audit mechanism, not a legally certified or "
          "tamper-proof chain of custody. No attribution or authenticity is established.")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def hashes(data):
    return hashlib.sha256(data).hexdigest(), hashlib.sha512(data).hexdigest()


def analyze(name, data):
    if not 0 < len(data) <= LIMIT or not re.fullmatch(r"[\w ()-][\w ().-]{0,149}", name):
        raise ValueError("Use a simple filename and a non-empty file up to 5 MiB.")
    kind = TYPES.get(Path(name).suffix.lower())
    if not kind:
        raise ValueError("Unsupported extension.")
    try:
        proc = subprocess.run([sys.executable, "-I", str(ROOT / "parser_worker.py"), kind],
                              input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=10, check=True)
        return kind, json.loads(proc.stdout)
    except (ValueError, subprocess.SubprocessError, OSError):
        raise ValueError("Invalid, encrypted, unsupported or overly complex file.") from None


def connect(path=":memory:"):
    db = sqlite3.connect(path, check_same_thread=False, timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript("""
    PRAGMA foreign_keys=ON;
    CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY, description TEXT, created TEXT);
    CREATE TABLE IF NOT EXISTS evidence(
      id TEXT PRIMARY KEY, cid TEXT REFERENCES cases, name TEXT, kind TEXT, size INTEGER,
      observed TEXT, sha256 TEXT, sha512 TEXT, metadata TEXT, duplicate TEXT, original BLOB);
    CREATE TABLE IF NOT EXISTS events(
      seq INTEGER PRIMARY KEY, cid TEXT REFERENCES cases, eid TEXT, observed TEXT,
      action TEXT, previous TEXT, digest TEXT);
    """)
    return db


def rows(db, table, cid):
    query = {"events":"SELECT * FROM events WHERE cid=? ORDER BY seq",
             "evidence":"""SELECT id,name,kind,size,observed,sha256,sha512,metadata,duplicate
                           FROM evidence WHERE cid=? ORDER BY rowid"""}[table]
    return [dict(r) for r in db.execute(query, (cid,))]


def link(*fields):
    return hashes(json.dumps(fields, separators=(",", ":")).encode())[0]


def log(db, cid, eid, action, stamp):
    last = db.execute("SELECT digest FROM events WHERE cid=? ORDER BY seq DESC LIMIT 1",
                      (cid,)).fetchone()
    fields = (cid, eid, stamp, action, last[0] if last else "0"*64)
    db.execute("INSERT INTO events VALUES(NULL,?,?,?,?,?,?)", (*fields, link(*fields)))


def intact(events):
    prev = "0"*64
    for row in events:
        if row["previous"] != prev or row["digest"] != link(
            row["cid"], row["eid"], row["observed"], row["action"], prev
        ):
            return False
        prev = row["digest"]
    return bool(events) and events[0]["action"] == "Case opened"


def create(db, description):
    if not 1 <= len(description.strip()) <= 500:
        raise ValueError("Enter a case description (1–500 characters).")
    cid, stamp = "FL-" + uuid.uuid4().hex[:12].upper(), now()
    with db:
        db.execute("INSERT INTO cases VALUES(?,?,?)", (cid, description.strip(), stamp))
        log(db, cid, "", "Case opened", stamp)
    return cid


def ingest(db, cid, name, data):
    kind, meta = analyze(name, data)
    a, b = hashes(data)
    eid = "EV-" + uuid.uuid4().hex[:12].upper()
    with db:
        db.execute("BEGIN IMMEDIATE")
        stamp = now()
        prior = db.execute("""SELECT id FROM evidence WHERE cid=? AND sha256=? AND sha512=?
                            ORDER BY rowid LIMIT 1""", (cid, a, b)).fetchone()
        db.execute("INSERT INTO evidence VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                   (eid,cid,name,kind,len(data),stamp,a,b,json.dumps(meta),prior[0] if prior else "",data))
        log(db,cid,eid,"Duplicate ingested" if prior else "Evidence ingested",stamp)
    return eid


def verify(db, cid, eid, candidate=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        item = db.execute("SELECT * FROM evidence WHERE cid=? AND id=?", (cid,eid)).fetchone()
        source = "Stored" if candidate is None else "Candidate"
        if candidate is not None:
            analyze(*candidate)
        pair = hashes(item["original"] if candidate is None else candidate[1])
        match = pair == (item["sha256"],item["sha512"])
        log(db,cid,eid,source + (" match" if match else " mismatch"),now())
        return match, pair


def timeline(items, events):
    result = [dict(source="Observed · UTC", time=e["observed"], event=e["action"], id=e["eid"])
              for e in events]
    for item in items:
        meta = json.loads(item["metadata"])
        for key, offset in (("DateTime","OffsetTime"),("DateTimeOriginal","OffsetTimeOriginal"),
                            ("DateTimeDigitized","OffsetTimeDigitized"),("CreationDate",""),("ModDate","")):
            if key not in meta:
                continue
            raw = meta[key].removeprefix("D:").replace("'","") + meta.get(offset,"")
            fmt = "%Y:%m:%d %H:%M:%S" if offset else "%Y%m%d%H%M%S"
            for suffix in ("%z",""):
                try:
                    dt = datetime.strptime(raw,fmt+suffix)
                except ValueError:
                    continue
                if suffix:
                    dt = dt.astimezone(timezone.utc)
                result.append(dict(source="Embedded · UTC" if suffix else "Embedded · zone unknown",
                                   time=dt.isoformat(), event=key, id=item["id"]))
                break
    return sorted(result,key=lambda r:r["time"])
