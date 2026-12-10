#!/usr/bin/env python3
"""Rychlé listování → zůstane bílá stránka? (Jan, prosinec 2026)

Proč: při rychlém listování se občas stránka nevykreslí (poznámky ano).
Sonda listuje rychle (bez čekání na render), pak na každé cílové stránce
změří INKOU na viditelném plátně a zkusí, jestli se prázdná stránka spraví
(a) přelistováním tam-zpět, (b) novým vstupem do díla.

Použití:  scripts/run-probe-fresh.sh scripts/probe-blank-page-stress.py
"""
import asyncio
import importlib.util
import json
import os

spec = importlib.util.spec_from_file_location(
    "h", os.path.expanduser("~/noty-app/cdp-e2e-harness.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.CDP_HTTP = os.environ.get("NOTY_CDP", m.CDP_HTTP)

PAGES = int(os.environ.get("NOTY_PAGES", "20"))
PDF = "/tmp/noty-blank-stress.pdf"

# TĚŽKÝ fixture (skenované noty) — na malé vektorové PDF se závod netrefí.
_hspec = importlib.util.spec_from_file_location(
    "hp", os.path.expanduser("~/noty-app/scripts/make-heavy-pdf.py"))
_hp = importlib.util.module_from_spec(_hspec)
_hspec.loader.exec_module(_hp)

INK = r"""(() => {
  const c = document.querySelector('canvas.pdf-canvas');
  if (!c || !c.width || !c.height) return {ink: -1, alpha: 0, w: 0, h: 0};
  const w = 140, h = Math.max(1, Math.round(c.height * w / c.width));
  const o = document.createElement('canvas'); o.width = w; o.height = h;
  const x = o.getContext('2d', {willReadFrequently: true});
  x.drawImage(c, 0, 0, w, h);
  const d = x.getImageData(0, 0, w, h).data;
  let dark = 0, alpha = 0;
  for (let i = 0; i < d.length; i += 4) {
    if (d[i + 3] > 8) { alpha++; if (d[i] < 170 && d[i+1] < 170 && d[i+2] < 170) dark++; }
  }
  return {ink: dark, alpha, w: c.width, h: c.height};
})()"""

PAGE_NO = "(() => { const d = window.__barDev; return d ? d.currentPage.value + 1 : -1; })()"


async def ink(h):
    return await h.ev(INK)


async def goto_js(h, n):
    """Navigace appkou (bez UI dialogu) — 1-based číslo stránky."""
    await h.ev("(() => { window.__barDev.gotoPage(%d); return true; })()" % (n - 1))


async def main():
    _hp.make_heavy_pdf(PAGES, PDF)
    h = m.Harness(url=os.environ.get("NOTY_APP", "http://localhost:5173/"))
    async with h:
        await h.open()
        await h.open_song(pdf=PDF)
        txt = await h.page_text()
        total = int(txt.split("/")[-1].strip())
        assert total == PAGES, (txt, PAGES)
        print("stránek:", total, flush=True)

        blanks = []
        # 1) rychlé listování: skok po 2-3 stránkách, pauza kratší než render
        targets = []
        # Skoky PŘES celé dílo: jen tak se stránky vyhazují z cache ve chvíli,
        # kdy se ještě přednačítají (přesně to dělá bílou stránku).
        span = total
        for k in range(5):
            seq = [1 + (k * 3) % span, span - (k * 2) % span, 2 + (k * 5) % span,
                   span - 3 - (k * 4) % span, 1 + (k * 7) % span]
            targets.append([min(span, max(1, s)) for s in seq])
        n_test = 0
        for seq in targets:
            for n in seq:
                await goto_js(h, n)
                await asyncio.sleep(0.05)
            # poslední cíl v dávce je to, co musí být vidět
            await asyncio.sleep(1.2)
            n = int(await h.ev(PAGE_NO))
            d = await ink(h)
            n_test += 1
            ok = d["ink"] > 5
            print("%s cíl str.%2d (na %2d) ink=%d alpha=%d canvas=%dx%d"
                  % ("OK " if ok else "!! ", seq[-1], n, d["ink"], d["alpha"], d["w"], d["h"]),
                  flush=True)
            if not ok:
                blanks.append(("burst", n))

        # 2) systematicky: každá stránka po dávce, pak přelistovat tam-zpět
        stuck = []
        for n in range(1, total + 1):
            await goto_js(h, min(total, n + 2))
            await asyncio.sleep(0.03)
            await goto_js(h, n)
            await asyncio.sleep(1.2)
            d = await ink(h)
            if d["ink"] <= 5:
                # zkusit tam a zpět (Jan: „většinou pomůže vrátit se a zpět")
                await goto_js(h, min(total, n + 1))
                await asyncio.sleep(0.8)
                await goto_js(h, n)
                await asyncio.sleep(1.2)
                d2 = await ink(h)
                rec = "OPRAVENO tam-zpět" if d2["ink"] > 5 else "STÁLE BÍLÁ"
                print("!! str.%2d prázdná (ink=%d alpha=%d) → %s (ink=%d)"
                      % (n, d["ink"], d["alpha"], rec, d2["ink"]), flush=True)
                if d2["ink"] <= 5:
                    stuck.append(n)
            n_test += 1

        # 3) u zapečených: pomůže nový vstup do díla?
        for n in stuck:
            await h.ev("(() => { history.back(); return true; })()")
            await asyncio.sleep(1.0)
            await h.open_song(pdf=PDF, reset=False)
            await goto_js(h, n)
            await asyncio.sleep(1.5)
            d = await ink(h)
            print("   str.%2d po novém vstupu: ink=%d alpha=%d %s"
                  % (n, d["ink"], d["alpha"], "OK" if d["ink"] > 5 else "POŘÁD BÍLÁ"),
                  flush=True)

        # 4) cache nesmí zůstat „zapečená" — hotová stránka bez platné bitmapy
        dbg = await h.ev("(() => window.__pageCacheDbg ? window.__pageCacheDbg() : null)()")
        ghost = []
        if dbg:
            for k in dbg.get("preRenderedKeys", []):
                info = (dbg.get("sizes") or {}).get(k)
                if not info or not info.get("ready"):
                    ghost.append(k)
            if dbg.get("pending") or dbg.get("tasks"):
                print("!! po dolitování zůstaly běžící rendery:", dbg.get("pending"),
                      dbg.get("tasks"), flush=True)
        print("cache: hotových %d, rozpracovaných %d, přízraků %d"
              % (len(dbg.get("preRenderedKeys", [])) if dbg else -1,
                 len(dbg.get("pending", [])) if dbg else -1, len(ghost)), flush=True)
        if ghost:
            print("!! PŘÍZRAKY v cache (hotovo bez bitmapy):", ghost, flush=True)

        print("\nSOUHRN: %d testů, prázdných při dávce %d, zapečených %d"
              % (n_test, len(blanks), len(stuck)), flush=True)
        return 0 if not blanks and not stuck and not ghost else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
