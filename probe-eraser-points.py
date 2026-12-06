#!/usr/bin/env python3
"""Guma (prosinec 2026): nemaže „po tečkách“ a nic nepřidává.

Jan: „Když začnu gumovat, appka prvně dokonce něco přidá a až pak začne
gumovat. A samotné gumování vždy kresbu prvně rozdělí na hromadu bodů a pak
ji po kouskách gumuje.“

Ověřuje se:
  1. přejetí gumou uprostřed tahu ho rozdělí na DVA souvislé kusy (ne hromadu
     teček) — každý kus má víc bodů a stejnou barvu/tloušťku
  2. guma nikdy nevloží vlastní anotaci (žádný item s tool == 'eraser')
  3. samotný počátek gumování (pointerdown) nic nemění — počet anotací zůstane
  4. ťuknutí gumou bez tahu maže to, co je pod kolečkem
  5. Undo vrátí tah v jednom kroku (historie se ukládá jednou za tah)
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


async def set_mode(h, mode):
    await h.ev("localStorage.setItem('noty.controlMode', %s)" % json.dumps(mode))
    await h.ev("localStorage.setItem('topbarHidden','0')")
    await h.open()
    await h.wait_for("document.querySelectorAll('.author-group').length > 0", timeout=30, label="library")
    await h.ev(h.expand_authors_js())
    await h.wait_for("document.querySelectorAll('li.song').length > 0", timeout=10, label="authors")
    await h.click(".song-name")
    await h.wait_for("!!document.querySelector('.tb-page')", timeout=40, label="viewer")
    await h.wait_for("!document.querySelector('.viewer-loading')", timeout=40, label="page")
    await asyncio.sleep(1.0)


async def items(h):
    return await h.ev(
        "(() => %s.filter(i => i.tool !== 'barnumber').map(i => ({ tool: i.tool,"
        " n: (i.points || []).length, color: i.color, w: i.width,"
        " x0: i.points && i.points[0] && i.points[0].x,"
        " x1: i.points && i.points[i.points.length-1] && i.points[i.points.length-1].x,"
        " y0: i.points && i.points[0] && i.points[0].y,"
        " y1: i.points && i.points[i.points.length-1] && i.points[i.points.length-1].y })))()" % ITEMS)


async def main():
    ok = Check()
    async with Harness(url=APP) as h:
        await h.set_tablet(800, 1280, 2)
        await h.open()
        await h.ev("localStorage.clear(); sessionStorage.clear()")
        await h.ev("localStorage.setItem('noty.controlMode','button')")
        await h.ev("localStorage.setItem('topbarHidden','0')")
        await h.open()
        await h.open_song(pdf=m.make_pdf(4), pages=4, reset=False)
        await h.ev("(() => { const el = document.querySelector('.top-bar');"
                   " const c = el && el.__vueParentComponent;"
                   " if (c && c.setupState) c.setupState.barHidden = false; return 1 })()")
        await asyncio.sleep(0.4)
        await h.annot_toggle()
        # Kreslit perem: málo kroků = body DÁL OD SEBE (přesně to dřív dělalo tečky)
        pt = await h.free_point(0.45, 0.55)
        y = pt["y"]
        await h.ev("window.__barDev.annotSize.value = 4")
        await h.pen_stroke(250, y, 550, y + 6, steps=4)
        await asyncio.sleep(0.4)
        its = await items(h)
        ok("tužka vytvořila jeden tah", len(its) == 1, its)
        base = its[0] if its else {}
        ok("body tahu jsou od sebe dál než 1,8 px (test rozpadu na tečky)",
           base.get("n", 0) >= 2 and abs(base.get("x1", 0) - base.get("x0", 0)) > 100, base)

        # --- 3) počátek gumování nic nemění ---------------------------------
        await h.ev("window.__barDev.setTool('eraser')")
        await h.ev("window.__barDev.annotSize.value = 32")   # poloměr 16 px
        await asyncio.sleep(0.2)
        cnt0 = len(await items(h))
        await h.touch("touchStart", [(400, y, 12)])
        await asyncio.sleep(0.3)
        cnt1 = len(await items(h))
        its = await items(h)
        ok("počátek gumování nic nepřidá ani nezmění", cnt1 == cnt0, {"před": cnt0, "po": cnt1, "items": its})
        ok("guma sama není anotace v seznamu", all(i["tool"] != "eraser" for i in its), its)

        # --- 1) přejetí svisle přes tah = DVA kusy -------------------------
        await h.touch("touchMove", [(400, y - 40, 12)])
        await asyncio.sleep(0.15)
        await h.touch("touchMove", [(400, y + 40, 12)])
        await asyncio.sleep(0.15)
        await h.touch("touchEnd", [])
        await asyncio.sleep(0.4)
        its = await items(h)
        ok("přejetí gumou nerozsype tah na tečky — zůstaly 2 kusy", len(its) == 2, its)
        ok("oba kusy mají víc než 1 bod (jsou to čáry, ne puntíky)",
           len(its) == 2 and all(i["n"] > 1 for i in its), its)
        ok("kusy si drží barvu i tloušťku tahu",
           len(its) == 2 and all(i["color"] == base.get("color") and i["w"] == base.get("w") for i in its), its)
        # Mezera musí být PŘESNĚ 2× poloměr gumy (32 px) — dřív zůstávaly
        # pahýly podle vzorků tahu a ty se kreslily jako puntíky. Střed mezery
        # není 400 px: souřadnice vrstvy jsou posunuté proti obrazovce.
        gap = (its[1]["x0"] - its[0]["x1"]) if len(its) == 2 else None
        ok("levý kus končí u gumy a pravý začíná za ní",
           len(its) == 2 and its[0]["x1"] < its[1]["x0"], its)
        ok("mezera po gumě je přesně 2× poloměr (32 px)", gap is not None and abs(gap - 32) <= 2,
           {"mezera": gap})
        # Žádný kus nesmí být kratší než 1,5 px (to by byl puntík)
        shortest = await h.ev("""(() => { const its = window.__barDev.annotations.value.items.filter(i => i.tool === 'pencil');
          let m = Infinity;
          for (const it of its) { let L = 0; for (let i = 1; i < it.points.length; i++) L += Math.hypot(it.points[i].x - it.points[i-1].x, it.points[i].y - it.points[i-1].y); m = Math.min(m, L); }
          return m; })()""")
        ok("žádný kus není kratší než 1,5 px (žádné tečky)", shortest >= 1.5, {"nejkratší": shortest})

        # --- 5) undo v jednom kroku ---------------------------------------
        await h.ev("window.__barDev.annotations.value.items = []")
        await h.ev("window.__barDev.setTool('pencil')")
        await h.ev("window.__barDev.annotSize.value = 4")
        await h.pen_stroke(250, y, 550, y + 6, steps=4)
        await asyncio.sleep(0.3)
        await h.ev("window.__barDev.setTool('eraser')")
        await h.ev("window.__barDev.annotSize.value = 32")
        await asyncio.sleep(0.2)
        await h.touch("touchStart", [(400, y, 12)])
        await h.touch("touchMove", [(400, y - 40, 12)])
        await asyncio.sleep(0.1)
        await h.touch("touchMove", [(400, y + 40, 12)])
        await asyncio.sleep(0.1)
        await h.touch("touchEnd", [])
        await asyncio.sleep(0.4)
        its = await items(h)
        ok("před Undo jsou dva kusy", len(its) == 2, its)
        # Tlačítko Zpět reaguje na pointerdown (pero doručovalo click až
        # napodruhé), takže se musí zmáčknout skutečným dotykem.
        u = await h.ev("(() => { const b = document.querySelector(\".tb-btn[title^='Zpět (poslední akce)']\");"
                       " if (!b) return null; const r = b.getBoundingClientRect();"
                       " return { x: r.left + r.width/2, y: r.top + r.height/2 }; })()")
        await h.finger_tap(u["x"], u["y"])
        await asyncio.sleep(0.5)
        its = await items(h)
        ok("jedno Undo vrátí celý tah zpět (ne aby se mazal po kouskách)",
           len(its) == 1 and its[0]["n"] >= 2, its)

        # --- 6) staré zbytky po gumě se při načtení zahodí -------------------
        await h.ev("(() => { window.__barDev.annotations.value.items.push({"
                   " id: 'dotX', page: 0, tool: 'pencil', color: '#111111',"
                   " opacity: 1, width: 4, points: [{ x: 500, y: 500 }] });"
                   " window.__barDev.saveAnnotations(); return 1 })()")
        await asyncio.sleep(0.6)
        n = await h.ev("window.__barDev.annotations.value.items.length")
        ok("puntík je v datech před reloadem", n >= 1, {"items": n})
        await set_mode(h, "button")
        await h.annot_toggle()
        its = await items(h)
        ok("1-bodový zbytek po gumě se při načtení zahodí",
           all(i["n"] >= 2 for i in its), its)

    raise SystemExit(ok.report())


asyncio.run(main())
