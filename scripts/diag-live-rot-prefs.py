#!/usr/bin/env python3
"""ŽIVÁ appka: ověří, že tříprsté otočení samo otevře okno preferencí zobrazení.
Jen DOM (produkční build nemá window.__barDev)."""
import asyncio
import importlib.util
import math
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "cdp_e2e_harness", os.path.join(_HERE, os.pardir, "cdp-e2e-harness.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
_mod.CDP_HTTP = os.environ.get("NOTY_CDP", _mod.CDP_HTTP)
APP = os.environ.get("NOTY_APP") or "https://harlequin-music-reader.web.app/"
Harness, Check, make_pdf = _mod.Harness, _mod.Check, _mod.make_pdf

STATE = ("(() => { const r = document.querySelector('.rotor');"
         " const m = r ? new DOMMatrix(getComputedStyle(r).transform) : null;"
         " return { prefs: !!document.querySelector('.prefs-panel'),"
         "          rot: !!document.querySelector('.rot-panel'),"
         "          saves: document.querySelectorAll('.rot-prefs-row .prefs-icon').length,"
         "          deg: m ? +(Math.atan2(m.b, m.a) * 180 / Math.PI).toFixed(2) : 0 }; })()")


async def rotate3(h, cx, cy, deg=25.0, steps=8):
    R = 90.0
    base = [(-R, 0.0), (R, 0.0), (0.0, -R)]

    def pts(a):
        rad = math.radians(a)
        return [(cx + dx * math.cos(rad) - dy * math.sin(rad),
                 cy + dx * math.sin(rad) + dy * math.cos(rad), 12) for (dx, dy) in base]

    await h.touch("touchStart", pts(0.0))
    await asyncio.sleep(0.05)
    for i in range(1, steps + 1):
        await h.touch("touchMove", pts(deg * i / steps))
        await asyncio.sleep(0.03)
    await h.touch("touchEnd", [])
    await asyncio.sleep(1.2)


async def main():
    ok = Check()
    async with Harness(APP) as h:
        await h.open()
        await h.open_song(make_pdf(6))
        await h.set_tablet()
        v = await h.ev("(() => { const r = document.querySelector('.viewer').getBoundingClientRect();"
                       " return {cx: r.left + r.width / 2, cy: r.top + r.height * 0.55}; })()")
        await rotate3(h, v["cx"], v["cy"])
        st = await h.ev(STATE)
        ok("živá appka: rotace proběhla", abs(st["deg"]) >= 10, st)
        ok("živá appka: panel rotace zůstal otevřený", st["rot"] is True, st)
        ok("živá appka: ukládací ikony jsou v něm (2)", st["saves"] >= 2, st)
    return ok.report()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
