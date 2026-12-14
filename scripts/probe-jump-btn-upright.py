#!/usr/bin/env python3
"""Sonda: tlačítko skoku se NAROVNÁ proti otočení papíru, text poznámek ne.

Jan (prosinec 2026): „když otočím noty třeba o 180°, tak po vložení tlačítka pro
skok je tlačítko také obráceně. Textem vzhůru nohama. Poznámky, tlačítka a vše
ostatní by mělo zůstat normálně nehledě na rotaci. Poznámky musí rotovat ve
chvíli, když už jsou v době rotování napsané.“

Co sonda měří (skutečný dev server, žádný mock):
  1. `.jump-on-btn` má po otočení papíru NULOVÝ úhel na obrazovce (0°, 90°, 180°,
     -37°) — tzn. popisek je čitelný v každé orientaci.
  2. Anotační vrstva (`.annot-layer`) si drží úhel papíru → psané poznámky se
     otáčejí s notami (to je ZÁMĚR, ne chyba).
  3. Tlačítko zůstává ukotvené: jeho střed se otočí SPOLU S PAPÍREM (vzdálenost
     ode středu papíru se zachová) — narovnání nesmí tlačítko odtrhnout.

Spuštění:
    bash /tmp/start-chrome-noty.sh &                 # CDP 9223
    (cd ~/noty-app && npx vite --port 5199 --strictPort) &
    NOTY_APP=http://localhost:5199/ python3 scripts/probe-jump-btn-upright.py
"""

import asyncio
import importlib.util
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location("harness", os.path.join(ROOT, "cdp-e2e-harness.py"))
H = importlib.util.module_from_spec(spec)
spec.loader.exec_module(H)

CHECK = H.Check()

SET_ROT_JS = """(() => {
  const stage = document.querySelector('.stage');
  if (!stage) return 'no-stage';
  const raw = stage.__vueParentComponent.devtoolsRawSetupState;
  raw.rot.value = %f;
  const page = raw.currentPage.value;
  raw.jumpPlace.value = { page: page, x: 90, y: 120, w: 190, h: 54 };
  return page;
})()"""

# Kumulativní úhel (rotace) prvku vůči displeji: součin matic od <body> dolů.
ANGLE_JS = """(() => {
  const el = document.querySelector(%s);
  if (!el) return null;
  const chain = [];
  for (let n = el; n && n !== document.body; n = n.parentElement) {
    const t = getComputedStyle(n).transform;
    if (t && t !== 'none') chain.push(new DOMMatrix(t));
  }
  let m = new DOMMatrix();
  for (let i = chain.length - 1; i >= 0; i--) m = m.multiply(chain[i]);
  const r = el.getBoundingClientRect();
  return { angle: Math.atan2(m.b, m.a) * 180 / Math.PI,
           cx: r.left + r.width / 2, cy: r.top + r.height / 2,
           w: r.width, h: r.height };
})()"""

# Střed papíru (stage) na displeji — proti němu se ověřuje kotva tlačítka.
STAGE_CENTER_JS = """(() => {
  const r = document.querySelector('.stage').getBoundingClientRect();
  return { cx: r.left + r.width / 2, cy: r.top + r.height / 2 };
})()"""


def norm_angle(a):
    """Nejkratší vzdálenost úhlu od 0 v rozsahu (-180, 180]."""
    a = math.fmod(a, 360.0)
    if a > 180:
        a -= 360
    if a <= -180:
        a += 360
    return a


async def main():
    async with H.Harness() as h:
        await h.open()          # nejdřív vznikne origin — bez něj IndexedDB hází SecurityError
        await h.open_song()
        await h.wait_for("!!document.querySelector('.stage .rotor')", timeout=20, label="stage")

        ref_center = None
        ref_dist = None
        for deg in (0, 90, 180, -37, 0):
            page = await h.ev(SET_ROT_JS % deg)
            await asyncio.sleep(0.6)
            btn = await h.ev(ANGLE_JS % json.dumps(".jump-on-btn.preview"))
            lay = await h.ev(ANGLE_JS % json.dumps(".annot-layer"))
            st = await h.ev(STAGE_CENTER_JS)
            if not btn:
                CHECK(f"tlačítko skoku v DOM při {deg}°", False, "(.jump-on-btn.preview chybí)")
                continue
            a_btn = norm_angle(btn["angle"])
            a_lay = norm_angle(lay["angle"])
            CHECK(f"tlačítko narovnané při {deg}°", abs(a_btn) < 1.0, f"(úhel {a_btn:+.2f}°)")
            CHECK(f"anotace rotují s papírem při {deg}°", abs(norm_angle(a_lay - deg)) < 1.0,
                  f"(úhel vrstvy {a_lay:+.2f}°, papír {deg}°)")
            dist = math.hypot(btn["cx"] - st["cx"], btn["cy"] - st["cy"])
            if deg == 0 and ref_center is None:
                ref_center, ref_dist = (btn["cx"], btn["cy"]), dist
            if ref_dist:
                # Kotva: vzdálenost středu tlačítka od středu papíru se otočením
                # nesmí změnit (tolerujeme 2 px na zaokrouhlení layoutu).
                CHECK(f"tlačítko drží kotvu při {deg}°", abs(dist - ref_dist) <= 2.0,
                      f"(vzdálenost od středu {dist:.1f} px vs {ref_dist:.1f} px)")
            print(f"     {deg:>4}°: tlačítko {a_btn:+7.2f}°  vrstva {a_lay:+7.2f}°"
                  f"  střed [{btn['cx']:.0f},{btn['cy']:.0f}]  {btn['w']:.0f}×{btn['h']:.0f}")

        # Náhled na 180° pro vizuální kontrolu
        await h.ev(SET_ROT_JS % 180)
        await asyncio.sleep(0.6)
        shot = await h.cdp("Page.captureScreenshot", {"format": "png"})
        import base64
        out = "/tmp/noty-jump-btn-180.png"
        with open(out, "wb") as fh:
            fh.write(base64.b64decode(shot["data"]))
        print("screenshot:", out)

    sys.exit(CHECK.report())


if __name__ == "__main__":
    asyncio.run(main())
