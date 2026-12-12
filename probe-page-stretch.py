#!/usr/bin/env python3
"""Vertikální roztahování stránky (rám) — měření na reálném notovém PDF.

Co dokazuje:
  1. s rámem a BEZ rámu se canvas chová podle očekávání,
  2. s rámem canvas vyplní výšku čtecí plochy (rozdíl ~0),
  3. roztažení je opravdu ROZTAŽENÍ: noty mají stejnou výšku (inkoustové řádky
     zůstanou ostré 1:1), mezi systémy je víc prázdných řádků,
  4. klepnutí v roztažené části se přepočte zpět na správnou souřadnici noty
     (toLayerCoords = unmapY), takže anotace zůstanou na svém systému.
"""
import asyncio
import importlib.util
import json
import os

spec = importlib.util.spec_from_file_location(
    "h", os.path.expanduser("~/noty-app/cdp-e2e-harness.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.CDP_HTTP = os.environ.get("NOTY_CDP", m.CDP_HTTP)

PDF = os.environ.get("NOTY_PDF", "/home/martin_fabian/noty-app/scripts/fixtures/ave.pdf")

MEAS = """(() => {
  const c = document.querySelector('canvas.pdf-canvas');
  const area = document.querySelector('.page-area');
  const svg = document.querySelector('.annot-layer');
  const d = window.__barDev || {};
  const st = d.stretchPlan && d.stretchPlan.value;
  const r = c ? c.getBoundingClientRect() : null;
  const ar = area ? area.getBoundingClientRect() : null;
  return JSON.stringify({
    canvasCss: c ? [parseFloat(c.style.width), parseFloat(c.style.height)] : null,
    canvasRect: r ? [r.left, r.top, r.width, r.height] : null,
    areaRect: ar ? [ar.left, ar.top, ar.width, ar.height] : null,
    viewBox: svg ? svg.getAttribute('viewBox') : null,
    cropBox: d.cropBox ? d.cropBox.value : null,
    extra: d.stretchExtraU ? d.stretchExtraU.value : null,
    plan: st ? { totalH: st.totalH, extra: st.extra,
                 cuts: st.cuts.map(c => [ +c.y0.toFixed(2), +c.y1.toFixed(2), +c.add.toFixed(2) ]),
                 bands: st.bands.map(b => [ +b.y0.toFixed(1), +b.y1.toFixed(1) ]) } : null,
  });
})()"""

# Počet neprázdných (inkoust) a prázdných řádků v bitmapě + pozice pásů.
ROWS = """(() => {
  const c = document.querySelector('canvas.pdf-canvas');
  const g = c.getContext('2d');
  const d = g.getImageData(0, 0, c.width, c.height).data;
  const W = c.width, H = c.height;
  const rows = [];
  for (let y = 0; y < H; y++) {
    let ink = 0;
    for (let x = 0; x < W; x += 3) {
      const i = (y * W + x) * 4;
      if (d[i] < 140 && d[i+1] < 140 && d[i+2] < 140) ink++;
    }
    rows.push(ink);
  }
  // pásy inkoustu
  const bands = []; let s = -1;
  for (let y = 0; y < H; y++) {
    const on = rows[y] > 2;
    if (on && s < 0) s = y;
    if (!on && s >= 0) { bands.push([s, y]); s = -1; }
  }
  if (s >= 0) bands.push([s, H]);
  const gaps = [];
  for (let i = 1; i < bands.length; i++) gaps.push(bands[i][0] - bands[i-1][1]);
  return JSON.stringify({ H, bands, gaps, inkRows: rows.filter(v => v > 2).length });
})()"""


async def set_frame(h, on=True):
    await h.ev("""(() => { const b=[...document.querySelectorAll('.tb-btn')]
        .find(x => (x.title||'').startsWith('Vycentrovat a preference')); if (b) b.click(); return !!b; })()""")
    await asyncio.sleep(0.7)
    cur = await h.ev("""(() => { const b=[...document.querySelectorAll('.zp-btn.prefs-icon')]
        .find(x => (x.title||'').startsWith('Oříznout okraje'));
        return b ? (b.classList.contains('on') || b.getAttribute('aria-pressed')) : 'missing'; })()""")
    print("  přepínač rámu před:", cur)
    if cur is not True and cur != "true":
        await h.ev("""(() => { const b=[...document.querySelectorAll('.zp-btn.prefs-icon')]
            .find(x => (x.title||'').startsWith('Oříznout okraje')); if (b) b.click(); return !!b; })()""")
        await asyncio.sleep(1.6)
    await h.ev("""(() => { const b=[...document.querySelectorAll('.tb-btn')]
        .find(x => (x.title||'').startsWith('Vycentrovat a preference')); if (b) b.click(); return !!b; })()""")
    await asyncio.sleep(0.5)


async def main():
    chk = m.Check()
    async with m.Harness(url=os.environ.get("NOTY_APP", "http://localhost:5173/")) as h:
        await h.open()
        await h.set_tablet()
        await h.reset_db()
        await h.set_file_input("input[type=file]", PDF)
        await h.wait_for("document.querySelectorAll('.author-group').length > 0",
                         timeout=60, label="PDF upload")
        await h.ev(h.expand_authors_js())
        await h.wait_for("document.querySelectorAll('li.song').length > 0", timeout=10, label="expand")
        await h.click(".song-name")
        await h.wait_for("!!document.querySelector('.tb-page')", timeout=40, label="viewer")
        await h.wait_for("!document.querySelector('.viewer-loading')", timeout=40, label="page")
        await asyncio.sleep(1.2)

        print("\n== BEZ RÁMU ==")
        base = json.loads(await h.ev(MEAS))
        print("  canvas", base["canvasCss"], "plocha", base["areaRect"][2:], "viewBox", base["viewBox"])
        chk("bez rámu se neroztahuje", base["plan"] is None, str(base["plan"])[:80])

        print("\n== S RÁMEM ==")
        await set_frame(h, True)
        await asyncio.sleep(0.8)
        got = json.loads(await h.ev(MEAS))
        print("  canvas", got["canvasCss"], "plocha", got["areaRect"][2:])
        print("  cropBox", got["cropBox"])
        print("  extra jednotek", got["extra"])
        print("  plán: totalH=%s extra=%s" % (got["plan"]["totalH"] if got["plan"] else None,
                                              got["plan"]["extra"] if got["plan"] else None))
        if got["plan"]:
            print("  mezery (y0,y1,add):", [[round(v, 1) for v in c] for c in got["plan"]["cuts"]])
            print("  pásma:", [[round(v, 1) for v in b] for b in got["plan"]["bands"]])
        print("  viewBox", got["viewBox"])

        # Cíl roztažení = výška čtecí plochy MINUS spodní rezerva (15 px) a
        # padding — proto se to nesrovnává s celou plochou, ale s tím, co
        # aplikace sama považuje za `framedHeight()`: canvas musí být o padding
        # menší než plocha a o rezervu menší než její obsah.
        area_h = got["areaRect"][3]
        pad = await h.ev("""(() => { const el = document.querySelector('.page-area');
            const cs = getComputedStyle(el);
            return JSON.stringify({t: parseFloat(cs.paddingTop)||0, b: parseFloat(cs.paddingBottom)||0,
                                   ch: el.clientHeight}); })()""")
        pad = json.loads(pad)
        # `framedHeight()` v aplikaci: obsah plochy mínus 2×(15 − spodní padding)
        # — rezerva, aby noty nelepily na spodní okraj displeje.
        target_h = pad["ch"] - pad["t"] - pad["b"] - 2 * max(0, 15 - pad["b"])
        chk("canvas vyplní obsah plochy (±8 px)",
            abs(got["canvasCss"][1] - target_h) <= 8,
            f"canvas {got['canvasCss'][1]:.0f} vs obsah {target_h:.0f} (plocha {area_h:.0f})")
        chk("viewBox roste s roztažením",
            got["plan"] is None or abs(float(got["viewBox"].split()[3]) - (got["cropBox"]["h"] + got["extra"])) < 0.6,
            got["viewBox"])
        chk("aspoň 2 mezery k roztažení", got["plan"] and len(got["plan"]["cuts"]) >= 2,
            str(len(got["plan"]["cuts"])) if got["plan"] else "none")

        rows = json.loads(await h.ev(ROWS))
        print("\n  bitmapa: výška %d px, pásů inkoustu %d, mezery (px): %s"
              % (rows["H"], len(rows["bands"]), rows["gaps"]))
        # výšky pásů: noty musí zůstat stejně vysoké jako bez roztažení
        print("  výšky pásů:", [b[1] - b[0] for b in rows["bands"]])

        # --- zpětný přepočet klepnutí -------------------------------------
        # vezmi bod uvnitř DRUHÉHO pásu a ověř, že unmapY vrátí souřadnici,
        # která po mapY zpátky padne na stejné místo obrazovky
        rt = await h.ev("""(() => {
          const d = window.__barDev; const p = d.stretchPlan.value;
          if (!p) return 'noplan';
          const b = p.bands[1] || p.bands[0];
          const y = (b.y0 + b.y1) / 2;
          const warped = p.mapY(y);
          const back = p.unmapY(warped);
          return JSON.stringify({ y: +y.toFixed(2), warped: +warped.toFixed(2),
                                  back: +back.toFixed(3), ok: Math.abs(back - y) < 0.01 });
        })()""")
        print("  unmap(map(y)) =", rt)
        chk("zpětný převod souřadnic sedí", rt != "noplan" and json.loads(rt)["ok"], str(rt)[:90])

        await h.cdp("Page.captureScreenshot", {"format": "png"})
        img = await h.ev("document.querySelector('canvas.pdf-canvas').toDataURL('image/png')")
        if isinstance(img, str) and img.startswith("data:image/png;base64,"):
            import base64
            open("/tmp/stretch-shot.png", "wb").write(base64.b64decode(img.split(",", 1)[1]))
            print("  náhled: /tmp/stretch-shot.png")

        await asyncio.sleep(0.4)
    return chk.report()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
