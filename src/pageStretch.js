// Vertikální roztahování stránky (Jan, prosinec 2026).
//
// Problém: když se stránka ořízne podle šířky, jsou noty nízké a nahoře i dole
// zůstane hodně prázdna. Řešení: noty zůstanou PŘESNĚ stejně vysoké (žádné
// deformování osnov) a roste jen PRÁZDNÁ mezera mezi systémy — do té se nic
// nekreslí, takže stačí poskládat pásma obsahu o kus dál od sebe.
//
// Všechny souřadnice jsou v JEDNOTKÁCH VRSTVY (= PDF body × s), protože v nich
// je `cropBox` i všechny anotace. `box` = výřez, `gaps` = prázdné pásy
// (absolutní souřadnice, viz `staff.gaps` z `analyzeContent`, přepočtené).
//
// Výsledek:
//   totalH   … výška výřezu po roztažení (jednotky vrstvy)
//   bands    … souvislá pásma obsahu [y0,y1] — ta se jen POSOUVAJÍ
//   mapY(y)  … souřadnice před roztažením → po roztažení
//   unmapY(Y)… zpět (klepnutí na obrazovce → souřadnice anotace)
//   dyFor(y) … o kolik se pásmo v místě `y` posunulo (pro translate anotací)

/**
 * @param {{x:number,y:number,w:number,h:number}} box výřez v jednotkách vrstvy
 * @param {Array<[number,number]>} gaps prázdné pásy (absolutní, jednotky vrstvy)
 * @param {number} extraUnits kolik jednotek chceme přidat
 * @param {number} maxGapFactor pojistka, kolikanásobně smí mezera narůst.
 *   Jan (prosinec 2026): „při maximálním roztažení zbývá hodně místa nahoře
 *   i dole“ — strop 3,5× byl moc nízko, takže krátká stránka s málo mezerami
 *   zůstala viset uprostřed. Roztažení má vždy VYPLNIT displej; mezera smí
 *   narůst i mnohonásobně, jinak je funkce k ničemu.
 */
export function planStretch(box, gaps, extraUnits, maxGapFactor = 40) {
  const identity = {
    totalH: box.h, extra: 0, bands: [{ y0: box.y, y1: box.y + box.h }],
    mapY: (y) => y, unmapY: (Y) => Y, dyFor: () => 0, cuts: [],
  };
  if (!(extraUnits > 0.5)) return identity;
  const top = box.y, bot = box.y + box.h;
  const gs = (gaps || [])
    .map(([a, b]) => [Math.max(top, Number(a)), Math.min(bot, Number(b))])
    .filter(([a, b]) => b - a > 0.5);
  // Stránka s JEDINÝM systémem nemá uvnitř co roztahovat — pak se místo přidá
  // rovnoměrně nad a pod obsah (systém zůstane uprostřed displeje a ne viset
  // v půlce s prázdnem nahoře i dole). Pořád jde jen o posun, noty se nemění.
  if (!gs.length) {
    const pad = extraUnits / 2;
    return {
      totalH: box.h + extraUnits, extra: extraUnits,
      bands: [{ y0: top, y1: bot }], cuts: [], padTop: pad,
      mapY: (y) => y + pad, unmapY: (Y) => Y - pad, dyFor: () => pad,
    };
  }
  const totalGap = gs.reduce((s, [a, b]) => s + (b - a), 0);
  if (!(totalGap > 0)) return identity;
  const factor = Math.min(1 + extraUnits / totalGap, maxGapFactor);
  const cuts = [];
  let cum = 0;
  for (const [a, b] of gs) {
    const add = (b - a) * (factor - 1);
    cuts.push({ y0: a, y1: b, add, before: cum });
    cum += add;
  }
  const mapY = (y) => {
    let d = 0;
    for (const c of cuts) {
      if (y <= c.y0) break;
      if (y >= c.y1) { d += c.add; continue; }
      d += (c.add * (y - c.y0)) / (c.y1 - c.y0);
      break;
    }
    return y + d;
  };
  const unmapY = (Y) => {
    let d = 0;
    for (const c of cuts) {
      const s0 = c.y0 + d, s1 = c.y1 + d + c.add;
      if (Y <= s0) break;
      if (Y >= s1) { d += c.add; continue; }
      return c.y0 + ((Y - s0) * (c.y1 - c.y0)) / (c.y1 - c.y0 + c.add);
    }
    return Y - d;
  };
  // Pásma obsahu = doplněk mezer uvnitř výřezu.
  const bands = [];
  let cur = top;
  for (const c of cuts) {
    if (c.y0 > cur) bands.push({ y0: cur, y1: c.y0 });
    cur = c.y1;
  }
  if (cur < bot) bands.push({ y0: cur, y1: bot });
  return {
    totalH: box.h + cum, extra: cum, bands, mapY, unmapY,
    dyFor: (y) => mapY(y) - y, cuts,
  };
}
