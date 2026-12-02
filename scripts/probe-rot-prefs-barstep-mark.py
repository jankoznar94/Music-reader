#!/usr/bin/env python3
"""Ověření tří oprav čtečky not (Jan, 2. 12. 2026):

  1) ROTAČNÍ GESTO (3 prsty) → po puštění se samo otevře okno PREFERENCÍ
     ZOBRAZENÍ (ukládání pozice/otočení stránky), panel Rotace zmizí.
  2) ZMĚNA KROKU ČÍSLOVÁNÍ → okamžitě přepočítá „Další“: po vložení 43
     s krokem 2 je „Další“ 45; změna kroku na 3 musí hned dát 46 (a ručně
     zadaný začátek, např. 37, se měnit NESMÍ).
  3) ZNAČKA V OKRAJOVÉ ZÓNĚ → ťuknutí vybere místo značky, ale stránka se
     NESMÍ otočit (kompatibilitní `click` po dotyku).

Měří se na reálném DOM v reálném Chrome (žádné „je to v bundle“).
Spuštění: scripts/run-probe-fresh.sh scripts/probe-rot-prefs-barstep-mark.py
(nastav NOTY_APP na běžící dev server, výchozí http://localhost:5174/).
"""
import asyncio
import importlib.util
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "cdp_e2e_harness", os.path.join(_HERE, os.pardir, "cdp-e2e-harness.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
_mod.CDP_HTTP = os.environ.get("NOTY_CDP", _mod.CDP_HTTP)
APP = os.environ.get("NOTY_APP") or "http://localhost:5174/"
Harness, Check, make_pdf = _mod.Harness, _mod.Check, _mod.make_pdf

PANEL_STATE = r"""
(() => {
  const q = (s) => !!document.querySelector(s);
  const rotor = document.querySelector('.rotor');
  const mr = rotor ? new DOMMatrix(getComputedStyle(rotor).transform) : null;
  const ins = [...document.querySelectorAll('.barnum-panel .bn-input')];
  const dv = window.__barDev || {};
  return {
    prefs: q('.prefs-panel'),
    rot: q('.rot-panel'),
    saveIcons: document.querySelectorAll('.rot-prefs-row .prefs-icon').length,
    savedOn: !!document.querySelector('.rot-prefs-row .prefs-icon.on'),
    deg: mr ? +(Math.atan2(mr.b, mr.a) * 180 / Math.PI).toFixed(2) : 0,
    counter: ((document.querySelector('.tb-page') || {}).textContent || '').replace(/\s+/g, ' ').trim(),
    bnNext: ins[0] ? ins[0].value : null,
    bnStep: ins[1] ? ins[1].value : null,
    barNext: dv.barNext ? dv.barNext.value : null,
    barStep: dv.barStep ? dv.barStep.value : null,
    barLast: dv.barLast ? dv.barLast.value : null,
    mkInsertAt: dv.mkInsertAt ? dv.mkInsertAt.value : null,
    mkPick: dv.mkPickMode ? dv.mkPickMode.value : null,
  };
})()
"""


async def set_input(h, idx, value):
    """Pole panelu čísel: `:value` + `@change` (v-model tu není)."""
    return await h.ev(
        "(() => { const ins = [...document.querySelectorAll('.barnum-panel .bn-input')];"
        " const el = ins[%d]; if (!el) return 'missing'; el.value = %s;"
        " el.dispatchEvent(new Event('change', { bubbles: true })); return el.value; })()"
        % (idx, json.dumps(str(value))))


async def rotate3(h, cx, cy, deg=25.0, steps=8):
    """Tříprsté rotační gesto: tři prsty na kružnici, otáčené kolem středu."""
    import math
    R = 90.0
    base = [(-R, 0.0), (R, 0.0), (0.0, -R)]
    def pts(a):
        rad = math.radians(a)
        out = []
        for (dx, dy) in base:
            out.append((cx + dx * math.cos(rad) - dy * math.sin(rad),
                        cy + dx * math.sin(rad) + dy * math.cos(rad), 12))
        return out
    await h.touch("touchStart", pts(0.0))
    await asyncio.sleep(0.05)
    for i in range(1, steps + 1):
        await h.touch("touchMove", pts(deg * i / steps))
        await asyncio.sleep(0.03)
    await h.touch("touchEnd", [])
    await asyncio.sleep(1.0)


async def main():
    ok = Check()
    pdf = make_pdf(6)
    async with Harness(APP) as h:
        await h.open()
        await h.open_song(pdf)
        await h.set_tablet()

        # ---------------------------------------------------------------- 1) rotace
        st = await h.ev(PANEL_STATE)
        ok("1 start: žádné panely", not st["prefs"] and not st["rot"], st)

        v = await h.ev("(() => { const r = document.querySelector('.viewer').getBoundingClientRect();"
                       " return {cx: r.left + r.width / 2, cy: r.top + r.height * 0.55}; })()")
        await rotate3(h, v["cx"], v["cy"], deg=25.0)

        st = await h.ev(PANEL_STATE)
        ok("1 rotace proběhla (≥ 10°)", abs(st["deg"]) >= 10, f"deg={st['deg']}")
        ok("1 panel Rotace zůstal otevřený", st["rot"] is True, st)
        ok("1 ukládací ikony jsou v panelu rotace",
           st["saveIcons"] >= 2, f"ikony={st['saveIcons']}")
        ok("1 žádné druhé okno preferencí se neotvírá", st["prefs"] is False, st)
        # klepnutí na „Uložit zobrazení této stránky“ v panelu rotace opravdu uloží
        saved = await h.ev("(() => { const b = document.querySelector('.rot-prefs-row .prefs-icon');"
                           " if (!b) return 'missing'; b.click(); return 'ok'; })()")
        await asyncio.sleep(0.6)
        st2 = await h.ev(PANEL_STATE)
        ok("1 ikona v panelu rotace uloží zobrazení stránky",
           saved == "ok" and st2["savedOn"] is True, f"{saved} {st2}")

        # ------------------------------------------------------- 2) krok číslování
        await h.ev("(() => { const d = window.__barDev;"
                   " if (!d.barnumMode.value) d.toggleBarnum(); return d.barnumMode.value; })()")
        await asyncio.sleep(0.6)

        # ručně zadaný začátek se změnou kroku NESMÍ hýbat
        await set_input(h, 0, 37)
        await set_input(h, 1, 4)
        st = await h.ev(PANEL_STATE)
        ok("2 ruční začátek 37 zůstane 37 i po změně kroku na 4",
           str(st["bnNext"]) == "37", st)

        # Janův případ: krok 2, vložit 43 → „Další“ 45, krok 3 → 46
        await set_input(h, 0, 43)
        await set_input(h, 1, 2)
        await h.ev("window.__barDev.barInsertArmed.value = true")
        pt = await h.free_point(0.35, 0.65)
        ok("2 našlo se místo pro vložení čísla", bool(pt), pt)
        await h.finger_tap(pt["x"], pt["y"])
        await asyncio.sleep(0.6)
        st = await h.ev(PANEL_STATE)
        ok("2 po vložení 43 (krok 2) je „Další“ 45",
           str(st["bnNext"]) == "45", st)
        ok("2 stopa posledního čísla = 43", str(st["barLast"]) == "43", st)

        await set_input(h, 1, 3)
        await asyncio.sleep(0.4)
        st = await h.ev(PANEL_STATE)
        ok("2 změna kroku na 3 HNED přepočítá „Další“ na 46",
           str(st["bnNext"]) == "46", st)
        ok("2 a ref barNext = 46", str(st["barNext"]) == "46", st)

        # ------------------------------------------------- 3) značka v okrajové zóně
        await h.ev("(() => { const d = window.__barDev;"
                   " d.barInsertArmed.value = false;"
                   " if (d.barnumMode.value) d.toggleBarnum(); return true; })()")
        await asyncio.sleep(0.5)
        await h.ev("(() => { const d = window.__barDev;"
                   " if (!d.mkPickMode.value) d.startMarkPick(); return d.mkPickMode.value; })()")
        await asyncio.sleep(0.5)
        before = (await h.ev(PANEL_STATE))["counter"]
        geo = await h.ev("(() => { const r = document.querySelector('.viewer').getBoundingClientRect();"
                         " const ew = parseFloat(getComputedStyle(document.documentElement)"
                         "   .getPropertyValue('--edge-w')) || 70;"
                         " return {x: r.left + Math.min(20, ew / 2), y: r.top + r.height * 0.55, ew}; })()")
        # ťuknutí PRSTEM do okrajové zóny (levý kraj)
        await h.finger_tap(geo["x"], geo["y"])
        await asyncio.sleep(0.8)
        st = await h.ev(PANEL_STATE)
        ok("3 ťuknutí v okraji vybralo místo značky", st["mkInsertAt"] is not None, st)
        ok("3 stránka se přitom NEOtočila", st["counter"] == before,
           f"{before} → {st['counter']}")

    return ok.report()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
