#!/usr/bin/env python3
"""Sonda: uložené zobrazení stránky (zoom + posun) se aplikuje I S RÁMEM.

Pravidlo (Jan, Dec 2026): ořez jen centruje obsah, měřítko a posun si
nastavuje uživatel — appka je nesmí při aktivním rámu zahodit. Dřív se tu
zoom/posun nulovaly; sonda to dřív hlídala obráceně, teď hlídá, že se
kombinace „rám + vlastní měřítko/posun“ skutečně obnoví.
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

INJECT = r"""
(async () => {
  const db = await new Promise((res, rej) => {
    const r = indexedDB.open('noty-app', 5);
    r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error);
  });
  const ids = await new Promise((res) => {
    const t = db.transaction('songs', 'readonly').objectStore('songs').getAllKeys();
    t.onsuccess = () => res(t.result);
  });
  const songId = ids[0];
  await new Promise((res) => {
    const t = db.transaction('meta', 'readwrite');
    t.objectStore('meta').put({ songId, page: 0, zoom: 1.25, panX: 40, panY: -60,
                                rot: 0, frame: 1 }, 'pview:' + songId + ':0');
    t.oncomplete = () => res();
  });
  db.close();
  return songId;
})()
"""

STATE = r"""
(() => {
  const c = document.querySelector('canvas.pdf-canvas');
  if (!c) return null;
  const st = document.querySelector('.stage');
  const cs = getComputedStyle(st);
  const m = new DOMMatrixReadOnly(cs.transform);
  const z = document.querySelector('.tb-btn.zoom-btn');
  return {scale: +m.a.toFixed(4), tx: Math.round(m.e), ty: Math.round(m.f),
          zoomText: z ? z.textContent.trim() : null};
})()
"""


async def main():
    chk = Check()
    async with Harness() as h:
        await h.open()
        await h.set_tablet(800, 1280, 2)
        await h.open_song(pdf='/tmp/noty-dense.pdf', pages=1)
        await asyncio.sleep(0.5)
        # zapnout rám (aby preference rámu existovala) a uložit song.frame
        await h.ev("(()=>{const b=[...document.querySelectorAll('.tb-btn')]"
                   ".find(x=>(x.title||'').startsWith('Vycentrovat a preference'));b&&b.click()})()")
        await asyncio.sleep(0.4)
        await h.ev("(()=>{const b=[...document.querySelectorAll('.prefs-panel .prefs-icon')]"
                   ".find(x=>(x.title||'').startsWith('Oříznout'));b&&b.click()})()")
        await asyncio.sleep(2.2)
        # podstrčit uložené zobrazení stránky s posunem a přiblížením
        await h.ev(INJECT, await_promise=True)
        # reload na route prohlížeče → aplikuje se uložené zobrazení stránky
        await h.ev("location.reload()")
        await h.wait_for("!!document.querySelector('.tb-page')", timeout=40, label="viewer")
        await h.wait_for("!document.querySelector('.viewer-loading')", timeout=40, label="page")
        await asyncio.sleep(2.0)
        s = await h.ev(STATE)
        print('ULOŽENÉ ZOBRAZENÍ + RÁM:', s)
        chk('uložený zoom se aplikoval i s rámem', s and abs(s['scale'] - 1.25) < 0.01,
            str(s and s['scale']))
        chk('ukazatel zoomu hlásí 125 %', s and s['zoomText'] == '125%',
            str(s and s['zoomText']))
        chk('uložený posun se aplikoval i s rámem',
            s and s['tx'] == 40 and s['ty'] == -60,
            str(s and (s['tx'], s['ty'])))
    return chk.report()


if __name__ == '__main__':
    raise SystemExit(asyncio.run(main()))
