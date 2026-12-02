#!/usr/bin/env python3
"""Stav nasazení na ŽIVÉ appce: jaký bundle stránka bootuje, co vidí update
kontrola a co má v precache service worker. Jen čtení, nic nemění."""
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
APP = os.environ.get("NOTY_APP") or "https://harlequin-music-reader.web.app/"
Harness = _mod.Harness

JS = r"""
(async () => {
  const boot = (document.querySelector('script[type="module"]') || {}).src || '';
  const res = await fetch('/index.html?ts=' + Date.now(), { cache: 'no-store' });
  const html = await res.text();
  const m = html.match(/assets\/index-[A-Za-z0-9_-]+\.js/);
  const out = { boot, server: m ? m[0] : null, bootNewer: m ? boot.includes(m[0]) : null };
  try {
    const keys = await caches.keys();
    out.caches = keys;
    for (const k of keys) {
      const c = await caches.open(k);
      const reqs = await c.keys();
      out[k] = reqs.map(r => r.url.replace(location.origin, '')).slice(0, 40);
    }
  } catch (e) { out.caches = 'err:' + e.message; }
  const regs = 'serviceWorker' in navigator ? await navigator.serviceWorker.getRegistrations() : [];
  out.sw = regs.map(r => ({ scope: r.scope, active: !!(r.active && r.active.scriptURL),
                            script: r.active ? r.active.scriptURL : null }));
  out.page = location.href;
  return out;
})()
"""


async def main():
    async with Harness(APP) as h:
        await h.open()
        await asyncio.sleep(3.0)
        st = await h.ev(JS, await_promise=True)
        print(json.dumps(st, indent=1)[:4000])


if __name__ == "__main__":
    asyncio.run(main())
