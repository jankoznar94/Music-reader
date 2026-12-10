"""Těžký fixture PDF pro zátěžové sondy: každá stránka = velký JPEG sken.

Proč: na malé vektorové fixture je render stránky ~50 ms a závod
(přednačtení vs. vyhození z cache) se nikdy netrefí. Reálné naskenované noty
se renderují řádově déle, což je přesně stav, při kterém Jan vidí bílou
stránku. Tenhle generátor vyrábí 20stránkový „sken" (bílý papír, osnovy,
velké číslo stránky) jako DCTDecode obrázky.
"""
import io

from PIL import Image, ImageDraw

W, H = 1240, 1754          # ~150 dpi A4


def _page_jpeg(n, pages):
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    top = 220
    for s in range(12):                     # 12 systémů po 5 osnovách
        y = top + s * 118
        for k in range(5):
            d.line([(150, y + k * 10), (W - 150, y + k * 10)], fill=(20, 20, 20), width=3)
        for b in range(1, 5):               # taktové čáry
            x = 150 + b * (W - 300) // 5
            d.line([(x, y), (x, y + 40)], fill=(20, 20, 20), width=3)
        d.ellipse([(196, y + 12), (216, y + 32)], outline=(0, 0, 0), width=3)
        d.ellipse([(560, y + 4), (580, y + 24)], outline=(0, 0, 0), width=3)
    d.text((W // 2 - 40, 60), "Strana %d / %d" % (n, pages), fill=(0, 0, 0))
    d.text((W // 2 - 20, H - 120), "%d" % n, fill=(0, 0, 0))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=88)
    return out.getvalue()


def make_heavy_pdf(pages=20, path="/tmp/noty-blank-stress.pdf"):
    jpegs = [_page_jpeg(i + 1, pages) for i in range(pages)]
    objs = []                                   # index = objnum - 1
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    kids = " ".join("%d 0 R" % (3 + 3 * i) for i in range(pages))
    objs.append(("<< /Type /Pages /Count %d /Kids [%s] >>" % (pages, kids)).encode())
    for i, jpg in enumerate(jpegs):
        page_num = 3 + 3 * i
        cont_num, img_num = page_num + 1, page_num + 2
        objs.append((
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            "/Resources << /XObject << /Im0 %d 0 R >> >> /Contents %d 0 R >>"
            % (img_num, cont_num)).encode())
        stream = b"q 595 0 0 842 0 0 cm /Im0 Do Q\n"
        objs.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"endstream")
        objs.append((
            "<< /Type /XObject /Subtype /Image /Width %d /Height %d "
            "/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode "
            "/Length %d >>\nstream\n" % (W, H, len(jpg))).encode() + jpg + b"\nendstream")

    out = b"%PDF-1.4\n"
    offsets = []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += (b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
            % (len(objs) + 1, xref))
    with open(path, "wb") as fh:
        fh.write(out)
    return path


if __name__ == "__main__":
    p = make_heavy_pdf()
    import os
    print(p, os.path.getsize(p) // 1024, "kB")
