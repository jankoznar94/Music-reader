#!/usr/bin/env python3
"""Kolik prostoru která stránka reálně získá (roztažení po stránkách)."""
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

MEAS = """(() => { const d = window.__barDev; const p = d.stretchPlan && d.stretchPlan.value;
  const c = document.querySelector('canvas.pdf-canvas');
  return JSON.stringify({ page: d.currentPage.value,
    extra: p ? +p.extra.toFixed(1) : 0,
    cuts: p ? p.cuts.length : 0,
    factors: p ? p.cuts.map(x => +(1 + x.add / (x.y1 - x.y0)).toFixed(2)) : [],
    cssH: c ? +parseFloat(c.style.height).toFixed(0) : 0 }); })()"""


async def main():
    async with m.Harness(url=os.environ.get("NOTY_APP", "http://localhost:5173/")) as h:
        await h.open()
        await h.set_tablet(800, 1280, 2)
        await h.reset_db()
        await h.set_file_input("input[type=file]", PDF)
        await h.wait_for("document.querySelectorAll('.author-group').length > 0", timeout=60, label="upload")
        await h.ev(h.expand_authors_js())
        await h.wait_for("document.querySelectorAll('li.song').length > 0", timeout=10, label="expand")
        await h.click(".song-name")
        await h.wait_for("!!document.querySelector('.tb-page')", timeout=40, label="viewer")
        await h.wait_for("!document.querySelector('.viewer-loading')", timeout=40, label="page")
        await asyncio.sleep(1.0)
        await h.ev("""(() => { const b=[...document.querySelectorAll('.tb-btn')]
            .find(x => (x.title||'').startsWith('Vycentrovat a preference')); if (b) b.click(); return !!b; })()""")
        await asyncio.sleep(0.7)
        await h.ev("""(() => { const b=[...document.querySelectorAll('.zp-btn.prefs-icon')]
            .find(x => (x.title||'').startsWith('Oříznout okraje')); if (b) b.click(); return !!b; })()""")
        await asyncio.sleep(1.8)
        await h.ev("""(() => { const b=[...document.querySelectorAll('.tb-btn')]
            .find(x => (x.title||'').startsWith('Vycentrovat a preference')); if (b) b.click(); return !!b; })()""")
        await asyncio.sleep(0.6)
        for pg in (1, 2):
            await h.goto(pg)
            await asyncio.sleep(1.2)
            print("  str.%d %s" % (pg, await h.ev(MEAS)))
            img = await h.ev("document.querySelector('canvas.pdf-canvas').toDataURL('image/png')")
            if isinstance(img, str) and img.startswith("data:image/png"):
                import base64
                open("/tmp/stretch-p%d.png" % pg, "wb").write(base64.b64decode(img.split(",", 1)[1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
