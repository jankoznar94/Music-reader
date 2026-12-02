#!/usr/bin/env python3
"""Sonda: rectangle select u SKOKU a ZVÝRAZŇOVAČE + duch tlačítka skoku.

Jan (Dec 2026):
  1) „Když vložím tlačítko na startovní stránku, tak tam zůstane viset i když
     listuji na další stránky, abych umístil cíl.“ → náhled se smí kreslit jen
     na stránce, kam byl obdélník položen.
  2) „nešlo by vytváření rozměrů startovního tlačítka předělat že Tří bodů na
     klasické Rectangle select?“ → tažení z rohu do rohu = rozměry tlačítka.
  3) Totéž místo Tří bodů u zvýrazňovače.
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
APP = os.environ.get("NOTY_APP") or "http://localhost:5174/"
Harness, Check, make_pdf = _mod.Harness, _mod.Check, _mod.make_pdf

STATE = r"""
(() => {
  const d = window.__barDev;
  const prev = document.querySelector('.jump-on-btn.preview');
  const r = prev ? prev.getBoundingClientRect() : null;
  return {
    counter: ((document.querySelector('.tb-page') || {}).textContent || '').replace(/\s+/g, ' ').trim(),
    page: d.currentPage.value,
    jumpPlace: d.jumpPlace.value ? { ...d.jumpPlace.value } : null,
    placeMode: d.jumpPlaceMode.value,
    ghost: !!prev,
    ghostBox: r ? { x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height) } : null,
    jumps: d.jumps.value.length,
    savedPlace: d.jumps.value.length ? (d.jumps.value[d.jumps.value.length - 1].place || null) : null,
    hlMode: d.hlMode.value,
    hlCount: d.annotations.value.items.filter(x => x.tool === 'highlighter').length,
    hlLast: (() => { const a = d.annotations.value.items.filter(x => x.tool === 'highlighter'); return a.length ? { poly: a[a.length - 1].poly, x1: a[a.length - 1].x1, y1: a[a.length - 1].y1, x2: a[a.length - 1].x2, y2: a[a.length - 1].y2 } : null; })(),
  };
})()
"""


async def drag(h, x0, y0, x1, y1, steps=10):
    """Tažení PRSTEM (touch) — na tabletu je to hlavní cesta a dřív ho blokoval
    režim „Jen pero“; pero se v této sondě záměrně nepoužívá."""
    await h.touch("touchStart", [(x0, y0, 12)])
    await asyncio.sleep(0.05)
    for i in range(1, steps + 1):
        await h.touch("touchMove", [(x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps, 12)])
        await asyncio.sleep(0.02)
    await h.touch("touchEnd", [])
    await asyncio.sleep(0.8)


async def main():
    ok = Check()
    pdf = make_pdf(6)
    async with Harness(APP) as h:
        await h.open()
        await h.open_song(pdf)
        await h.set_tablet(800, 1280, 1)

        # ---------------------------------------------- 1) tlačítko skoku tažením
        await h.ev("(() => { const d = window.__barDev; d.startJumpPlace(); return d.jumpPlaceMode.value; })()")
        await asyncio.sleep(0.5)
        st = await h.ev(STATE)
        ok("1 režim umisťování běží", st["placeMode"] is True, st)

        pt = await h.free_point(0.3, 0.6)
        ok("1 našlo se místo na notách", bool(pt), pt)
        x0, y0 = pt["x"] - 120, pt["y"] - 40
        x1, y1 = pt["x"] + 40, pt["y"] + 10
        await drag(h, x0, y0, x1, y1)

        st = await h.ev(STATE)
        jp = st["jumpPlace"]
        ok("1 tažení vytvořilo obdélník tlačítka", jp is not None, st)
        if jp:
            # 160 × 50 px na obrazovce při měřítku 1 (zoom 100 %) → vrstva stejně
            ok("1 šířka obdélníku odpovídá tažení (~160)", abs(jp["w"] - 160) <= 6, jp)
            ok("1 výška obdélníku odpovídá tažení (~50)", abs(jp["h"] - 50) <= 6, jp)
            ok("1 obdélník má stránku startu", jp.get("page") == st["page"], jp)
        ok("1 režim po tažení skončil", st["placeMode"] is False, st)
        ok("1 náhled je vidět na startovní stránce", st["ghost"] is True, st)

        # ------------------------------------------------ 2) duch na dalších stránkách
        await h.goto(2)
        await asyncio.sleep(0.8)
        st = await h.ev(STATE)
        ok("2 na jiné stránce duch NENÍ", st["ghost"] is False, st)
        await h.goto(1)
        await asyncio.sleep(0.8)
        st = await h.ev(STATE)
        ok("2 zpět na startovní stránce duch je", st["ghost"] is True, st)

        # ------------------------------------------------- 3) zvýrazňovač tažením
        await h.ev("(() => { const d = window.__barDev; d.toggleJumpMode ? null : null;"
                   " d.jumpPlace.value = null; d.jumpPlaceMode.value = false;"
                   " d.hlMode.value = 'drag';"
                   " if (d.mkPanelOpen) d.mkPanelOpen.value = false;"
                   " d.setTool('highlighter'); return d.tool.value; })()")
        await asyncio.sleep(0.6)
        st = await h.ev(STATE)
        ok("3 zvýrazňovač je v režimu tažení", st["hlMode"] == "drag", st)

        pt = await h.free_point(0.3, 0.6)
        x0, y0 = pt["x"] - 110, pt["y"] - 25
        x1, y1 = pt["x"] + 90, pt["y"] + 15
        await drag(h, x0, y0, x1, y1)

        st = await h.ev(STATE)
        ok("3 tažením vzniklo zvýraznění", st["hlCount"] >= 1, st)
        hl = st["hlLast"]
        if hl and hl.get("poly"):
            ok("3 zvýraznění má 4 rohy", len(hl["poly"]) == 4, hl)
            w = abs(hl["x2"] - hl["x1"])
            hgt = abs(hl["y2"] - hl["y1"])
            ok("3 šířka odpovídá tažení (~200)", abs(w - 200) <= 8, f"{w}")
            ok("3 výška odpovídá tažení (~40)", abs(hgt - 40) <= 8, f"{hgt}")
        else:
            ok("3 zvýraznění má poly", False, hl)

    return ok.report()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
