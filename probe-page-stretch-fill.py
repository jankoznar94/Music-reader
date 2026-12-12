#!/usr/bin/env python3
"""Roztažení MUSÍ vždy vyplnit displej — i na krátké stránce s málo systémy.

Jan: „většinou to nejde roztáhnout víc, než jak to udělá automatický ořez…
stále tam zbývá hodně místa nahoře i dole i při maximálním roztažení.“
Příčina byl strop 3,5× na mezeru; teď je strop pryč a stránka s jediným
systémem dostane místo nad/pod.

Fixture: scripts/make-short-systems-pdf.py (1–3 systémy vysoko na stránce).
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
PDF = os.environ.get("NOTY_PDF", "/tmp/short-systems.pdf")

MEAS = """(() => { const d = window.__barDev;
  const c = document.querySelector('canvas.pdf-canvas');
  const el = document.querySelector('.page-area'); const cs = getComputedStyle(el);
  const p = (d.stretchPlan||{}).value;
  return JSON.stringify({
    page: d.currentPage.value,
    canvasH: c ? +parseFloat(c.style.height).toFixed(1) : 0,
    target: el.clientHeight - (parseFloat(cs.paddingTop)||0) - (parseFloat(cs.paddingBottom)||0)
            - 2 * Math.max(0, 15 - (parseFloat(cs.paddingBottom)||0)),
    plan: p ? { extra: +p.extra.toFixed(1), cuts: p.cuts.length,
                padTop: p.padTop != null ? +p.padTop.toFixed(1) : null,
                factors: p.cuts.map(x => +(1 + x.add / (x.y1 - x.y0)).toFixed(1)) } : null,
    f: d.stretchFactor.value,
  }); })()"""

TOP = """(() => { const b=[...document.querySelectorAll('.tb-btn')]
    .find(x => (x.title||'').startsWith('Vycentrovat a preference')); if (b) b.click(); return !!b; })()"""


async def main():
    ok = m.Check()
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

        await h.ev(TOP)
        await asyncio.sleep(0.7)
        await h.ev("""(() => { const b=[...document.querySelectorAll('.zp-btn.prefs-icon')]
            .find(x => (x.title||'').startsWith('Oříznout okraje')); if (b) b.click(); return !!b; })()""")
        await asyncio.sleep(1.8)
        await h.ev(TOP)

        for pg in (1, 2, 3, 4):
            await h.goto(pg)
            await asyncio.sleep(1.3)
            s = json.loads(await h.ev(MEAS))
            print("  str.%d %s" % (pg, s))
            ok("str.%d vyplní displej (±8 px)" % pg,
               abs(s["canvasH"] - s["target"]) <= 8,
               f"canvas {s['canvasH']:.0f} vs cíl {s['target']:.0f}")
            if s["plan"]:
                used = s["plan"]["extra"] > 0
                ok("str.%d se opravdu roztáhla" % pg, used, str(s["plan"]))
                left = s["target"] - s["canvasH"]
                ok("str.%d nezůstalo místo nahoře/dole" % pg, abs(left) <= 8, f"zbytek {left:.1f} px")

        # str. 2 (jediný systém) — klepnutí musí sedět i s posunem nad/pod
        await h.goto(2)
        await asyncio.sleep(1.2)
        await h.annot_toggle()
        await asyncio.sleep(0.4)
        await h.ev("window.__barDev.setTool && window.__barDev.setTool('pen')")
        await asyncio.sleep(0.3)
        info = json.loads(await h.ev("""(() => { const d = window.__barDev;
            const c = document.querySelector('canvas.pdf-canvas');
            const r = c.getBoundingClientRect();
            const p = d.stretchPlan.value;
            const yL = d.cropBox.value.y + 40;          // 40 jednotek pod horním okrajem výřezu
            const yWarp = p.mapY(yL);
            const s = d.cssW.value / d.cropBox.value.w;
            return JSON.stringify({ rect: [r.left, r.top, r.width, r.height],
              pad: p.padTop != null ? p.padTop : 0,
              yL: yL, yWarp: yWarp, s: s,
              screenY: (yWarp - d.cropBox.value.y) * s }); })()"""))
        s = info["s"]
        tx = info["rect"][0] + info["rect"][2] * 0.5
        ty = info["rect"][1] + info["screenY"]
        expect = json.loads(await h.ev(
            "JSON.stringify(window.__barDev.stretchPlan.value.unmapY(%f))" % info["yWarp"]))
        await h.pen_tap(tx, ty)
        await asyncio.sleep(0.6)
        it = await h.ev("""(() => { const a = window.__barDev.annotations.value.items;
            const i = a[a.length-1]; return i ? JSON.stringify({y: i.y,
              py: i.points && i.points[0] ? i.points[0].y : null}) : 'none'; })()""")
        got = json.loads(it).get("py") if it != "none" else None
        print("  klepnutí na str. 2: ťuknuto v px", round(ty - info["rect"][1], 1),
              "| uloženo", got, "| očekáváno", expect)
        ok("str. 2: klepnutí se přepočte zpět (posun nad/pod)",
           got is not None and abs(got - expect) <= 6, f"{got} vs {expect}")
    return ok.report()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
