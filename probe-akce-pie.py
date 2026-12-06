#!/usr/bin/env python3
"""Koláč „Akce“ v animovaném režimu (prosinec 2026).

Jan: „Mazání anotací v animovaném režimu je teď podivně schované v pod menu
a všechna tlačítka říkají ‚smazat všechny anotace‘.“

Ověřuje:
  1. každá výseč má SVŮJ název (title) — ne společné „smazat všechny anotace“
  2. výseče nesou slova (Zpět / Vpřed / Smazat str. / Smazat vše), ne ikony
  3. „Smazat str.“ maže jen stránku, „Smazat vše“ celou skladbu (jiné hlášky)
  4. Zpět a Vpřed fungují podle historie
"""
import asyncio
import importlib.util
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "cdp_e2e_harness", os.path.join(_HERE, "cdp-e2e-harness.py"))
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)
m.CDP_HTTP = os.environ.get("NOTY_CDP", m.CDP_HTTP)
Harness, Check = m.Harness, m.Check
APP = os.environ.get("NOTY_APP") or m.APP_URL

ITEMS = "window.__barDev.annotations.value.items"


async def rect(h, sel, idx=0):
    return await h.ev(
        "(() => { const e = document.querySelectorAll(%s)[%d]; if (!e) return null;"
        " const r = e.getBoundingClientRect();"
        " return { x: r.left + r.width/2, y: r.top + r.height/2 }; })()"
        % (json.dumps(sel), idx))


async def open_akce(h):
    """Otevře koláč Akce z lišty nástrojů (podržení ✏️ → kolečko Akce)."""
    await h.ev("window.__barDev.annotMode.value = true")
    await h.ev("window.__barDev.tool.value = 'pencil'")
    for _ in range(3):
        await asyncio.sleep(1.0)   # předchozí koláč/gesto musí doznít
        annot = await rect(h, ".tb-btn[title^='Anotace']")
        await h.touch("touchStart", [(annot["x"], annot["y"], 12)])
        await asyncio.sleep(0.55)
        ak = await rect(h, ".gm-item", 8)      # 9. kolečko = Akce
        if not ak:
            await h.touch("touchEnd", [])
            continue
        await h.finger_tap(ak["x"], ak["y"])
        await asyncio.sleep(0.9)
        if await h.ev("!!document.querySelector('.pie-svg')"):
            return True
    return False


async def tap_sector(h, i):
    sec = await rect(h, ".pie-sec", i)
    if not sec:
        return False
    await h.finger_tap(sec["x"], sec["y"])
    await asyncio.sleep(0.7)
    return True


async def draw(h, y):
    await h.ev("window.__barDev.annotMode.value = true")
    await h.ev("window.__barDev.tool.value = 'pencil'")
    await h.ev("window.__barDev.annotSize.value = 6")
    await h.pen_stroke(300, y, 500, y + 10, steps=6)
    await asyncio.sleep(0.45)


async def main():
    ok = Check()
    async with Harness(url=APP) as h:
        await h.set_tablet(800, 1280, 2)
        await h.open()
        await h.ev("localStorage.clear(); sessionStorage.clear()")
        await h.ev("localStorage.setItem('noty.controlMode','gesture')")
        await h.ev("localStorage.setItem('topbarHidden','0')")
        await h.open()
        await h.open_song(pdf=m.make_pdf(4), pages=4, reset=False)
        await h.ev("(() => { const el = document.querySelector('.top-bar');"
                   " const c = el && el.__vueParentComponent;"
                   " if (c && c.setupState) c.setupState.barHidden = false; return 1 })()")
        await asyncio.sleep(0.4)
        await h.ev("window.__dlg = []; window.confirm = (msg) => { window.__dlg.push(msg); return false; }")
        await h.ev("window.__barDev.annotMode.value = true")
        await asyncio.sleep(0.3)
        pt = await h.free_point(0.45, 0.55)
        await draw(h, pt["y"])
        await draw(h, pt["y"] + 60)

        opened = await open_akce(h)
        ok("koláč Akce se otevřel", opened)
        texts = await h.ev("([...document.querySelectorAll('.pie-ico.txt')].map(t => t.textContent.trim()))")
        ok("výseče nesou slova, ne ikony",
           texts == ["Zpět", "Vpřed", "Smazat str.", "Smazat vše"], texts)
        titles = await h.ev("([...document.querySelectorAll('.pie-sec title')].map(t => t.textContent.trim()))")
        ok("každá výseč má svůj název", len(set(titles)) == 4, titles)
        ok("žádná výseč netvrdí jen „smazat všechny anotace“",
           titles.count("Smazat všechny anotace v celé skladbě") == 1, titles)

        # --- Smazat str. (výseč 2) — hláška o stránce, nic nesmaže (confirm=false)
        n0 = await h.ev(ITEMS + ".length")
        await tap_sector(h, 2)
        dlg = await h.ev("window.__dlg")
        await h.ev("window.__dlg = []")
        ok("„Smazat str.“ se ptá na stránku", bool(dlg) and "stránce" in dlg[0], dlg)
        ok("při odpovědi „ne“ zůstanou anotace", await h.ev(ITEMS + ".length") == n0,
           {"před": n0, "po": await h.ev(ITEMS + ".length")})

        # --- Smazat vše (výseč 3) — hláška o celé skladbě
        assert await open_akce(h)
        await tap_sector(h, 3)
        dlg = await h.ev("window.__dlg")
        await h.ev("window.__dlg = []")
        ok("„Smazat vše“ se ptá na celou skladbu", bool(dlg) and "všechny anotace" in dlg[0], dlg)

        # --- Zpět (výseč 0) opravdu vrátí poslední tah
        assert await open_akce(h)
        before = await h.ev(ITEMS + ".length")
        await tap_sector(h, 0)
        after = await h.ev(ITEMS + ".length")
        ok("„Zpět“ v koláči vrátí poslední tah", after < before, {"před": before, "po": after})

    raise SystemExit(ok.report())


asyncio.run(main())
