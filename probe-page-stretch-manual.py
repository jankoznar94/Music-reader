#!/usr/bin/env python3
"""Ruční roztažení: tlačítka v panelu preferencí + uložení na skladbu.

Dokazuje:
  1. tlačítko „Stáhnout systémy" zmenší stránku (canvas), „Roztáhnout" vrátí,
  2. anotace zůstane NA SVÉM SYSTÉMU (uložená souřadnice se nemění),
  3. hodnota se uloží na skladbu a po restartu appky se načte.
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

STATE = """(() => { const d = window.__barDev;
  const c = document.querySelector('canvas.pdf-canvas');
  const p = (d.stretchPlan||{}).value;
  return JSON.stringify({
    f: d.stretchFactor.value,
    h: c ? +parseFloat(c.style.height).toFixed(1) : 0,
    extra: p ? +p.extra.toFixed(2) : 0,
    vb: document.querySelector('.annot-layer').getAttribute('viewBox'),
    n: d.annotations.value.items.length,
    y: d.annotations.value.items.length ? (d.annotations.value.items[d.annotations.value.items.length-1].y
        != null ? d.annotations.value.items[d.annotations.value.items.length-1].y
        : (d.annotations.value.items[d.annotations.value.items.length-1].points||[{}])[0].y) : null,
  }); })()"""

TOP = """(() => { const b=[...document.querySelectorAll('.tb-btn')]
    .find(x => (x.title||'').startsWith('Vycentrovat a preference')); if (b) b.click(); return !!b; })()"""


async def open_viewer(h, reset=False):
    if reset:
        await h.reset_db()
    await h.set_tablet(800, 1280, 2)
    await h.set_file_input("input[type=file]", PDF)
    await h.wait_for("document.querySelectorAll('.author-group').length > 0", timeout=60, label="upload")
    await h.ev(h.expand_authors_js())
    await h.wait_for("document.querySelectorAll('li.song').length > 0", timeout=10, label="expand")
    await h.click(".song-name")
    await h.wait_for("!!document.querySelector('.tb-page')", timeout=40, label="viewer")
    await h.wait_for("!document.querySelector('.viewer-loading')", timeout=40, label="page")
    await asyncio.sleep(1.0)


async def main():
    ok = m.Check()
    async with m.Harness(url=os.environ.get("NOTY_APP", "http://localhost:5173/")) as h:
        await h.open()
        await open_viewer(h, reset=True)

        await h.ev(TOP)
        await asyncio.sleep(0.7)
        await h.ev("""(() => { const b=[...document.querySelectorAll('.zp-btn.prefs-icon')]
            .find(x => (x.title||'').startsWith('Oříznout okraje')); if (b) b.click(); return !!b; })()""")
        await asyncio.sleep(1.8)
        s1 = json.loads(await h.ev(STATE))
        print("  po zapnutí rámu:", s1)
        ok("automatika roztáhne naplno (faktor 1)", s1["f"] == 1)
        dis = await h.ev("""(() => { const b=[...document.querySelectorAll('.zp-btn.prefs-icon')]
            .find(x => (x.title||'') === 'Roztáhnout systémy');
            return b ? String(!!b.disabled) : 'missing'; })()""")
        ok("na plném roztažení je „Roztáhnout“ vypnuté", dis == "true", str(dis))

        # pero a ťuknutí do posledního pásu
        await h.annot_toggle()
        await asyncio.sleep(0.4)
        await h.ev("window.__barDev.setTool && window.__barDev.setTool('pen')")
        await asyncio.sleep(0.3)
        await h.pen_tap(430, 1120)
        await asyncio.sleep(0.6)
        a1 = json.loads(await h.ev(STATE))
        print("  anotace:", a1["n"], "y =", a1["y"])
        ok("anotace vytvořena", a1["n"] >= 1, str(a1["n"]))

        # Ťuknutí do not panel preferencí zavře — otevřít znovu.
        await h.ev(TOP)
        await asyncio.sleep(0.6)
        # stáhnout o dvě úrovně SKUTEČNÝM tlačítkem v panelu (ne jen funkcí)
        for _ in range(2):
            hit = await h.ev("""(() => { const b=[...document.querySelectorAll('.zp-btn.prefs-icon')]
                .find(x => (x.title||'') === 'Stáhnout systémy k sobě');
                if (!b) return 'missing'; if (b.disabled) return 'disabled'; b.click(); return 'ok'; })()""")
            ok("tlačítko Stáhnout je použitelné", hit == "ok", str(hit))
            await asyncio.sleep(0.7)
        s2 = json.loads(await h.ev(STATE))
        print("  po 2× Stáhnout:", s2)
        ok("faktor klesl na 0,5", abs(s2["f"] - 0.5) < 0.01, str(s2["f"]))
        ok("stránka je nižší", s2["h"] < s1["h"] - 20, f"{s2['h']} < {s1['h']}")
        ok("anotace zůstala na stejném místě not (y se nemění)",
           a1["y"] is not None and abs(s2["y"] - a1["y"]) < 0.01, f"{a1['y']} -> {s2['y']}")

        # zpátky naplno
        for _ in range(2):
            await h.ev("window.__barDev.stretchMore()")
            await asyncio.sleep(0.7)
        s3 = json.loads(await h.ev(STATE))
        ok("zpět na faktor 1 a původní výšku",
           abs(s3["f"] - 1) < 0.01 and abs(s3["h"] - s1["h"]) < 1.5, f"{s3['f']} / {s3['h']}")

        # uložení: nastav 0,75, restart appky, otevři skladbu znovu
        await h.ev("window.__barDev.setStretchFactor(0.75)")
        await asyncio.sleep(0.8)
        await h.open()
        await asyncio.sleep(1.0)
        await h.set_tablet(800, 1280, 2)
        await h.ev(h.expand_authors_js())
        await h.wait_for("document.querySelectorAll('li.song').length > 0", timeout=15, label="expand2")
        await h.click(".song-name")
        await h.wait_for("!!document.querySelector('.tb-page')", timeout=40, label="viewer2")
        await h.wait_for("!document.querySelector('.viewer-loading')", timeout=40, label="page2")
        await asyncio.sleep(1.4)
        s4 = json.loads(await h.ev(STATE))
        print("  po restartu:", s4)
        ok("uložené roztažení se načetlo (0,75)", abs(s4["f"] - 0.75) < 0.01, str(s4["f"]))
    return ok.report()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
