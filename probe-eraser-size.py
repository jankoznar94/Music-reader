#!/usr/bin/env python3
"""Volba poloměru gumy a velikosti v panelu (prosinec 2026).

Jan: „poloměr gumy odpovídá úplnému jinému poloměru tužky“, „v koláči mám na
výběr jen 5 poloměrů po obrovských skocích“ a „někdy nejde select zavřít
opětovným kliknutím na select“.

Ověřuje:
  1. guma má VLASTNÍ poloměr — nezávislý na tloušťce tužky
  2. číslo v panelu i v koláči znamená POLOMĚR: mezera po přejetí = 2 × číslo
  3. volba přežije reload (localStorage)
  4. koláč nabízí 8 rozumných kroků a označí ten nejbližší zvolenému číslu
  5. seznam velikostí je VLASTNÍ (ne nativní select) a druhé ťuknutí ho zavře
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

BTN = ".ap-select-row .ap-select-btn"
ITEM = ".ap-size-item"


async def rect(h, sel, idx=0):
    return await h.ev(
        "(() => { const e = document.querySelectorAll(%s)[%d]; if (!e) return null;"
        " const r = e.getBoundingClientRect();"
        " return { x: r.left + r.width/2, y: r.top + r.height/2 }; })()"
        % (json.dumps(sel), idx))


async def size_value(h):
    return await h.ev(
        "(() => { const b = document.querySelector(%s);"
        " return b ? b.textContent.replace(/\\s+/g, ' ').replace('▾', '').trim() : null; })()" % json.dumps(BTN))


async def menu_open(h):
    return bool(await h.ev("!!document.querySelector(%s)" % json.dumps(ITEM)))


async def tap_btn(h):
    r = await rect(h, BTN)
    await h.finger_tap(r["x"], r["y"])
    await asyncio.sleep(0.25)


async def pick_value(h, txt):
    await tap_btn(h)
    hit = await h.ev(
        "(() => { const it = [...document.querySelectorAll(%s)]"
        ".find(e => e.textContent.replace(/\\s+/g, ' ').trim() === %s);"
        " if (!it) return null; const r = it.getBoundingClientRect();"
        " return { x: r.left + r.width/2, y: r.top + r.height/2 }; })()"
        % (json.dumps(ITEM), json.dumps(txt)))
    if not hit:
        return "missing"
    await h.finger_tap(hit["x"], hit["y"])
    await asyncio.sleep(0.25)
    return "ok"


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
        await asyncio.sleep(0.3)
        v = await size_value(h)
        ok("panel ukazuje tloušťku tužky", v == "20 px", {"panel": v})
        await h.ev("window.__barDev.setTool('eraser')")
        await asyncio.sleep(0.3)
        v = await size_value(h)
        ok("poloměr gumy se silnou tužkou nemění (zůstal 8)", v == "8 px", {"panel": v})

        # --- 5) vlastní seznam: otevřít / zavřít / vybrat -------------------
        await tap_btn(h)
        opened = await menu_open(h)
        await tap_btn(h)
        closed = not await menu_open(h)
        ok("druhé ťuknutí na tlačítko seznam zavře", opened and closed,
           {"otevřeno": opened, "zavřeno": closed})
        pick = await pick_value(h, "7 px")
        st = await h.ev("({ size: window.__barDev.eraserSize.value, menu: !!document.querySelector(%s),"
                        " panel: (document.querySelector(%s)||{}).textContent })"
                        % (json.dumps(ITEM), json.dumps(BTN)))
        ok("z panelu jde zvolit poloměr 7 px", pick == "ok" and st["size"] == 7, {"pick": pick, **st})
        ok("po volbě se seznam sám zavře", not st["menu"], st)

        # --- 2) číslo = poloměr, mezera = 2× číslo --------------------------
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
            gap = abs(its[1][0] - its[0][-1])
        ok("mezera po gumě = 2 × poloměr (14 px)", gap is not None and abs(gap - 14) <= 2,
           {"mezera": gap, "kusy": its})

        # --- 3) volba přežije reload --------------------------------------
        await open_song(h)
        await h.annot_toggle()
        await h.ev("window.__barDev.setTool('eraser')")
        await asyncio.sleep(0.3)
        v = await size_value(h)
        ok("poloměr 7 přežil reload", v == "7 px", {"panel": v})

        # --- 4) koláč v animovaném režimu ----------------------------------
        await h.ev("localStorage.setItem('noty.controlMode','gesture')")
        await open_song(h)
        await h.ev("window.__barDev.annotMode.value = true")
        await asyncio.sleep(0.3)
        await h.ev("window.__barDev.setTool('eraser')")
        await asyncio.sleep(0.3)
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
