#!/usr/bin/env python3
"""Screenshoty: lišta v tlačítkovém režimu (800 a 390 px) + řádek úpravy záložky."""
import asyncio
import base64
import importlib.util
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("cdp_e2e_harness", os.path.join(_HERE, "cdp-e2e-harness.py"))
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)
m.CDP_HTTP = os.environ.get("NOTY_CDP", m.CDP_HTTP)
APP = os.environ.get("NOTY_APP") or m.APP_URL
OUT = "/tmp/noty-shots"
os.makedirs(OUT, exist_ok=True)


async def shot(h, name):
    await h.ev("window.scrollTo(0,0)")
    res = await h.cdp("Page.captureScreenshot", {"format": "png"})
    path = os.path.join(OUT, name + ".png")
    with open(path, "wb") as f:
        f.write(base64.b64decode(res["data"]))
    print("shot:", path)


async def main():
    async with m.Harness(url=APP) as h:
        await h.set_tablet(800, 1280, 2)
        await h.open()
        await h.ev("localStorage.clear(); sessionStorage.clear()")
        await h.ev("localStorage.setItem('noty.controlMode','button')")
        await h.ev("localStorage.setItem('topbarHidden','0')")
        await h.open()
        await h.open_song(pdf=m.make_pdf(8), pages=8, reset=False)
        await h.ev("(() => { const el = document.querySelector('.top-bar');"
                   " const c = el && el.__vueParentComponent;"
                   " if (c && c.setupState) c.setupState.barHidden = false; return 1 })()")
        await asyncio.sleep(0.5)
        await shot(h, "btn-800")

        # okno záložek + řádek v úpravě
        await h.ev("(() => { const b = document.querySelector(\".tb-btn[title^='Přidat záložku']\"); b.click(); return 1 })()")
        await asyncio.sleep(0.4)
        await h.set_value(".jump-panel[data-panel='bookmark'] .jp-row .jp-input", "Coda")
        await h.ev("(() => { const b = document.querySelector(\".jump-panel[data-panel='bookmark'] .jp-row .jp-btn.primary\"); b.click(); return 1 })()")
        await asyncio.sleep(0.6)
        await h.ev("(() => { const b = document.querySelector(\".tb-btn[title^='Přidat záložku']\"); b.click(); return 1 })()")
        await asyncio.sleep(0.4)
        await h.ev("(() => { const b = document.querySelector(\".jump-panel[data-panel='bookmark'] .jp-item .jp-icon\"); if (b) b.click(); return !!b })()")
        await asyncio.sleep(0.4)
        await shot(h, "bm-edit-800")

        # úzký telefon
        await h.set_tablet(390, 844, 2)
        await asyncio.sleep(0.6)
        await shot(h, "btn-390")
        info = await h.ev("(() => { const b = document.querySelector('.top-bar');"
                          " return { scrollW: b.scrollWidth, clientW: b.clientWidth }; })()")
        print("lišta na 390:", info)


asyncio.run(main())
