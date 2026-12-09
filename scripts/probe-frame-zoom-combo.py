#!/usr/bin/env python3
"""Sonda: OŘEZ + VLASTNÍ MĚŘÍTKO se musí uložit SPOLU.

Jan (Dec 2026): „Když oříznu noty pomocí automatického ořezu a pak ořez
zmenším na zoom 95 %, tak se zoom neuloží. Kombinaci nebere. Ořez je hlavně
na centrování obsahu. Měřítko by si pak měl každý libovolně upravit sám."

Ověřuje: rám zapnutý → zoom 95 % → Uložit zobrazení stránky → reload →
stránka je pořád oříznutá A zoom je 95 % (ne 100 %). Stejně po přepnutí
stránky tam a zpět.
"""
import asyncio
import importlib.util
import os

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location(
    "cdp_e2e_harness", os.path.join(_HERE, "cdp-e2e-harness.py"))
_m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_m)
Harness, Check = _m.Harness, _m.Check

ZOOM_BTN = ("(()=>{const b=document.querySelector('.tb-btn.zoom-btn');"
            "b&&b.click();return !!b})()")
ZOOM_OUT = ("(()=>{const b=[...document.querySelectorAll('.zoom-panel .zp-btn')]"
            ".find(x=>x.title==='Oddálit');b&&b.click();return !!b})()")
ZOOM_VAL = "(()=>{const e=document.querySelector('.zoom-panel .zp-val');return e?e.textContent.trim():null})()"
PREFS = ("(()=>{const b=[...document.querySelectorAll('.tb-btn')]"
         ".find(x=>(x.title||'').startsWith('Vycentrovat a preference'));b&&b.click();return !!b})()")
FRAME = ("(()=>{const b=[...document.querySelectorAll('.prefs-panel .prefs-icon')]"
         ".find(x=>(x.title||'').startsWith('Oříznout'));b&&b.click();return !!b})()")
SAVE_PAGE = ("(()=>{const b=[...document.querySelectorAll('.prefs-panel .prefs-icon')]"
             ".find(x=>(x.title||'').startsWith('Uložit zobrazení této stránky'));"
             "b&&b.click();return !!b})()")

STATE = r"""
(() => {
  const c = document.querySelector('canvas.pdf-canvas');
  if (!c) return null;
  const r = c.getBoundingClientRect();
  const st = document.querySelector('.stage');
  const m = new DOMMatrixReadOnly(getComputedStyle(st).transform);
  const ctx = c.getContext('2d');
  const d = ctx.getImageData(0, 0, c.width, c.height).data;
  let iy0 = -1, iy1 = -1;
  for (let y = 0; y < c.height; y++) {
    let ink = false;
    for (let x = 0; x < c.width; x += 2) {
      const i = (y * c.width + x) * 4;
      if (d[i] < 200) { ink = true; break; }
    }
    if (ink) { if (iy0 < 0) iy0 = y; iy1 = y; }
  }
  return {scale: +m.a.toFixed(4),
          top: Math.round(r.top), bottom: Math.round(r.bottom),
          left: Math.round(r.left), right: Math.round(r.right),
          winW: innerWidth, winH: innerHeight,
          inkTop: iy0 < 0 ? null : iy0, inkBottom: iy1 < 0 ? null : iy1,
          cw: c.width, ch: c.height};
})()
"""

PV = r"""
(async () => {
  const db = await new Promise((res, rej) => {
    const r = indexedDB.open('noty-app');
    r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error);
  });
  const all = await new Promise((res) => {
    const t = db.transaction('meta', 'readonly').objectStore('meta').getAll();
    t.onsuccess = () => res(t.result.filter(x => String(x.page) === '0'
      && x.zoom != null && x.songId));
  });
  db.close();
  return all.map(x => ({zoom: x.zoom, frame: x.frame, rot: x.rot,
                        panX: x.panX, panY: x.panY}));
})()
"""


async def read_zoom(h):
    await h.ev(ZOOM_BTN)
    await asyncio.sleep(0.4)
    v = await h.ev(ZOOM_VAL)
    await h.ev(ZOOM_BTN)   # zavřít panel, ať nepřekáží
    await asyncio.sleep(0.3)
    return v


async def main():
    chk = Check()
    async with Harness() as h:
        await h.open()
        await h.set_tablet(390, 844, 2)
        await h.open_song(pdf=None, pages=2)
        # 1) rám zapnout
        await h.ev(PREFS); await asyncio.sleep(0.4)
        await h.ev(FRAME); await asyncio.sleep(2.5)
        s0 = await h.ev(STATE)
        print("RÁM, 100 %:", s0)
        # 2) zoom na 95 % (jedno kliknutí „−“)
        await h.ev(ZOOM_BTN); await asyncio.sleep(0.4)
        await h.ev(ZOOM_OUT); await asyncio.sleep(0.6)
        print("po −:", await h.ev(ZOOM_VAL))
        await h.ev(ZOOM_BTN); await asyncio.sleep(0.3)
        # 3) uložit zobrazení stránky
        await h.ev(PREFS); await asyncio.sleep(0.4)
        await h.ev(SAVE_PAGE); await asyncio.sleep(0.8)
        print("DB po uložení:", await h.ev(PV, await_promise=True))
        # 4) reload → musí zůstat rám i 95 %
        await h.ev("location.reload()")
        await h.wait_for("!!document.querySelector('.tb-page')", timeout=40, label="viewer")
        await h.wait_for("!document.querySelector('.viewer-loading')", timeout=40, label="page")
        await asyncio.sleep(2.0)
        s1 = await h.ev(STATE)
        print("PO RELOADU:", s1)
        z1 = await read_zoom(h)
        print("zoom po reloadu:", z1)
        chk("zoom po reloadu je 95 %", z1 == "95 %", str(z1))
        chk("měřítko stage odpovídá 95 %",
            s1 and abs(s1["scale"] - 0.95) < 0.005, str(s1 and s1["scale"]))
        chk("rám zůstal aktivní (řádek s notami není uprostřed prázdna)",
            s1 and s0 and s1["inkTop"] is not None
            and abs(s1["inkTop"] / s1["ch"] - s0["inkTop"] / s0["ch"]) < 0.06,
            f"{s0 and s0['inkTop']}/{s0 and s0['ch']} -> {s1 and s1['inkTop']}/{s1 and s1['ch']}")
        # 5) přepnutí stránky tam a zpět
        await h.goto(2)
        await asyncio.sleep(1.5)
        zP2 = await read_zoom(h)
        await h.goto(1)
        await asyncio.sleep(1.5)
        zP1 = await read_zoom(h)
        print("zoom str. 2:", zP2, "| zpět str. 1:", zP1)
        chk("zoom 95 % přežije přepnutí stránek", zP1 == "95 %", str(zP1))
    return chk.report()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
