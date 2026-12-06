#!/usr/bin/env python3
"""Rozdělení tlačítkového a animovaného režimu (prosinec 2026).

Jan:
  1. tlačítkový režim musí být PLNĚ nezávislý — okna nástrojů nesmí jít
     posunout pod horní lištu (úchyt pak zmizí a okno se nedá odtáhnout)
  2. v tlačítkovém režimu žádné skupinové lišty: záložky / značky / skoky /
     čísla a vycentrovat / zvětšení / rotace jsou samostatná tlačítka
  3. v animovaném režimu se okno záložek NESMÍ otevřít jen proto, že uživatel
     ťukl na tlačítko skupiny (puštění po tahu dřív potvrdilo položku pod prstem)
  4. záložce jde v seznamu upravit i STRÁNKA, ne jen název

Sonda ověřuje stav v reálném prohlížeči, ne kód.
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

BM = ".jump-panel[data-panel='bookmark']"


async def rect(h, sel, idx=0):
    return await h.ev(
        "(() => { const e = document.querySelectorAll(%s)[%d]; if (!e) return null;"
        " const r = e.getBoundingClientRect();"
        " return { x: r.left + r.width/2, y: r.top + r.height/2,"
        "          left: r.left, right: r.right, top: r.top, bottom: r.bottom,"
        "          w: r.width, h: r.height }; })()" % (json.dumps(sel), idx))


async def bar_bottom(h):
    return await h.ev(
        "(() => { const b = document.querySelector('.top-bar'); if (!b) return -1;"
        " const r = b.getBoundingClientRect();"
        " return b.classList.contains('hidden') ? -1 : r.bottom; })()")


async def set_mode(h, mode):
    await h.ev("localStorage.setItem('noty.controlMode', %s)" % json.dumps(mode))
    await h.ev("localStorage.setItem('topbarHidden','0')")
    await h.open()
    await h.wait_for("document.querySelectorAll('.author-group').length > 0", timeout=30,
                     label="library after reload")
    await h.ev(h.expand_authors_js())
    await h.wait_for("document.querySelectorAll('li.song').length > 0", timeout=10,
                     label="expand authors")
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
        await h.open()
        await h.open_song(pdf=m.make_pdf(8), pages=8, reset=True)
        await set_mode(h, "button")

        # ---------- 1) TLAČÍTKOVÝ REŽIM: samostatná tlačítka -----------------
        groups = await h.ev("document.querySelectorAll('[data-gm-group]').length")
        ok("tlačítkový režim NEMÁ skupinová tlačítka", groups == 0, {"data-gm-group": groups})
        titles = await h.ev(
            "[...document.querySelectorAll('.top-bar .tb-btn')].map(b => b.title)")
        need = ["Přidat záložku na tuto stránku", "Vytvořit skok (Da Capo / VIDE)",
                "Zvětšení a posun", "Rotace stránky", "Vycentrovat a preference zobrazení"]
        for t in need:
            ok("tlačítko '%s' je na liště" % t, any(x.startswith(t) for x in titles), titles)
        ok("číslování taktů má vlastní tlačítko",
           any(x.startswith("Číslování taktů") for x in titles), titles)

        # --- lišta se nesmí překrývat (14 tlačítek + počítadlo) -------------
        ov = await h.ev("""(() => {
          const els = [...document.querySelectorAll('.top-bar .tb-btn, .top-bar .tb-page')];
          const R = els.map(e => ({ t: (e.title || e.textContent || '').trim(), r: e.getBoundingClientRect() }));
          const bad = [];
          for (let i = 0; i < R.length; i++) for (let j = i + 1; j < R.length; j++) {
            const a = R[i].r, b = R[j].r;
            if (a.left < b.right - 0.5 && a.right > b.left + 0.5 && a.top < b.bottom - 0.5 && a.bottom > b.top + 0.5) bad.push([R[i].t, R[j].t]);
          }
          return bad; })()""")
        ok("tlačítka lišty se na 800 px nepřekrývají", len(ov) == 0, ov)
        await h.set_tablet(390, 844, 2)
        await asyncio.sleep(0.6)
        ov2 = await h.ev("""(() => {
          const els = [...document.querySelectorAll('.top-bar .tb-btn')];
          const R = els.map(e => ({ t: (e.title || '').trim(), r: e.getBoundingClientRect() }));
          const bad = [];
          for (let i = 0; i < R.length; i++) for (let j = i + 1; j < R.length; j++) {
            const a = R[i].r, b = R[j].r;
            if (a.left < b.right - 0.5 && a.right > b.left + 0.5 && a.top < b.bottom - 0.5 && a.bottom > b.top + 0.5) bad.push([R[i].t, R[j].t]);
          }
          return bad; })()""")
        ok("tlačítka lišty se na 390 px nepřekrývají", len(ov2) == 0, ov2)
        await h.set_tablet(800, 1280, 2)
        await asyncio.sleep(0.6)

        # ťuknutí na záložky otevře okno záložek (žádná svislá lišta)
        bm_btn = await rect(h, ".tb-btn[title^='Přidat záložku']")
        await h.finger_tap(bm_btn["x"], bm_btn["y"])
        await asyncio.sleep(0.5)
        st = await h.ev("({ panel: !!document.querySelector(\"%s\"), gm: !!document.querySelector('.gm-root') })" % BM)
        ok("ťuk na 🔖 otevře okno záložek", st["panel"], st)
        ok("přitom se neotevřela svislá skupinová lišta", not st["gm"], st)

        # ---------- 2) OKNA SE NESMÍ DOSTAT POD HORNÍ LIŠTU -------------------
        await h.ev("document.querySelector(\"%s\").querySelector('.jp-close').click()" % BM)
        await asyncio.sleep(0.3)
        zbtn = await rect(h, ".tb-btn[title^='Zvětšení a posun']")
        await h.finger_tap(zbtn["x"], zbtn["y"])
        await asyncio.sleep(0.5)
        grip = await rect(h, ".zoom-panel .panel-grip")
        bb = await bar_bottom(h)
        ok("okno zoomu stojí pod lištou", bb > 0 and grip["top"] >= bb, {"grip_top": grip and grip["top"], "bar_bottom": bb})
        # tah úchytem 300 px NAHORU musí být omezený
        await h.touch("touchStart", [(grip["x"], grip["y"], 12)])
        await h.touch("touchMove", [(grip["x"], grip["y"] - 120, 12)])
        await asyncio.sleep(0.15)
        await h.touch("touchMove", [(grip["x"], grip["y"] - 300, 12)])
        await asyncio.sleep(0.15)
        await h.touch("touchEnd", [])
        await asyncio.sleep(0.3)
        g2 = await rect(h, ".zoom-panel .panel-grip")
        bb2 = await bar_bottom(h)
        ok("úchyt nejde odtáhnout pod horní lištu", g2["top"] >= bb2 - 1,
           {"grip_top": g2["top"], "bar_bottom": bb2})
        # a tažení DOLŮ musí normálně fungovat
        await h.touch("touchStart", [(g2["x"], g2["y"], 12)])
        await h.touch("touchMove", [(g2["x"], g2["y"] + 60, 12)])
        await asyncio.sleep(0.15)
        await h.touch("touchMove", [(g2["x"], g2["y"] + 140, 12)])
        await asyncio.sleep(0.15)
        await h.touch("touchEnd", [])
        await asyncio.sleep(0.3)
        g3 = await rect(h, ".zoom-panel .panel-grip")
        ok("okno jde posunout jinam (dolů)", g3["top"] > g2["top"] + 40,
           {"before": g2["top"], "after": g3["top"]})
        # klepnutí na úchyt vrátí okno na výchozí místo
        await h.finger_tap(g3["x"], g3["y"])
        await asyncio.sleep(0.4)
        g4 = await rect(h, ".zoom-panel .panel-grip")
        ok("klepnutí na úchyt vrátí okno na výchozí místo",
           abs(g4["top"] - grip["top"]) < 2,
           {"start": grip["top"], "after_drag": g3["top"], "reset": g4["top"]})

        # ---------- 3) ANIMOVANÝ REŽIM: ťuk na skupinu nic neotevře -----------
        await set_mode(h, "gesture")
        groups = await h.ev("document.querySelectorAll('[data-gm-group]').length")
        ok("animovaný režim má skupinová tlačítka", groups == 2, {"data-gm-group": groups})
        solo = await h.ev(
            "[...document.querySelectorAll('.top-bar .tb-btn')].filter(b => b.title.startsWith('Přidat záložku')).length")
        ok("v animovaném režimu nejsou samostatná tlačítka záložek", solo == 0, {"solo": solo})

        nav = await rect(h, ".tb-btn[data-gm-group='navig']")
        await h.touch("touchStart", [(nav["x"], nav["y"], 12)])
        await asyncio.sleep(0.35)
        await h.touch("touchMove", [(nav["x"], nav["y"] + 18, 12)])
        await asyncio.sleep(0.2)
        await h.touch("touchEnd", [])
        await asyncio.sleep(0.45)
        st = await h.ev("({ gm: !!document.querySelector('.gm-root'),"
                        " bm: !!document.querySelector(\"%s\") })" % BM)
        ok("puštění po tahu na tlačítku skupiny lištu nechá otevřenou", st["gm"], st)
        ok("okno záložek se přitom SAMO neotevřelo", not st["bm"], st)

        # klepnutí na kolečko teprve okno otevře
        item = await rect(h, ".gm-item", 0)
        await h.finger_tap(item["x"], item["y"])
        await asyncio.sleep(0.6)
        st = await h.ev("({ gm: !!document.querySelector('.gm-root'),"
                        " bm: !!document.querySelector(\"%s\") })" % BM)
        ok("klepnutí na kolečko Záložky okno otevře", st["bm"], st)
        ok("lišta se při volbě zavřela", not st["gm"], st)

        # ---------- 4) ZÁLOŽKA: ÚPRAVA STRÁNKY --------------------------------
        await h.set_value("%s .jp-row .jp-input" % BM, "Coda")
        await h.ev("(() => { const b = document.querySelector(\"%s .jp-row .jp-btn.primary\");"
                   " if (b) b.click(); return !!b; })()" % BM)
        await asyncio.sleep(0.6)
        # znovu otevřít okno záložek (po Přidat se zavírá)
        bm2 = await rect(h, ".tb-btn[data-gm-group='navig']")
        await h.touch("touchStart", [(bm2["x"], bm2["y"], 12)])
        await asyncio.sleep(0.3)
        await h.touch("touchEnd", [])
        await asyncio.sleep(0.3)
        it = await rect(h, ".gm-item", 0)
        await h.finger_tap(it["x"], it["y"])
        await asyncio.sleep(0.6)
        rows = await h.ev(
            "[...document.querySelectorAll(\"%s .jp-item\")].map(e => e.textContent.replace(/\\s+/g,' ').trim())" % BM)
        ok("záložka je v seznamu", any("Coda" in r and "str. 1" in r for r in rows), rows)

        pencil = await h.ev("(() => { const b = document.querySelector(\"%s .jp-item .jp-icon\");"
                            " if (!b) return 'missing'; b.click(); return 'ok'; })()" % BM)
        await asyncio.sleep(0.4)
        ped = await rect(h, "%s .bm-page-input" % BM)
        ok("v úpravě záložky je pole pro STRÁNKU", ped is not None, {"pencil": pencil, "page_input": ped})
        await h.set_value("%s .bm-page-input" % BM, "5")
        await asyncio.sleep(0.15)
        await h.ev("(() => { const b = document.querySelector(\"%s .jp-actions .jp-icon:not(.del)\");"
                   " if (!b) return 'missing'; b.click(); return 'ok'; })()" % BM)
        await asyncio.sleep(0.6)
        rows = await h.ev(
            "[...document.querySelectorAll(\"%s .jp-item\")].map(e => e.textContent.replace(/\\s+/g,' ').trim())" % BM)
        ok("stránka záložky se změnila na 5 a název zůstal",
           any("Coda" in r and "str. 5" in r for r in rows), rows)
        # ---------- 5) PŘEŽIJE RELOAD ----------------------------------------
        await set_mode(h, "gesture")
        bm3 = await rect(h, ".tb-btn[data-gm-group='navig']")
        await h.touch("touchStart", [(bm3["x"], bm3["y"], 12)])
        await asyncio.sleep(0.3)
        await h.touch("touchEnd", [])
        await asyncio.sleep(0.3)
        it = await rect(h, ".gm-item", 0)
        await h.finger_tap(it["x"], it["y"])
        await asyncio.sleep(0.6)
        rows = await h.ev(
            "[...document.querySelectorAll(\"%s .jp-item\")].map(e => e.textContent.replace(/\\s+/g,' ').trim())" % BM)
        ok("změněná stránka záložky přežila reload",
           any("Coda" in r and "str. 5" in r for r in rows), rows)

    raise SystemExit(ok.report())


asyncio.run(main())
