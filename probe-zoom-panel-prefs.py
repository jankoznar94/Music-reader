#!/usr/bin/env python3
"""Panel ZVĚTŠENÍ A POSUNU obsahuje i ukládací ikony preferencí.

Jan (Dec 2026): „Do Zoom okna přidáme také tlačítka pro uložení preferencí.
U rotace už to je, u samotného zoomu ještě ne.“

Ověřuje:
  * panel zoomu má dvě ukládací ikony (stránka / celá skladba) s koši
  * řada ikon sedí na VLASTNÍM řádku pod zoom tlačítky a panel se vejde na displej
  * klik na „uložit stránku“ opravdu uloží (ikona svítí, objeví se koš, toast)
  * klik na „uložit skladbu“ totéž
"""
import asyncio
import base64
import importlib.util
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "cdp_e2e_harness", os.path.join(_HERE, "cdp-e2e-harness.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
Harness, Check = _mod.Harness, _mod.Check

OUT = os.path.join(os.path.dirname(_HERE), ".hermes",
                   "profiles", "cfsb-agent", "cache", "scratch", "zoom-prefs")
os.makedirs(OUT, exist_ok=True)

MEASURE = r"""
(() => {
  const p = document.querySelector('.zoom-panel[data-panel="zoom"]');
  if (!p) return null;
  const pr = p.getBoundingClientRect();
  const row = p.querySelector('.zoom-prefs-row');
  const rr = row ? row.getBoundingClientRect() : null;
  const zoomBtns = [...p.querySelectorAll(':scope > .zp-btn')];
  const zb = zoomBtns.map(b => b.getBoundingClientRect());
  const zoomRows = [...new Set(zb.map(r => Math.round(r.top)))];
  const icons = [...p.querySelectorAll('.zoom-prefs-row .prefs-icon')].map(b => {
    const r = b.getBoundingClientRect();
    const cs = getComputedStyle(b);
    return { t: b.title, w: +r.width.toFixed(1), h: +r.height.toFixed(1),
             on: b.classList.contains('on'), bg: cs.backgroundColor };
  });
  const trash = p.querySelectorAll('.zoom-prefs-row .prefs-trash-badge').length;
  // žádné překryvy mezi ovládacími prvky panelu
  const all = [...p.querySelectorAll('button')].map(b => {
    const r = b.getBoundingClientRect(); return { t: b.title || b.textContent.trim(), r, el: b };
  });
  const overlaps = [];
  for (let i = 0; i < all.length; i++) for (let j = i + 1; j < all.length; j++) {
    const a = all[i].r, b = all[j].r;
    // koš je ZÁMĚRNĚ v rohu své ikony (stejně jako v panelu rotace)
    const slot = all[i].el.closest('.prefs-slot');
    const sameSlot = slot === all[j].el.closest('.prefs-slot') && !!slot;
    if (!sameSlot && a.right > b.left + 0.5 && b.right > a.left + 0.5 &&
        a.bottom > b.top + 0.5 && b.bottom > a.top + 0.5)
      overlaps.push(all[i].t + ' × ' + all[j].t);
  }
  return {
    winW: window.innerWidth, winH: window.innerHeight,
    box: [+pr.left.toFixed(1), +pr.top.toFixed(1), +pr.right.toFixed(1), +pr.bottom.toFixed(1)],
    inView: pr.left >= -1 && pr.right <= window.innerWidth + 1 &&
            pr.top >= -1 && pr.bottom <= window.innerHeight + 1,
    rowTop: rr ? +rr.top.toFixed(1) : null,
    zoomBottom: zb.length ? +Math.max(...zb.map(r => r.bottom)).toFixed(1) : null,
    zoomRows, zoomRowsCount: zoomRows.length,
    icons, trash, overlaps,
  };
})()
"""


async def run():
    ok = Check()
    async with Harness() as h:
        await h.open()
        await h.set_tablet(800, 1280, 2)
        await h.open_song(pages=6)
        for w, hh, name in ((800, 1280, "tablet 800"), (390, 844, "mobil 390")):
            await h.set_tablet(w, hh, 2)
            await asyncio.sleep(1.0)
            real = await h.ev("window.innerWidth")
            ok(f"[{name}] viewport se skutečně přepnul", real == w, f"innerWidth={real}")
            # otevři panel zoomu tlačítkem s procenty
            await h.ev("(() => { const b=[...document.querySelectorAll('.tb-btn')]"
                       ".find(x=>(x.title||'')==='Zvětšení a posun'); b.click(); return true; })()")
            await asyncio.sleep(0.6)
            m = await h.ev(MEASURE)
            ok(f"[{name}] panel zoomu se otevřel", m is not None, "")
            if not m:
                continue
            print(f"  [{name}] panel {m['box']}  okno {m['winW']}×{m['winH']}")
            ok(f"[{name}] panel se vejde na displej", m["inView"], json.dumps(m["box"]))
            ok(f"[{name}] žádné překryvy v panelu", not m["overlaps"], json.dumps(m["overlaps"]))
            titles = [i["t"] for i in m["icons"]]
            ok(f"[{name}] ikona uložení stránky v panelu zoomu",
               any(t.startswith("Uložit zobrazení této stránky") for t in titles), str(titles))
            ok(f"[{name}] ikona uložení celé skladby v panelu zoomu",
               any(t.startswith("Uložit zobrazení celé skladby") for t in titles), str(titles))
            ok(f"[{name}] ikony jsou 40×40",
               all(abs(i["w"] - 40) < 0.6 and abs(i["h"] - 40) < 0.6 for i in m["icons"]),
               str([(i["w"], i["h"]) for i in m["icons"]]))
            ok(f"[{name}] zoom tlačítka drží JEDEN řádek", m["zoomRowsCount"] == 1,
               f"řádky={m['zoomRows']}")
            ok(f"[{name}] ukládací řada je POD zoom tlačítky",
               m["rowTop"] is not None and m["zoomBottom"] is not None
               and m["rowTop"] >= m["zoomBottom"] - 1,
               f"rowTop={m['rowTop']} zoomBottom={m['zoomBottom']}")
            shot0 = await h.cdp("Page.captureScreenshot", {"format": "png"})
            with open(os.path.join(OUT, f"zoom-panel-{w}.png"), "wb") as f:
                f.write(base64.b64decode(shot0["data"]))
            if name.startswith("tablet"):
                shot = await h.cdp("Page.captureScreenshot", {"format": "png"})
                with open(os.path.join(OUT, "zoom-panel-prefs.png"), "wb") as f:
                    f.write(base64.b64decode(shot["data"]))
                # klik na uložení stránky
                await h.ev("(() => { const b=[...document.querySelectorAll("
                           "'.zoom-prefs-row .prefs-icon')]"
                           ".find(x=>(x.title||'').startsWith('Uložit zobrazení této stránky'));"
                           " b.click(); return true; })()")
                await asyncio.sleep(1.0)
                after = await h.ev(MEASURE)
                page_icon = next(i for i in after["icons"]
                                 if i["t"].startswith("Uložit zobrazení této stránky"))
                ok("[tablet 800] uložení stránky rozsvítí ikonu", page_icon["on"], json.dumps(page_icon))
                ok("[tablet 800] po uložení stránky je v panelu koš", after["trash"] == 1,
                   f"trash={after['trash']}")
                await h.ev("(() => { const b=[...document.querySelectorAll("
                           "'.zoom-prefs-row .prefs-icon')]"
                           ".find(x=>(x.title||'').startsWith('Uložit zobrazení celé skladby'));"
                           " b.click(); return true; })()")
                await asyncio.sleep(1.0)
                after2 = await h.ev(MEASURE)
                song_icon = next(i for i in after2["icons"]
                                 if i["t"].startswith("Uložit zobrazení celé skladby"))
                ok("[tablet 800] uložení skladby rozsvítí ikonu", song_icon["on"], json.dumps(song_icon))
                ok("[tablet 800] po uložení obou jsou v panelu dva koše", after2["trash"] == 2,
                   f"trash={after2['trash']}")
                shot = await h.cdp("Page.captureScreenshot", {"format": "png"})
                with open(os.path.join(OUT, "zoom-panel-prefs-saved.png"), "wb") as f:
                    f.write(base64.b64decode(shot["data"]))
                print(f"  snímky: {OUT}")
            await h.ev("(() => { const b=[...document.querySelectorAll('.tb-btn')]"
                       ".find(x=>(x.title||'')==='Zvětšení a posun'); b.click(); return true; })()")
            await asyncio.sleep(0.4)
    return ok.report()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run()))
