#!/usr/bin/env python3
"""Volba poloměru gumy (prosinec 2026).

Jan: „poloměr gumy odpovídá úplnému jinému poloměru tužky“ a „v koláči mám na
výběr jen 5 poloměrů po obrovských skocích“.

Ověřuje:
  1. guma má VLASTNÍ poloměr — nezávislý na tloušťce tužky
  2. číslo v panelu i v koláči znamená POLOMĚR: mezera po přejetí = 2 × číslo
  3. volba přežije reload (localStorage)
  4. koláč nabízí 8 rozumných kroků a označí ten nejbližší zvolenému číslu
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

SELECT = ".ap-select-row .ap-select"


async def rect(h, sel, idx=0):
    return await h.ev(
        "(() => { const e = document.querySelectorAll(%s)[%d]; if (!e) return null;"
        " const r = e.getBoundingClientRect();"
        " return { x: r.left + r.width/2, y: r.top + r.height/2 }; })()"
        % (json.dumps(sel), idx))


async def open_song(h):
    await h.ev("localStorage.setItem('topbarHidden','0')")
    await h.open()
    await h.wait_for("document.querySelectorAll('.author-group').length > 0", timeout=30, label="library")
    await h.ev(h.expand_authors_js())
    await h.wait_for("document.querySelectorAll('li.song').length > 0", timeout=10, label="authors")
    await h.click(".song-name")
    await h.wait_for("!!document.querySelector('.tb-page')", timeout=40, label="viewer")
    await h.wait_for("!document.querySelector('.viewer-loading')", timeout=40, label="page")
    await asyncio.sleep(1.0)


async def main():
    ok = Check()
    async with Harness(url=APP) as h:
        await h.set_tablet(800, 1280, 2)
        await h.open()
        await h.ev("localStorage.clear(); sessionStorage.clear()")
        await h.ev("localStorage.setItem('noty.controlMode','button')")
        await h.open()
        await h.open_song(pdf=m.make_pdf(4), pages=4, reset=True)
        await h.ev("(() => { const el = document.querySelector('.top-bar');"
                   " const c = el && el.__vueParentComponent;"
                   " if (c && c.setupState) c.setupState.barHidden = false; return 1 })()")
        await asyncio.sleep(0.4)
        await h.annot_toggle()

        # --- 1) nezávislost na tužce ---------------------------------------
        await h.ev("window.__barDev.setTool('pencil')")
        await h.ev("window.__barDev.annotSize.value = 20")
        await asyncio.sleep(0.25)
        ok("panel ukazuje tloušťku tužky", await h.ev("document.querySelector(%s).value" % json.dumps(SELECT)) == "20",
           await h.ev("document.querySelector(%s).value" % json.dumps(SELECT)))
        await h.ev("window.__barDev.setTool('eraser')")
        await asyncio.sleep(0.25)
        v = await h.ev("document.querySelector(%s).value" % json.dumps(SELECT))
        ok("poloměr gumy se silnou tužkou nemění (zůstal 8)", v == "8", {"panel": v})

        # --- 2) číslo = poloměr, mezera = 2× číslo --------------------------
        await h.ev("(() => { const s = document.querySelector(%s);"
                   " s.value = '7'; s.dispatchEvent(new Event('change', { bubbles: true })); return s.value })()" % json.dumps(SELECT))
        await asyncio.sleep(0.3)
        st = await h.ev("({ panel: document.querySelector(%s).value, size: window.__barDev.eraserSize.value })" % json.dumps(SELECT))
        ok("z panelu jde zvolit poloměr 7 px", st["size"] == 7, st)

        pt = await h.free_point(0.45, 0.6)
        y = pt["y"]
        await h.ev("window.__barDev.setTool('pencil')")
        await h.ev("window.__barDev.annotSize.value = 4")
        await h.pen_stroke(250, y, 550, y, steps=4)
        await asyncio.sleep(0.35)
        await h.ev("window.__barDev.setTool('eraser')")
        await asyncio.sleep(0.2)
        await h.touch("touchStart", [(400, y - 30, 12)])
        await h.touch("touchMove", [(400, y + 30, 12)])
        await asyncio.sleep(0.15)
        await h.touch("touchEnd", [])
        await asyncio.sleep(0.4)
        its = await h.ev("window.__barDev.annotations.value.items.filter(i => i.tool === 'pencil').map(i => i.points.map(p => p.x))")
        gap = None
        if its and len(its) == 2:
            gap = max(its[0]) - min(its[1])
            gap = -gap if gap < 0 else gap
            gap = abs(its[1][0] - its[0][-1])
        ok("mezera po gumě = 2 × poloměr (14 px)", gap is not None and abs(gap - 14) <= 2,
           {"mezera": gap, "kusy": its})

        # --- 3) volba přežije reload --------------------------------------
        await open_song(h)
        await h.annot_toggle()
        await h.ev("window.__barDev.setTool('eraser')")
        await asyncio.sleep(0.3)
        v = await h.ev("document.querySelector(%s).value" % json.dumps(SELECT))
        ok("poloměr 7 přežil reload", v == "7", {"panel": v})

        # --- 4) koláč v animovaném režimu ----------------------------------
        await h.ev("localStorage.setItem('noty.controlMode','gesture')")
        await open_song(h)
        await h.ev("window.__barDev.annotMode.value = true")
        await asyncio.sleep(0.3)
        await h.ev("window.__barDev.setTool('eraser')")
        await asyncio.sleep(0.3)
        # koláč se otevírá z nabídky nástrojů: podržet ✏️ a ťuknout na Gumu
        annot = await rect(h, ".tb-btn[title^='Anotace']")
        await h.touch("touchStart", [(annot["x"], annot["y"], 12)])
        await asyncio.sleep(0.4)
        gum = await rect(h, ".gm-item", 2)
        await h.finger_tap(gum["x"], gum["y"])
        await asyncio.sleep(0.7)
        pie = await h.ev("({ kola: document.querySelectorAll('.pie-sec').length,"
                         " on: [...document.querySelectorAll('.pie-sec')].findIndex(e => e.classList.contains('on')) })")
        ok("koláč gumy nabízí 8 poloměrů", pie["kola"] == 8, pie)
        # poloměr 7 → nejbližší stupeň je 6 (index 2 v [2,4,6,8,11,15,20,26])
        ok("označený je stupeň nejbližší zvolenému poloměru (6 px)", pie["on"] == 2, pie)

    raise SystemExit(ok.report())


asyncio.run(main())
