import io
import json
import pytest
from pypdf import PdfReader
from streamlit.testing.v1 import AppTest
import engine as c
from demo import DIR, NAMES, seed
from reports import report


@pytest.mark.parametrize("name,data",[
    ("../x.txt",b"x"),("a.png",b"junk"),("a.jpg",(DIR/"layout.png").read_bytes()),
    ("x.pdf",b"%PDF-1.7\n%%EOF"),("x.exe",b"abc"),("a.txt",b"\x00"),
    ("x.txt",b""),("x.txt",b"a"*(c.LIMIT+1)),("a.txt",b"%PDF-1.5"),
    ("a.png",(DIR/"layout.png").read_bytes()[:-5])])
def test_invalid(name,data):
    with pytest.raises(ValueError):
        c.analyze(name,data)


def test_demo():
    db = c.connect()
    cid = seed(db)
    items = c.rows(db,"evidence",cid)
    events = c.rows(db,"events",cid)
    assert c.intact(events) and len(items)==7
    assert items[1]["duplicate"]==items[0]["id"]
    assert sum(bool(i["duplicate"]) for i in items)==1
    assert events[-1]["action"]=="Candidate mismatch"
    expected = json.loads((DIR/"expected.json").read_text())
    for i in items:
        exp = expected[i["name"]]
        assert all(i[k]==exp[k] for k in ("size","sha256","sha512"))
        assert json.loads(i["metadata"])==exp["metadata"]
        assert i["name"] not in str(events)
        assert db.execute("SELECT original FROM evidence WHERE id=?",(i["id"],)).fetchone()[0]==(DIR/i["name"]).read_bytes()
    assert len({x["source"] for x in c.timeline(items,events)})==3
    case = db.execute("SELECT * FROM cases").fetchone()
    for full in (True,False):
        pages = PdfReader(io.BytesIO(report(case,items,events,full))).pages
        text = "".join(p.extract_text() for p in pages)
        assert items[0]["sha256"] in text and "Candidate mismatch" in text
        assert ("Orion Simulator" in text)==full
    events[2]["action"]="Changed"
    assert not c.intact(events)


def test_local(tmp_path):
    path = tmp_path/"test.sqlite"
    db = c.connect(path)
    a,b = c.create(db,"A"),c.create(db,"B")
    for cid in (a,b):
        eid = c.ingest(db,cid,"sample.txt",b"test")
        assert not c.rows(db,"evidence",cid)[0]["duplicate"]
    db.close()
    db = c.connect(path)
    assert c.verify(db,b,eid)[0]
    db.execute("UPDATE evidence SET original=? WHERE id=?",(b"changed",eid))
    db.commit()
    assert not c.verify(db,b,eid)[0]


def test_pages(monkeypatch,tmp_path):
    monkeypatch.delenv("FORENSICLENS_MODE",raising=False)
    app = AppTest.from_file("app.py",default_timeout=90).run()
    assert not app.exception
    for page in app.radio[0].options:
        app.radio[0].set_value(page).run()
        assert not app.exception and app.title[0].value==page
        assert not app.get("file_uploader")
        if page=="Hash Verification":
            app.button[0].click().run()
            assert app.success
        if page=="Reports":
            assert len(app.get("download_button"))==2
    monkeypatch.setenv("FORENSICLENS_MODE","local")
    monkeypatch.setenv("FORENSICLENS_HOME",str(tmp_path))
    app = AppTest.from_file("app.py",default_timeout=90).run()
    app.text_area[0].input("Testing")
    app.button[0].click().run()
    app.radio[0].set_value("Evidence Upload").run()
    assert not app.exception and app.get("file_uploader")
    app.get("file_uploader")[0].upload("lab.txt", b"training", "text/plain")
    app.button[0].click().run()
    assert not app.exception and app.success
    app.radio[0].set_value("Hash Verification").run()
    app.get("file_uploader")[0].upload("other.txt", b"different", "text/plain").run()
    app.button[0].click().run()
    assert not app.exception and app.error[0].value == "Digest mismatch"


def test_deployment_config():
    import tomllib
    cfg = tomllib.loads((c.ROOT / ".streamlit/config.toml").read_text(encoding="utf8"))
    assert cfg["server"]["maxUploadSize"] * 1024**2 == c.LIMIT
    assert not cfg["server"]["enableStaticServing"]
    assert cfg["client"]["showErrorDetails"] == "none"

