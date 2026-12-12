#!/usr/bin/env python3
"""Roztažená stránka: klepnutí musí sednout na notu, kterou VIDÍŠ.

Dokazuje (nezávisle na výpočtu v aplikaci):
  1. v bitmapě najdu skutečný řádek s osnovou (inkoust),
  2. přepočtu ho na obrazovku přes GEOMETRII, kterou čtu z DOM,
  3. tam ťuknu perem,
  4. uložená anotace musí mít y = unmapY(řádek) — tedy souřadnici v PŮVODNÍ
     soustavě stránky (bez roztažení), aby zůstala na notách i po změně
     roztažení,
  5. a vykreslený prvek musí na obrazovce sedět tam, kam se ťuklo.
"""
import asyncio
import importlib.util
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("h", os.path.join(_HERE, "cdp-e2e-harness.py"))
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)
m.CDP_HTTP = os.environ.get("NOTY_CDP", m.CDP_HTTP)

PDF = os.environ.get("NOTY_PDF", os.path.join(_HERE, "scripts/fixtures/ave.pdf"))

# Vrátí řádky bitmapy s inkoustem a geometrii dlaždice (bez jakéhokoli výpočtu
# aplikace — jen DOM + pixely).
SCAN = """(() => {
  const c = document.querySelector('canvas.pdf-canvas');
  const svg = document.querySelector('.annot-layer');
  const r = c.getBoundingClientRect();
  const vb = (svg.getAttribute('viewBox') || '').split(/\\s+/).map(Number);
  const g = c.getContext('2d');
  const d = g.getImageData(0, 0, c.width, c.height).data;
  const W = c.width, H = c.height;
  const ink = [];
  for (let y = 0; y < H; y++) {
    let n = 0;
    for (let x = 0; x < W; x += 2) {
      const i = (y * W + x) * 4;
      if (d[i] < 130 && d[i+1] < 130 && d[i+2] < 130) n++;
    }
    ink.push(n);
  }
  const bands = []; let s = -1;
  for (let y = 0; y < H; y++) {
    const on = ink[y] > 4;
    if (on && s < 0) s = y;
    if (!on && s >= 0) { bands.push([s, y]); s = -1; }
  }
  if (s >= 0) bands.push([s, H]);
  return JSON.stringify({
    rect: [r.left, r.top, r.width, r.height],
    vb, dev: [W, H],
    css: [parseFloat(c.style.width), parseFloat(c.style.height)],
    bands,
  });
})()"""


async def main():
    ok = m.Check()
    async with m.Harness(url=os.environ.get("NOTY_APP", "http://localhost:5173/")) as h:
        await h.open()
        await h.set_tablet(800, 1280, 2)
        await h.reset_db()
        await h.set_file_input("input[type=file]", PDF)
        await h.wait_for("document.querySelectorAll('.author-group').length > 0",
                         timeout=60, label="upload")
        await h.ev(h.expand_authors_js())
        await h.wait_for("document.querySelectorAll('li.song').length > 0", timeout=10, label="expand")
        await h.click(".song-name")
        await h.wait_for("!!document.querySelector('.tb-page')", timeout=40, label="viewer")
        await h.wait_for("!document.querySelector('.viewer-loading')", timeout=40, label="page")
        await asyncio.sleep(1.0)

        # rám zapnout
        await h.ev("""(() => { const b=[...document.querySelectorAll('.tb-btn')]
            .find(x => (x.title||'').startsWith('Vycentrovat a preference')); if (b) b.click(); return !!b; })()""")
        await asyncio.sleep(0.7)
        await h.ev("""(() => { const b=[...document.querySelectorAll('.zp-btn.prefs-icon')]
            .find(x => (x.title||'').startsWith('Oříznout okraje')); if (b) b.click(); return !!b; })()""")
        await asyncio.sleep(1.8)
        await h.ev("""(() => { const b=[...document.querySelectorAll('.tb-btn')]
            .find(x => (x.title||'').startsWith('Vycentrovat a preference')); if (b) b.click(); return !!b; })()""")
        await asyncio.sleep(0.6)

        plan = await h.ev("""(() => { const p = (window.__barDev.stretchPlan||{}).value;
            return p ? JSON.stringify({cuts: p.cuts.length, extra: p.extra}) : 'null'; })()""")
        print("  plán roztažení:", plan)
        ok("stránka se roztahuje", plan != "null", plan)

        scan = json.loads(await h.ev(SCAN))
        s = scan["vb"][2] / scan["css"][0]      # jednotky vrstvy na CSS px
        dpr = scan["dev"][0] / scan["css"][0]
        rect = scan["rect"]
        print("  viewBox", scan["vb"], "css", scan["css"], "dpr %.2f" % dpr)

        # Vyber pás, který leží POD druhou roztaženou mezerou (tj. systém, který
        # se posunul) — tam je chyba přepočtu nejvíc vidět.
        bands = [b for b in scan["bands"] if b[1] - b[0] > 40]
        print("  pásů inkoustu (výška > 40 px):", len(bands))
        ok("v bitmapě jsou pásy obsahu", len(bands) >= 2, str(bands[:4]))

        target = bands[-1]           # poslední velký pás = dole, nejvíc posunutý
        row_dev = (target[0] + target[1]) // 2
        layer_warped = scan["vb"][1] + row_dev / dpr * s
        css_y = (layer_warped - scan["vb"][1]) * (scan["css"][0] / scan["vb"][2])
        css_x = scan["css"][0] * 0.55
        tx, ty = rect[0] + css_x, rect[1] + css_y
        print("  ťukám na pás %s → obrazovka (%.1f, %.1f)" % (target, tx, ty))

        expect = json.loads(await h.ev(
            "JSON.stringify(window.__barDev.stretchPlan.value.unmapY(%f))" % layer_warped))
        print("  očekávaná souřadnice anotace (bez roztažení): %.2f" % expect)

        # režim anotací + pero
        await h.annot_toggle()
        await asyncio.sleep(0.4)
        await h.ev("window.__barDev.setTool && window.__barDev.setTool('pen')")
        await asyncio.sleep(0.3)
        before = await h.ev("window.__barDev.annotations.value.items.length")
        await h.pen_tap(tx, ty)
        await asyncio.sleep(0.6)
        after = await h.ev("window.__barDev.annotations.value.items.length")
        ok("ťuknutí vytvořilo anotaci", after > before, f"{before} -> {after}")

        it = await h.ev("""(() => { const a = window.__barDev.annotations.value.items;
            const i = a[a.length-1]; if (!i) return 'none';
            return JSON.stringify({ tool: i.tool, y: i.y,
              pts: i.points ? i.points.length : 0,
              py: i.points && i.points[0] ? i.points[0].y : null,
              by: i.y1 != null ? i.y1 : null }); })()""")
        print("  uložená anotace:", it)
        d = json.loads(it) if it != "none" else {}
        got = d.get("y") if d.get("y") is not None else (d.get("py") if d.get("py") is not None else d.get("by"))
        if got is not None:
            print("  naměřeno %.2f vs očekáváno %.2f (rozdíl %.2f)"
                  % (got, expect, abs(got - expect)))
            ok("anotace uložena v původní soustavě (klepnutí sedí na notu)",
               abs(got - expect) <= 6, f"rozdíl {abs(got-expect):.1f}")

        # a vizuálně: prvek musí být tam, kam se ťuklo. Měří se SKUTEČNÝ
        # transform vykresleného <g> (getScreenCTM) — ne přepočet aplikace.
        box = await h.ev("""(() => {
            const a = window.__barDev.annotations.value.items;
            const it = a[a.length-1]; if (!it) return 'none';
            const g = document.querySelector('.annot-layer g[data-id="' + it.id + '"]');
            if (!g || !g.getScreenCTM) return 'none';
            const m = g.getScreenCTM();
            const x = it.x != null ? it.x : (it.points && it.points[0] ? it.points[0].x : null);
            const y = it.y != null ? it.y : (it.points && it.points[0] ? it.points[0].y : null);
            if (x == null || y == null) return 'none';
            const p = new DOMPoint(x, y).matrixTransform(m);
            return JSON.stringify([p.x, p.y]); })()""")
        print("  vykreslený prvek na obrazovce:", box)
        if box != "none":
            bx, by = json.loads(box)
            ok("prvek je tam, kam se ťuklo (± 12 px)", abs(bx - tx) <= 12 and abs(by - ty) <= 12,
               f"rozdíl ({bx-tx:.0f},{by-ty:.0f})")

        img = await h.ev("document.querySelector('canvas.pdf-canvas').toDataURL('image/png')")
        if isinstance(img, str) and img.startswith("data:image/png"):
            import base64
            open("/tmp/stretch-annot.png", "wb").write(base64.b64decode(img.split(",", 1)[1]))
            print("  náhled: /tmp/stretch-annot.png")
    return ok.report()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
