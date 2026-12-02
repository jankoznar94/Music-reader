#!/usr/bin/env python3
"""Screenshot panelu rotace s ukládací řadou (kontrola vzhledu)."""
import asyncio
import base64
import importlib.util
import math
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "cdp_e2e_harness", os.path.join(_HERE, os.pardir, "cdp-e2e-harness.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
_mod.CDP_HTTP = os.environ.get("NOTY_CDP", _mod.CDP_HTTP)
APP = os.environ.get("NOTY_APP") or "http://localhost:5174/"
Harness, make_pdf = _mod.Harness, _mod.make_pdf
OUT = os.environ.get("SHOT", "/tmp/rot-panel.png")


async def main():
    async with Harness(APP) as h:
        await h.open()
        await h.open_song(make_pdf(6))
        await h.set_tablet(800, 1280, 1)
        # rotace gestem = panel se otevře sám
        v = await h.ev("(() => { const r = document.querySelector('.viewer').getBoundingClientRect();"
                       " return {cx: r.left + r.width / 2, cy: r.top + r.height * 0.55}; })()")
        R = 90.0
        base = [(-R, 0.0), (R, 0.0), (0.0, -R)]
        def pts(a):
            rad = math.radians(a)
            return [(v["cx"] + dx * math.cos(rad) - dy * math.sin(rad),
                     v["cy"] + dx * math.sin(rad) + dy * math.cos(rad), 12) for (dx, dy) in base]
        await h.touch("touchStart", pts(0.0))
        for i in range(1, 9):
            await h.touch("touchMove", pts(20.0 * i / 8))
            await asyncio.sleep(0.03)
        await h.touch("touchEnd", [])
        await asyncio.sleep(1.2)
        shot = await h.cdp("Page.captureScreenshot", {"format": "png"})
        with open(OUT, "wb") as fh:
            fh.write(base64.b64decode(shot["data"]))
        box = await h.ev("(() => { const p = document.querySelector('.rot-panel');"
                         " if (!p) return null; const r = p.getBoundingClientRect();"
                         " return {x: r.left, y: r.top, w: r.width, h: r.height,"
                         "        vw: innerWidth}; })()")
        print(OUT, box)


if __name__ == "__main__":
    asyncio.run(main())
