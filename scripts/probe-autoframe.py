#!/usr/bin/env python3
"""Sonda rámu: default vypnuto, plná šířka bez rámu, a ULOŽENÁ PREFERENCE
(stránka/skladba) má vždy přednost před rámem — v obou směrech.

Aktuální model (od redesignu menu Zobrazení): rám je globální přepínač
skladby (`songs.frame`), ukládání je ikona v panelu preferencí.
"""
import asyncio
import importlib.util
import os

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location(
    "cdp_e2e_harness", os.path.join(_HERE, "cdp-e2e-harness.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
Harness, Check = _mod.Harness, _mod.Check

PDF = "/home/martin_fabian/skladby/out/HLAS_TENOR_1.pdf"

STATE = r"""
(() => {
  const c = document.querySelector('canvas.pdf-canvas').getBoundingClientRect();
  const v = document.querySelector('.viewer').getBoundingClientRect();
  const svg = document.querySelector('.annot-layer');
  return {cw: Math.round(c.width), vw: Math.round(v.width),
          vb: svg.getAttribute('viewBox'),
          framed: !!document.querySelector('.prefs-panel .prefs-icon.on')};
})()
"""

SONG_FRAME = r"""
(async () => {
  const db = await new Promise((res, rej) => {
    const q = indexedDB.open('noty-app');
    q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error);
  });
  const all = await new Promise((res) => {
    const t = db.transaction('songs', 'readonly').objectStore('songs').getAll();
    t.onsuccess = () => res(t.result);
  });
  db.close();
  return all.map(s => (s.frame ? 1 : 0));
})()
"""

ZOOM_TEXT = ("(()=>{const b=document.querySelector('.tb-btn.zoom-btn');"
             "return b?b.textContent.trim():null})()")


async def click(h, scope, prefix):
    return await h.ev("(() => { const b=[...document.querySelectorAll(%s)]"
                      ".find(x=>(x.title||'').startsWith(%s)); if(!b) return 'chybi';"
                      " b.click(); return 'ok'; })()" % (repr(scope), repr(prefix)))


async def open_prefs(h):
    return await click(h, '.tb-btn', 'Vycentrovat a preference')


async def main():
    chk = Check()
    async with Harness() as h:
        await h.open()
        await h.open_song(pdf=PDF)
        await open_prefs(h)
        await asyncio.sleep(0.4)

        s = await h.ev(STATE)
        print('1 default      ', s)
        chk('default: rám vypnutý', not s['framed'])
        chk('default: plná stránka', s['vb'].startswith('0 0'), s['vb'])

        # Rám ON
        print('  rám on:', await click(h, '.prefs-panel .prefs-icon', 'Oříznout'))
        await asyncio.sleep(2.2)
        s = await h.ev(STATE)
        print('2 rám on       ', s)
        chk('rám: oříznuto', not s['vb'].startswith('0 0'), s['vb'])
        vb_on = [float(x) for x in s['vb'].split()]
        chk('rám: uložen na skladbu', 1 in (await h.ev(SONG_FRAME, await_promise=True)))

        # Uložit preferenci stránky (rám + zoom 95 %) a pak rám OFF
        # → přepínač rámu nesmí zahodit uložené měřítko (Jan, Dec 2026).
        await open_prefs(h)
        await h.ev("(()=>{const b=document.querySelector('.tb-btn.zoom-btn');b&&b.click()})()")
        await asyncio.sleep(0.4)
        for _ in range(1):
            await h.ev("(()=>{const b=[...document.querySelectorAll('.zoom-panel .zp-btn')]"
                       ".find(x=>x.title==='Oddálit');b&&b.click()})()")
            await asyncio.sleep(0.3)
        await h.ev("(()=>{const b=document.querySelector('.tb-btn.zoom-btn');b&&b.click()})()")
        await asyncio.sleep(0.3)
        print('  zoom:', await h.ev(ZOOM_TEXT))
        await open_prefs(h)
        await asyncio.sleep(0.3)
        print('  save page:', await click(h, '.prefs-panel .prefs-icon',
                                        'Uložit zobrazení této stránky'))
        await asyncio.sleep(1.0)
        print('  rám off:', await click(h, '.prefs-panel .prefs-icon', 'Oříznou'))
        await asyncio.sleep(2.2)
        s = await h.ev(STATE)
        print('3 rám off po uložení stránky', s)
        chk('přepínač rámu nechal uložený zoom 95 %',
            (await h.ev(ZOOM_TEXT)) == '95%', str(await h.ev(ZOOM_TEXT)))

        # Smazat uloženou stránku → rám (vypnutý) = celá stránka
        print('  clear page:', await click(h, '.prefs-trash-badge',
                                           'Smazat uložené zobrazení této stránky'))
        await asyncio.sleep(2.2)
        s = await h.ev(STATE)
        print('4 po smazání preference', s)
        chk('po smazání: plná stránka', s['vb'].startswith('0 0'), s['vb'])

        # Uložit preferenci BEZ rámu, pak Rám ON → preference musí vyhrát
        print('  save page(no frame):', await click(h, '.prefs-panel .prefs-icon',
                                                   'Uložit zobrazení této stránky'))
        await asyncio.sleep(1.0)
        print('  rám on:', await click(h, '.prefs-panel .prefs-icon', 'Oříznout'))
        await asyncio.sleep(2.2)
        s = await h.ev(STATE)
        print('5 rám on, uložená stránka bez rámu', s)
        chk('preference bez rámu vyhraje', s['vb'].startswith('0 0'), s['vb'])
        chk('rám zůstal zapnutý na skladbě',
            1 in (await h.ev(SONG_FRAME, await_promise=True)))
    return chk.report()


if __name__ == '__main__':
    raise SystemExit(asyncio.run(main()))
