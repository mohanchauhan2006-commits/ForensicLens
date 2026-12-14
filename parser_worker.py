import io
import json
import sys
import warnings
import logging

logging.disable(logging.CRITICAL)


def inspect(data, kind):
    stream = io.BytesIO(data)
    if kind == "TXT":
        # Plain text has no universal magic number.
        text = data.decode("utf-8-sig")
        if not text.strip() or text.startswith("%PDF-") or any(
            ord(c) < 32 and c not in "\r\n\t" for c in text
        ):
            raise ValueError
        return {"Encoding": "UTF-8", "Lines": len(text.splitlines()), "Characters": len(text)}
    if kind == "PDF":
        from pypdf import PdfReader
        if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
            raise ValueError
        pdf = PdfReader(stream, strict=True)
        if pdf.is_encrypted or not 1 <= len(pdf.pages) <= 500:
            raise ValueError
        info = pdf.metadata or {}
        return {"Pages": len(pdf.pages), **{
            key: str(info["/" + key])[:500] for key in
            ("Title", "Author", "Subject", "Creator", "Producer", "CreationDate", "ModDate", "Keywords")
            if "/" + key in info}}
    from PIL import Image, ExifTags
    warnings.simplefilter("error", Image.DecompressionBombWarning)
    Image.MAX_IMAGE_PIXELS = 12000000
    if kind == "JPEG" and not data.endswith(b"\xff\xd9"):
        raise ValueError
    if kind == "PNG" and not data.endswith(b"IEND\xaeB\x60\x82"):
        raise ValueError
    with Image.open(stream, formats=[kind]) as im:
        im.verify()
    with Image.open(io.BytesIO(data), formats=[kind]) as im:
        if getattr(im, "n_frames", 1) != 1:
            raise ValueError
        im.load()
        exif = im.getexif()
        meta = {"Width": im.width, "Height": im.height, "Mode": im.mode}
        for group in (exif, exif.get_ifd(34665) if 34665 in exif else {}):
            for tag, value in group.items():
                if tag in ExifTags.TAGS and not isinstance(value, bytes) and tag not in (34665, 34853):
                    meta[ExifTags.TAGS[tag]] = str(value)[:500]
        if 34853 in exif:
            for tag, value in exif.get_ifd(34853).items():
                meta[ExifTags.GPSTAGS.get(tag, str(tag))] = str(value)[:500]
        return meta


if __name__ == "__main__":
    try:
        if sys.platform.startswith("linux"):
            import resource
            resource.setrlimit(resource.RLIMIT_AS, (768 << 20, 768 << 20))
        result = json.dumps(inspect(sys.stdin.buffer.read(), sys.argv[1]))
        if len(result) > 65536:
            raise ValueError
        print(result)
    except Exception:
        sys.exit(1)
