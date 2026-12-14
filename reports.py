import json
import io
import textwrap
from reportlab.pdfgen.canvas import Canvas
from engine import NOTICE, intact, now


def report(case, items, events, full):
    out = io.BytesIO()
    pdf = Canvas(out,pagesize=(612,792))
    y = 0

    def line(value, bold=False):
        nonlocal y
        clean = str(value).encode("ascii","backslashreplace").decode()
        for part in textwrap.wrap(clean,76 if bold else 94,break_on_hyphens=False):
            if y < 54:
                if y:
                    pdf.showPage()
                pdf.setFillColorRGB(.04,.12,.2)
                pdf.rect(0,722,612,70,fill=1,stroke=0)
                pdf.setFillColorRGB(.35,.94,.8)
                pdf.setFont("Helvetica-Bold",14)
                pdf.drawString(44,750,"FORENSICLENS   /   "+case["id"])
                pdf.setFont("Helvetica",10)
                pdf.drawRightString(568,750,"PAGE  %02d" % pdf.getPageNumber())
                y = 697
            pdf.setFillColorRGB(.02,.39,.38) if bold else pdf.setFillColorRGB(.09,.15,.22)
            pdf.setFont("Courier-Bold" if bold else "Courier",11 if bold else 9)
            pdf.drawString(44,y,part)
            y -= 17 if bold else 13

    line("Investigation report" if full else "Evidence inventory",True)
    line("Generated UTC  "+now())
    line("Opened  "+case["created"])
    line(case["description"])
    line(NOTICE)
    line(f"Files {len(items)} | Duplicate copies {sum(bool(i['duplicate']) for i in items)} | "
         + ("Log links consistent" if intact(events) else "LOG LINK ERROR"),True)
    for i in items:
        line(i["id"]+"  /  "+i["name"],True)
        line(f"{i['kind']} | {i['size']} bytes | Observed {i['observed']}")
        line("SHA-256 "+i["sha256"])
        line("SHA-512 "+i["sha512"][:64])
        line("        "+i["sha512"][64:])
        if i["duplicate"]:
            line("Byte match with "+i["duplicate"],True)
        if full:
            for k,v in json.loads(i["metadata"]).items():
                line(k+" = "+str(v))
    line("Observed activity" if full else "Verification findings",True)
    for e in events:
        if full or "match" in e["action"]:
            line("  ".join([e["observed"],e["eid"],e["action"]]))
            if full:
                line("Link  "+e["digest"])
    pdf.save()
    return out.getvalue()
