#!/usr/bin/env python3
"""Vyrobí testovací PDF s MÁLO systémy (krátký oříznutý obsah).

Proč: na plné notové stránce (ave.pdf) je ořez vysoký a roztažení malé, takže
se na ní nepozná, jestli roztažení opravdu VYPLNÍ displej. Tenhle fixture má
1–3 systémy vysoko na stránce, takže po ořezu zbývá hodně místa.

Použití: /usr/bin/python3 scripts/make-short-systems-pdf.py /tmp/short.pdf
"""
import sys
import fitz

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/short-systems.pdf"
W, H = fitz.paper_size("a4")           # 595 x 842 bodů


def system(page, y0, lines=5, spacing=9, x0=70, x1=520):
    for i in range(lines):
        y = y0 + i * spacing
        page.draw_line(fitz.Point(x0, y), fitz.Point(x1, y), width=0.7)
    # noty: hlavičky + nožičky, ať je v pásu skutečný inkoust
    x = x0 + 14
    while x < x1 - 14:
        yy = y0 + 2 * spacing
        page.draw_circle(fitz.Point(x, yy), 3.1, fill=(0, 0, 0), color=None)
        page.draw_line(fitz.Point(x + 3.1, yy), fitz.Point(x + 3.1, yy - 22), width=1.0)
        x += 22
    # taktové čáry
    for bx in range(int(x0), int(x1) + 1, 90):
        page.draw_line(fitz.Point(bx, y0), fitz.Point(bx, y0 + (lines - 1) * spacing), width=0.8)


doc = fitz.open()
p1 = doc.new_page(width=W, height=H)
system(p1, 150)
system(p1, 300)
p1.insert_text(fitz.Point(70, 120), "Dva systemy (ma roztažení)", fontsize=9)

p2 = doc.new_page(width=W, height=H)
system(p2, 200)
p2.insert_text(fitz.Point(70, 170), "Jeden system (jen okraje)", fontsize=9)

p3 = doc.new_page(width=W, height=H)
system(p3, 120)
system(p3, 260)
system(p3, 400)
p3.insert_text(fitz.Point(70, 95), "Tri systemy", fontsize=9)

# Jediný systém na stránce — nemá uvnitř co roztahovat, místo jde nad/pod.
p4 = doc.new_page(width=W, height=H)
system(p4, 380)

doc.save(OUT)
print(OUT, doc.page_count, "stran")
