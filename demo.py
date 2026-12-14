import json
from PIL import Image, ImageDraw
from reportlab.pdfgen.canvas import Canvas
from engine import ROOT, hashes, analyze, create, ingest, verify

DIR = ROOT / "demo"
NAMES = ["bay.jpg","bay-copy.jpg","layout.png","receipt.pdf","handover.pdf","note.txt","revision.txt"]
DESCRIPTION = "Orion Archive | Fictional handover review. Compare the two bay captures and check whether the revised dispatch note matches the initial copy."


def generate():
    DIR.mkdir(exist_ok=True)
    for name in ("bay.jpg","layout.png"):
        im = Image.new("RGB",(960,540),"#091725")
        draw = ImageDraw.Draw(im)
        draw.text((50,42),"ORION   /   ARCHIVE 07     +     SIMULATION", fill="#56e0ce",font_size=30)
        for i in range(6):
            x = 48+i*146
            draw.rounded_rectangle((x,140,x+125,440),10,fill="#193145",outline="#43899b",width=3)
            draw.text((x+24,175),f"B-{i+1:02}",font_size=28)
            for y in range(240,400,34):
                draw.rectangle((x+18,y,x+103,y+12),fill="#58dbbe" if i==2 else "#385569")
        draw.text((50,476),"BAY STATUS" if name.endswith("jpg") else "FLOOR PLAN",font_size=22)
        exif = Image.Exif()
        exif[271] = "Orion Simulator"
        exif[306] = "2025:04:12 09:15:00"
        im.save(DIR/name,exif=exif)
    (DIR/NAMES[1]).write_bytes((DIR/NAMES[0]).read_bytes())
    for name in NAMES[3:5]:
        c = Canvas(str(DIR/name),invariant=1)
        c.setAuthor("Orion Training Lab")
        c.setTitle(name.split(".")[0].title())
        c.setFont("Helvetica-Bold",22)
        c.drawString(48,740,"ORION   /   "+name[:-4].upper())
        c.setFont("Helvetica",13)
        c.drawString(48,690,"Fictional exercise | Archive 07 | Batch OR-32")
        c.drawString(48,650,"Bay 03 inventory received." if name=="receipt.pdf" else "Review dispatch note versions before sign-off.")
        c.save()
    for i,name in enumerate(NAMES[-2:]):
        (DIR/name).write_bytes(f"Simulation OR-32\nDispatch bay 0{i+3}\n".encode())
    expected = {}
    for name in NAMES:
        data = (DIR/name).read_bytes()
        expected[name] = dict(size=len(data),sha256=hashes(data)[0],sha512=hashes(data)[1],
                              metadata=analyze(name,data)[1])
    (DIR/"expected.json").write_text(json.dumps(expected,indent=2),encoding="utf8")


def seed(db):
    cid = create(db,DESCRIPTION)
    ids = [ingest(db,cid,name,(DIR/name).read_bytes()) for name in NAMES]
    verify(db,cid,ids[0])
    verify(db,cid,ids[-2],(NAMES[-1],(DIR/NAMES[-1]).read_bytes()))
    return cid


if __name__ == "__main__":
    generate()
