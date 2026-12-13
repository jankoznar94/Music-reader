#!/usr/bin/env python3
"""Sonda: sedí tlačítko skoku a cíl skoku na místě, kam uživatel ťukl/táhl?

Jan (13. 12. 2026): „Je rozbité vytváření skoků. Tlačítko se vytváří na úplně
jiné pozici, než kterou prstem označím.“ Měří se:
  1) tažení obdélníku tlačítka → uložený `jumpPlace` i náhled na obrazovce
     musí ležet tam, kde prst táhl;
  2) ťuknutí na cíl skoku → rámeček `.jump-target-mark` musí být vycentrovaný
     na bod ťuknutí;
  3) totéž po ZAPNUTÍ rámu (ořez) a vertikálního roztažení, kde je přepočet
     souřadnic nejsložitější.
"""
import asyncio
import importlib.util
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "cdp_e2e_harness", os.path.join(_HERE, os.pardir, "cdp-e2e-harness.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
_mod.CDP_HTTP = os.environ.get("NOTY_CDP", _mod.CDP_HTTP)
APP = os.environ.get("NOTY_APP") or "http://localhost:5199/"
Harness, Check, make_pdf = _mod.Harness, _mod.Check, _mod.make_pdf

STATE = r"""
(() => {
  const d = window.__barDev;
  const prev = document.querySelector('.jump-on-btn.preview');
  const r = prev ? prev.getBoundingClientRect() : null;
  const tgt = document.querySelector('.jump-target-mark');
  const tr = tgt ? tgt.getBoundingClientRect() : null;
  const svg = document.querySelector('.annot-layer');
  const sr = svg ? svg.getBoundingClientRect() : null;
  return {
    page: d.currentPage.value,
    crop: { ...d.cropBox.value },
    cssW: d.cssW.value, cssH: d.cssH.value,
    stretch: d.stretchPlan.value ? { extra: d.stretchPlan.value.extra, totalH: d.stretchPlan.value.totalH } : null,
    stage: (() => { const s = document.querySelector('.stage'); const r = s ? s.getBoundingClientRect() : null;
      return r ? { left: r.left, top: r.top, w: r.width, h: r.height } : null; })(),
    rotor: (() => { const s = document.querySelector('.rotor'); const r = s ? s.getBoundingClientRect() : null;
      return r ? { left: r.left, top: r.top, w: r.width, h: r.height } : null; })(),
    svgRect: sr ? { left: sr.left, top: sr.top, w: sr.width, h: sr.height } : null,
    jumpPlace: d.jumpPlace.value ? { ...d.jumpPlace.value } : null,
    preview: r ? { x: r.left, y: r.top, w: r.width, h: r.height } : null,
    targetMark: tr ? { x: tr.left, y: tr.top, w: tr.width, h: tr.height } : null,
    jumpToMark: d.jumpToMark.value ? { ...d.jumpToMark.value } : null,
    jumps: d.jumps.value.length,
  };
})()
"""


async def drag(h, x0, y0, x1, y1, steps=10):
    await h.touch("touchStart", [(x0, y0, 12)])
    await asyncio.sleep(0.05)
    for i in range(1, steps + 1):
        await h.touch("touchMove", [(x0 + (x1 - x0) * i / steps,
                                     y0 + (y1 - y0) * i / steps, 12)])
        await asyncio.sleep(0.02)
    await h.touch("touchEnd", [])
    await asyncio.sleep(0.8)


def near(a, b, tol=6):
    return abs(a - b) <= tol


async def main():
    ok = Check()
    pdf = make_pdf(6)
    async with Harness(APP) as h:
        await h.open()
        await h.open_song(pdf)
        await h.set_tablet(800, 1280, 1)

        # --- 1) tažení tlačítka na startovní stránce
        await h.ev("(() => { window.__barDev.startJumpPlace(); return true; })()")
        await asyncio.sleep(0.5)
        pt = await h.free_point(0.4, 0.7)
        ok("1 je místo na notách", bool(pt), pt)
        x0, y0 = pt["x"] - 120, pt["y"] - 40
        x1, y1 = pt["x"] + 40, pt["y"] + 10
        await drag(h, x0, y0, x1, y1)
        st = await h.ev(STATE)
        print("STAV 1:", json.dumps(st, ensure_ascii=False))
        pv = st["preview"]
        ok("1 náhled tlačítka existuje", bool(pv), st)
        if pv:
            ok("1 levý okraj tlačítka sedí na tažení (odchylka <= 6 px)",
               near(pv["x"], x0), f"taženo x={x0:.0f} → tlačítko x={pv['x']:.0f}")
            ok("1 horní okraj tlačítka sedí na tažení",
               near(pv["y"], y0), f"taženo y={y0:.0f} → tlačítko y={pv['y']:.0f}")
            ok("1 šířka tlačítka sedí na tažení (~160)",
               near(pv["w"], 160), f"tlačítko w={pv['w']:.0f}")
            ok("1 výška tlačítka sedí na tažení (~50)",
               near(pv["h"], 50), f"tlačítko h={pv['h']:.0f}")

        # --- 2) cíl skoku na cílové stránce
        await h.ev("(() => { const d = window.__barDev; d.jumpEnd.value = 1; d.startJumpTarget(); return true; })()")
        await asyncio.sleep(0.4)
        await h.goto(2)
        await asyncio.sleep(0.8)
        pt = await h.free_point(0.4, 0.7)
        ok("2 je místo na cílové stránce", bool(pt), pt)
        await h.finger_tap(pt["x"], pt["y"])
        st = await h.ev(STATE)
        print("STAV 2:", json.dumps(st, ensure_ascii=False))
        tm = st["targetMark"]
        ok("2 rámeček cíle existuje", bool(tm), st)
        if tm and st.get("jumpToMark"):
            cx, cy = tm["x"] + tm["w"] / 2, tm["y"] + tm["h"] / 2
            ok("2 střed rámečku sedí na ťuknutí (x)",
               near(cx, pt["x"], 8), f"ťuk {pt['x']:.0f} → střed {cx:.0f}")
            ok("2 střed rámečku sedí na ťuknutí (y)",
               near(cy, pt["y"], 8), f"ťuk {pt['y']:.0f} → střed {cy:.0f}")

        # --- 3) totéž s rámem (ořez) + roztažením
        await h.ev("(() => { localStorage.setItem('noty.frame','1'); return true; })()")
        await h.ev("(() => { location.reload(); return true; })()")
        await asyncio.sleep(3.0)
        await h.wait_for("!!document.querySelector('.annot-layer')", timeout=40, label="reload")
        await asyncio.sleep(1.5)
        await h.set_tablet(800, 1280, 1)
        st = await h.ev(STATE)
        print("STAV 3 start:", json.dumps(st, ensure_ascii=False))
        await h.ev("(() => { window.__barDev.startJumpPlace(); return true; })()")
        await asyncio.sleep(0.5)
        pt = await h.free_point(0.4, 0.7)
        ok("3 je místo na notách (rám)", bool(pt), pt)
        if pt:
            x0, y0 = pt["x"] - 120, pt["y"] - 40
            x1, y1 = pt["x"] + 40, pt["y"] + 10
            await drag(h, x0, y0, x1, y1)
            st = await h.ev(STATE)
            print("STAV 3:", json.dumps(st, ensure_ascii=False))
            pv = st["preview"]
            ok("3 náhled tlačítka existuje (rám)", bool(pv), st)
            if pv:
                ok("3 levý okraj tlačítka sedí na tažení (rám)",
                   near(pv["x"], x0), f"taženo x={x0:.0f} → tlačítko x={pv['x']:.0f}")
                ok("3 horní okraj tlačítka sedí na tažení (rám)",
                   near(pv["y"], y0), f"taženo y={y0:.0f} → tlačítko y={pv['y']:.0f}")
                ok("3 šířka tlačítka sedí (rám)", near(pv["w"], 160), f"w={pv['w']:.0f}")
                ok("3 výška tlačítka sedí (rám)", near(pv["h"], 50), f"h={pv['h']:.0f}")

    return ok.report()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
