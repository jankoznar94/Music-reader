#!/usr/bin/env python3
"""Symetrie koláče (prosinec 2026).

Jan: „Mezera mezi jednotlivými dílky je blíž k prostředku užší a dál od středu
se rozšiřuje. Mezera by měla být po celé délce úseku stejná. Nechci, aby to
vypadalo jako když to rozkrájíme nožem a pak oddělíme. … A vybraný dílek by
neměl mít průhledné pozadí.“

Ověřuje na skutečně vykreslených cestách (atribut `d`):
  1. hrany sousedních výsečí jsou rovnoběžné a stejně daleko na OBOU koncích
     (mezera se směrem ven nerozšiřuje)
  2. mezera má rozumnou šířku (5–12 px)
  3. vybraná výseč má PLNÝ podklad (žádná alfa)
"""
import asyncio
import importlib.util
import json
import os
import re

_HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "cdp_e2e_harness", os.path.join(_HERE, "cdp-e2e-harness.py"))
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)
m.CDP_HTTP = os.environ.get("NOTY_CDP", m.CDP_HTTP)
Harness, Check = m.Harness, m.Check
APP = os.environ.get("NOTY_APP") or m.APP_URL


async def rect(h, sel, idx=0):
    return await h.ev(
        "(() => { const e = document.querySelectorAll(%s)[%d]; if (!e) return null;"
        " const r = e.getBoundingClientRect();"
        " return { x: r.left + r.width/2, y: r.top + r.height/2 }; })()"
        % (json.dumps(sel), idx))


def parse_edges(d):
    """Z cesty výseče vytáhne dvě rovné hrany (start a end) jako úsečky.

    Cesta: M sIn L sOut A r1 r1 0 large 1 eOut L eIn A r0 r0 0 large 0 sIn Z
    (oblouk nese i koncový bod eOut, proto se čte po příkazech, ne po číslech).
    """
    num = re.compile(r'-?\d+(?:\.\d+)?(?:e[-+]?\d+)?')
    seq = [(c, [float(x) for x in num.findall(v)])
           for c, v in re.findall(r'([MLAZ])([^MLAZ]*)', d)]
    start = end = None
    if seq and seq[0][0] == 'M' and len(seq) > 1 and seq[1][0] == 'L':
        start = ((seq[0][1][0], seq[0][1][1]), (seq[1][1][0], seq[1][1][1]))
    # koncový bod prvního oblouku = konec vnější hrany, pak L = vnitřní hrana
    for i, (c, v) in enumerate(seq):
        if c == 'A' and len(v) >= 7 and i + 1 < len(seq) and seq[i + 1][0] == 'L':
            eo = (v[5], v[6])
            ei = (seq[i + 1][1][0], seq[i + 1][1][1])
            end = (eo, ei)
            break
    return start, end


def dist_point_line(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L = (dx * dx + dy * dy) ** 0.5
    if L == 0:
        return ((p[0] - ax) ** 2 + (p[1] - ay) ** 2) ** 0.5
    return abs((p[0] - ax) * dy - (p[1] - ay) * dx) / L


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
        # osmidílný koláč = guma (nejvíc hran, nejlíp vidět)
        await h.ev("window.__barDev.annotMode.value = true")
        await h.ev("window.__barDev.tool.value = 'eraser'")
        await asyncio.sleep(0.3)
        annot = await rect(h, ".tb-btn[title^='Anotace']")
        await h.touch("touchStart", [(annot["x"], annot["y"], 12)])
        await asyncio.sleep(0.45)
        g = await rect(h, ".gm-item", 2)
        await h.finger_tap(g["x"], g["y"])
        await asyncio.sleep(0.9)

        data = await h.ev("""(() => [...document.querySelectorAll('.pie-sec')].map(p => ({
            d: p.getAttribute('d'),
            fill: getComputedStyle(p).fill,
            on: p.classList.contains('on') })))()""")
        ok("koláč má 8 výsečí", len(data) == 8, len(data))

        # --- 1) mezera stejně široká na obou koncích hrany ------------------
        gaps, skew = [], 0.0
        for i in range(len(data)):
            nxt = data[(i + 1) % len(data)]
            _, end = parse_edges(data[i]["d"])
            start, _ = parse_edges(nxt["d"])
            if not end or not start:
                continue
            # vzdálenost začátku a konce další hrany od hrany předchozí výseče
            d1 = dist_point_line(start[0], end[0], end[1])
            d2 = dist_point_line(start[1], end[0], end[1])
            gaps.append((d1 + d2) / 2)
            skew = max(skew, abs(d1 - d2))
        ok("hrany jsou rovnoběžné — mezera se po délce nemění (rozdíl < 0,6 px)",
           skew < 0.6, {"max_rozdil": round(skew, 3)})
        ok("mezera má 5–12 px", gaps and 5 <= min(gaps) and max(gaps) <= 12.5,
           {"min": round(min(gaps), 2), "max": round(max(gaps), 2)})
        ok("všechny mezery jsou stejně široké", gaps and (max(gaps) - min(gaps)) < 0.4,
           {"rozptyl": round(max(gaps) - min(gaps), 3)})

        # --- 2) vybraná výseč má plný podklad --------------------------------
        on = [s for s in data if s["on"]]
        ok("jedna výseč je označená", len(on) == 1, len(on))
        fill = on[0]["fill"] if on else ""
        ok("vybraná výseč není průhledná", bool(fill) and "rgba" not in fill, fill)

    raise SystemExit(ok.report())


asyncio.run(main())
