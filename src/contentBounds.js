// src/contentBounds.js
// Detekce obsahu na stránce not (ořez okrajů + vycentrování) a osnov.
//
// Vstup: šedotónová nebo RGBA data stránky z canvasu, libovolné rozlišení.
// Výstup: obdélník obsahu v POMĚRECH stránky (0..1) + sklon + osnovy.
//
// Postup:
//   1) Otsu práh → maska inkoustu.
//   2) Odhad sklonu: hledá se úhel, při kterém jsou linky osnov nejostřejší
//      (maximum součtu čtverců řádkového průmětu).
//   3) Dlouhé řádky/sloupce = linky. Linka, která NENÍ součástí pětičky osnov
//      a leží při okraji stránky, je naskenovaná hrana / čára pera → vymaže se
//      z masky, takže se do obsahu nepočítá.
//   4) Zbytek: bloková mapa 4×4 px. Blok je obsah, jen když má inkoust aspoň
//      ve 2 řádcích a 2 sloupcích (to samo zabije 1px čáry) a má souseda
//      v řádku bloků (to zabije smítka a prach).

const BLOCK = 4;
const MIN_INK = 3;
const MIN_ROWS = 2;
const MIN_COLS = 2;

function otsu(gray) {
  const hist = new Uint32Array(256);
  for (let i = 0; i < gray.length; i++) hist[gray[i]]++;
  const total = gray.length;
  let sum = 0;
  for (let i = 0; i < 256; i++) sum += i * hist[i];
  let wB = 0, sumB = 0, best = -1, thr = 128;
  for (let t = 0; t < 256; t++) {
    wB += hist[t];
    if (!wB) continue;
    const wF = total - wB;
    if (!wF) break;
    sumB += t * hist[t];
    const mB = sumB / wB;
    const mF = (sum - sumB) / wF;
    const v = wB * wF * (mB - mF) * (mB - mF);
    if (v > best) { best = v; thr = t; }
  }
  return thr;
}

function grayOf(rgba, w, h) {
  const gray = new Uint8Array(w * h);
  if (rgba.length === w * h) { gray.set(rgba); return gray; }
  for (let i = 0, p = 0; i < gray.length; i++, p += 4) {
    gray[i] = (rgba[p] * 299 + rgba[p + 1] * 587 + rgba[p + 2] * 114) / 1000;
  }
  return gray;
}

// Průmět do řádků s vyrovnáním sklonu (shear). Vrací histogram délek linek.
function rowProjection(ink, w, h, slope) {
  const rows = new Uint32Array(h + 2);
  for (let y = 0; y < h; y++) {
    const base = y * w;
    for (let x = 0; x < w; x++) {
      if (!ink[base + x]) continue;
      const yy = (y + slope * (x - w / 2)) | 0;
      if (yy >= 0 && yy < h) rows[yy]++;
    }
  }
  return rows;
}

function columnProjection(ink, w, h, slope) {
  const cols = new Uint32Array(w + 2);
  for (let y = 0; y < h; y++) {
    const base = y * w;
    for (let x = 0; x < w; x++) {
      if (!ink[base + x]) continue;
      const xx = (x - slope * (y - h / 2)) | 0;
      if (xx >= 0 && xx < w) cols[xx]++;
    }
  }
  return cols;
}

// Odhad sklonu: maximum součtu čtverců řádkového průmětu = nejostřejší linky.
function estimateSkew(ink, w, h, maxDeg = 3) {
  const maxSlope = Math.tan((maxDeg * Math.PI) / 180);
  const step = 0.0012;
  let bestSlope = 0, bestScore = -1;
  for (let slope = -maxSlope; slope <= maxSlope + 1e-9; slope += step) {
    const rows = rowProjection(ink, w, h, slope);
    let score = 0;
    for (let y = 0; y < h; y++) score += rows[y] * rows[y];
    if (score > bestScore) { bestScore = score; bestSlope = slope; }
  }
  return bestSlope;
}

// Najde špičky (dlouhé vodorovné linky) v průmětu a seskupí je do osnov.
function findLinePeaks(proj, minLen) {
  const peaks = [];
  for (let y = 1; y < proj.length - 1; y++) {
    if (proj[y] < minLen || proj[y] < proj[y - 1] || proj[y] < proj[y + 1]) continue;
    const last = peaks[peaks.length - 1];
    if (last && y - last.y <= 2) {
      if (proj[y] > last.v) { last.y = y; last.v = proj[y]; }
    } else peaks.push({ y, v: proj[y] });
  }
  return peaks;
}

function groupStaves(peaks, h) {  // Pětička linek se stejným rozestupem (tolerance 45 %).
  const groups = [];
  const staffRows = new Uint8Array(h + 2);
  let spacingSum = 0, spacingN = 0;
  for (let i = 0; i + 4 < peaks.length; i++) {
    const d = [];
    for (let k = 1; k < 5; k++) d.push(peaks[i + k].y - peaks[i + k - 1].y);
    const mean = d.reduce((a, b) => a + b, 0) / 4;
    if (mean < 2 || mean > h * 0.03) continue;
    const dev = Math.max(...d.map(x => Math.abs(x - mean))) / mean;
    if (dev > 0.45) continue;
    groups.push({ y: peaks[i].y, spacing: mean });
    spacingSum += mean; spacingN++;
    const y0 = peaks[i].y - Math.ceil(mean), y1 = peaks[i + 4].y + Math.ceil(mean);
    for (let y = Math.max(0, y0); y <= Math.min(h, y1); y++) staffRows[y] = 1;
    i += 3; // další pětička začíná až za touhle
  }
  return { groups, staffRows, spacing: spacingN ? spacingSum / spacingN : 0 };
}

/**
 * Smaže z masky tenké dlouhé komponenty (sken hrany stránky, čára pera)
 * a osamocená smítka. Osnova s notami zůstane, protože její obal je „tlustý“.
 */

/**
 * Smaže „plné“ pruhy při okraji stránky — typicky naskenovaná hrana, která
 * je silná (5–15 px) a táhne se podél celé strany. Rozhoduje hustota v pásu
 * u okraje: takový sloupec/řádek je z velké části černý (≥ 50 %), což se
 * u not nikdy nestane (noty zabírají jen zlomek výšky sloupce).
 */
function suppressEdgeBands(ink, w, h) {
  const eraseCols = new Uint8Array(w);
  const eraseRows = new Uint8Array(h);
  const fracCol = new Float32Array(w);
  const fracRow = new Float32Array(h);
  for (let x = 0; x < w; x++) {
    let c = 0;
    for (let y = 0; y < h; y++) if (ink[y * w + x]) c++;
    fracCol[x] = c / h;
  }
  for (let y = 0; y < h; y++) {
    let c = 0;
    const base = y * w;
    for (let x = 0; x < w; x++) if (ink[base + x]) c++;
    fracRow[y] = c / w;
  }
  const markRuns = (frac, dim, edgeZone, out) => {
    const maxRun = Math.round(dim * 0.10);
    let start = -1;
    for (let i = 0; i <= dim; i++) {
      const on = i < dim && frac[i] >= 0.5;
      if (on && start < 0) start = i;
      if ((!on || i === dim) && start >= 0) {
        const end = i; // exclusive
        const inEdge = start <= edgeZone || end >= dim - edgeZone;
        if (inEdge && end - start <= maxRun) {
          for (let k = start; k < end; k++) out[k] = 1;
        }
        start = -1;
      }
    }
  };
  markRuns(fracCol, w, Math.round(w * 0.08), eraseCols);
  markRuns(fracRow, h, Math.round(h * 0.08), eraseRows);
  let any = false;
  for (let i = 0; i < w; i++) if (eraseCols[i]) { any = true; break; }
  if (!any) for (let i = 0; i < h; i++) if (eraseRows[i]) { any = true; break; }
  if (!any) return;
  for (let y = 0; y < h; y++) {
    if (eraseRows[y]) {
      const base = y * w;
      for (let x = 0; x < w; x++) ink[base + x] = 0;
      continue;
    }
    for (let x = 0; x < w; x++) if (ink[y * w + x] && eraseCols[x]) ink[y * w + x] = 0;
  }
}

function suppressThinComponents(ink, w, h) {
  const seen = new Uint8Array(w * h);
  const stack = new Int32Array(w * h);
  const pixels = [];
  const maxThin = Math.max(3, Math.round(Math.min(w, h) * 0.025));
  const minLong = Math.min(w, h) * 0.30;
  const edgeX = w * 0.05, edgeY = h * 0.05;
  for (let start = 0; start < ink.length; start++) {
    if (!ink[start] || seen[start]) continue;
    let sp = 0;
    stack[sp++] = start;
    seen[start] = 1;
    pixels.length = 0;
    let minX = w, maxX = -1, minY = h, maxY = -1;
    while (sp) {
      const i = stack[--sp];
      pixels.push(i);
      const x = i % w, y = (i / w) | 0;
      if (x < minX) minX = x;
      if (x > maxX) maxX = x;
      if (y < minY) minY = y;
      if (y > maxY) maxY = y;
      for (let dy = -1; dy <= 1; dy++) {
        const yy = y + dy;
        if (yy < 0 || yy >= h) continue;
        for (let dx = -1; dx <= 1; dx++) {
          const xx = x + dx;
          if (xx < 0 || xx >= w) continue;
          const j = yy * w + xx;
          if (ink[j] && !seen[j]) { seen[j] = 1; stack[sp++] = j; }
        }
      }
    }
    const bw = maxX - minX + 1, bh = maxY - minY + 1;
    const long = Math.max(bw, bh), short = Math.min(bw, bh);
    // Tenká a dlouhá čára, která leží U OKRAJE stránky = sken hrana / pero.
    // Osnova je sice taky tenká a dlouhá, ale leží uvnitř stránky, ne v pásu
    // prvních/povních 5 % — proto se nesmaže.
    const nearEdge = minX <= edgeX || maxX >= w - edgeX || minY <= edgeY || maxY >= h - edgeY;
    const lineLike = nearEdge && short <= maxThin && long >= short * 20 && long >= minLong;
    if (lineLike || pixels.length <= 3) {
      for (const i of pixels) ink[i] = 0;
    }
  }
}

/**
 * @param {Uint8ClampedArray|Uint8Array} rgba RGBA nebo šedotón
 * @returns {{crop:{x,y,w,h}, angle:number, staff:{spacing,groups}, ok:boolean, ink:number}}
 */
export function analyzeContent(rgba, w, h) {
  const gray = grayOf(rgba, w, h);
  const hist = new Uint32Array(256);
  for (let i = 0; i < gray.length; i++) hist[gray[i]]++;
  const otsuThr = otsu(gray);
  // Otsu sám o sobě ztrácí tenké antialiasované linky (na 700 px široké
  // stránce jsou světle šedé) — osnovy se pak rozpadnou. Proto práh táhneme
  // od papíru: vše, co je o víc než 30 % tmavší než papír, je inkoust.
  const pct = (q) => {
    let acc = 0;
    const target = gray.length * q;
    for (let i = 0; i < 256; i++) { acc += hist[i]; if (acc >= target) return i; }
    return 255;
  };
  const paper = pct(0.90);
  const dark = pct(0.02);
  const paperThr = Math.min(235, Math.round(paper - 0.30 * Math.max(1, paper - dark)));
  const thr = Math.max(otsuThr, paperThr);
  const ink = new Uint8Array(w * h);
  let inkCount = 0;
  for (let i = 0; i < gray.length; i++) {
    if (gray[i] < thr) { ink[i] = 1; inkCount++; }
  }
  if (inkCount < w * h * 0.0008) {
    return { crop: { x: 0, y: 0, w: 1, h: 1 }, angle: 0,
             staff: { spacing: 0, groups: 0 }, ok: false, ink: 0 };
  }

  const slope = estimateSkew(ink, w, h);
  const angle = (Math.atan(slope) * 180) / Math.PI;

  // --- Vodorovné linky ---
  const rows = rowProjection(ink, w, h, slope);
  const hPeaks = findLinePeaks(rows, Math.max(20, w * 0.30));
  const staves = groupStaves(hPeaks, h);

  // Naskenovaná hrana / náhodná čára: dlouhý řádek mimo osnovy, u okraje.
  const noiseRow = new Uint8Array(h + 2);
  for (const p of hPeaks) {
    if (staves.staffRows[p.y]) continue;
    if (p.v < w * 0.45) continue;
    if (p.y < h * 0.18 || p.y > h * 0.82) noiseRow[p.y] = 1;
  }
  // --- Svislé linky ---
  const cols = columnProjection(ink, w, h, slope);
  const vPeaks = findLinePeaks(cols, Math.max(20, h * 0.30));
  const noiseCol = new Uint8Array(w + 2);
  for (const p of vPeaks) {
    if (p.v < h * 0.45) continue;
    if (p.x < w * 0.12 || p.x > w * 0.88) noiseCol[p.x] = 1;
  }

  // Vymazat šumové linky z masky (se zohledněním sklonu).
  if (noiseRow.some(v => v) || noiseCol.some(v => v)) {
    for (let y = 0; y < h; y++) {
      const base = y * w;
      for (let x = 0; x < w; x++) {
        if (!ink[base + x]) continue;
        const yy = (y + slope * (x - w / 2)) | 0;
        const xx = (x - slope * (y - h / 2)) | 0;
        if ((yy >= 0 && yy < h && noiseRow[yy]) || (xx >= 0 && xx < w && noiseCol[xx])) {
          ink[base + x] = 0;
        }
      }
    }
  }

  // --- Komponenty: tenké dlouhé čáry (sken hrany, pero) ---------------------
  // Bloková mapa níž je na TLUSTOU naskenovanou hranu krátká: pás 5–10 px
  // široký podél celé strany projde jako „obsah“. Spojité komponenty to
  // rozhodnou spolehlivě: hrana má poměr stran (délka / tloušťka) v desítkách,
  // kdežto osnova s notami je mnohem „tlustší“ (pět linek + noty + taktové
  // čáry tvoří jeden kompaktní celek).
  suppressEdgeBands(ink, w, h);
  suppressThinComponents(ink, w, h);

  // --- Bloková mapa obsahu ---
  const bw = Math.ceil(w / BLOCK), bh = Math.ceil(h / BLOCK);
  const okBlock = new Uint8Array(bw * bh);
  for (let by = 0; by < bh; by++) {
    for (let bx = 0; bx < bw; bx++) {
      let n = 0, rowsMask = 0, colsMask = 0;
      const y0 = by * BLOCK, x0 = bx * BLOCK;
      for (let y = y0; y < Math.min(y0 + BLOCK, h); y++) {
        const base = y * w;
        for (let x = x0; x < Math.min(x0 + BLOCK, w); x++) {
          if (ink[base + x]) {
            n++; rowsMask |= 1 << (y - y0); colsMask |= 1 << (x - x0);
          }
        }
      }
      if (n < MIN_INK) continue;
      let rc = 0, cc = 0;
      for (let i = 0; i < BLOCK; i++) {
        if (rowsMask & (1 << i)) rc++;
        if (colsMask & (1 << i)) cc++;
      }
      if (rc >= MIN_ROWS && cc >= MIN_COLS) okBlock[by * bw + bx] = 1;
    }
  }
  const solid = new Uint8Array(bw * bh);
  for (let by = 0; by < bh; by++) {
    for (let bx = 0; bx < bw; bx++) {
      if (!okBlock[by * bw + bx]) continue;
      const l = bx > 0 ? okBlock[by * bw + bx - 1] : 0;
      const r = bx < bw - 1 ? okBlock[by * bw + bx + 1] : 0;
      if (l || r) solid[by * bw + bx] = 1;
    }
  }
  const rowCount = new Uint16Array(bh), colCount = new Uint16Array(bw);
  for (let by = 0; by < bh; by++) {
    for (let bx = 0; bx < bw; bx++) if (solid[by * bw + bx]) rowCount[by]++;
  }
  for (let bx = 0; bx < bw; bx++) {
    for (let by = 0; by < bh; by++) if (solid[by * bw + bx]) colCount[bx]++;
  }
  let minBy = bh, maxBy = -1, minBx = bw, maxBx = -1;
  for (let by = 0; by < bh; by++) if (rowCount[by] >= 2) { if (by < minBy) minBy = by; maxBy = by; }
  for (let bx = 0; bx < bw; bx++) if (colCount[bx] >= 2) { if (bx < minBx) minBx = bx; maxBx = bx; }

  const staffOut = { spacing: staves.spacing / h, groups: staves.groups.length };
  if (maxBy < 0 || maxBx < 0) {
    return { crop: { x: 0, y: 0, w: 1, h: 1 }, angle, staff: staffOut, ok: false,
             ink: inkCount / (w * h) };
  }

  // Okraje: nechat malý odstup, ať noty nejsou nalepené na hranu displeje.
  // Obalová křivka se bere z CELÉ masky inkoustu (po odstranění sken hran
  // a smítek), NE z blokové mřížky: ta zahazovala osamocené bloky, takže
  // jediná hluboká basová nota daleko pod osnovou vypadla a rámeček ji
  // uřízl (Jan: „žádné noty nesmí být oříznuté, nikdy“). Maska je po
  // suppressEdgeBands/suppressThinComponents už očištěná, takže obsahuje
  // jen skutečný obsah stránky.
  let ex0 = w, ex1 = -1, ey0 = h, ey1 = -1;
  for (let y = 0; y < h; y++) {
    const base = y * w;
    for (let x = 0; x < w; x++) {
      if (!ink[base + x]) continue;
      if (x < ex0) ex0 = x;
      if (x > ex1) ex1 = x;
      if (y < ey0) ey0 = y;
      if (y > ey1) ey1 = y;
    }
  }
  if (ex1 < 0 || ey1 < 0) {
    return { crop: { x: 0, y: 0, w: 1, h: 1 }, angle, staff: staffOut, ok: false,
             ink: inkCount / (w * h) };
  }

  // --- HORIZONTÁLA PODLE OSNOV --------------------------------------------
  // Šířku rámečku určují LINKY OSNOV, nic jiného. Názvy hlasů a nástrojů
  // („R. Organ“, „Reed Organ“, „Soprano“) leží vlevo před osnovou; když se
  // počítají, rámeček se roztáhne doleva a noty se posunou doprava a zmenší
  // (Jan). Sloupec je osnova, jen když jím prochází DLOUHÝ vodorovný tah
  // (vlastní linka); písmeno, svorka i číslo jsou krátké tahy → nepočítají se.
  let hx0 = w, hx1 = -1;
  if (hPeaks.length >= 2) {
    const colHits = new Uint16Array(w);
    for (const p of hPeaks) {
      if (!staves.staffRows[p.y]) continue;
      // řádek linky se sklonem: y = peak − slope·(x − w/2)
      const on = new Uint8Array(w);
      for (let x = 0; x < w; x++) {
        const y = Math.round(p.y - slope * (x - w / 2));
        if (y < 0 || y >= h) continue;
        if (ink[y * w + x] || (y > 0 && ink[(y - 1) * w + x]) || (y < h - 1 && ink[(y + 1) * w + x])) on[x] = 1;
      }
      for (let x = 1; x < w - 1; x++) if (!on[x] && on[x - 1] && on[x + 1]) on[x] = 1; // 1px mezery
      let s = -1;
      for (let x = 0; x <= w; x++) {
        if (x < w && on[x]) { if (s < 0) s = x; }
        else if (s >= 0) {
          // Dlouhý tah = linka osnovy (ne písmeno, ne svorka, ne číslo).
          if (x - s >= w * 0.20) for (let k = s; k < x; k++) colHits[k]++;
          s = -1;
        }
      }
    }
    for (let x = 0; x < w; x++) if (colHits[x] >= 2) { if (x < hx0) hx0 = x; if (hx1 < x) hx1 = x; }
  }
  staffOut.x0 = hx0 / w; staffOut.x1 = (hx1 + 1) / w;   // diagnostika
  const padX = 0.012;
  const rawX0 = ex0 / w, rawX1 = (ex1 + 1) / w;
  let x0, x1;
  if (hx1 > hx0 && (hx1 - hx0) >= w * 0.25) {
    // Okraj se posouvá do volného místa, NIKDY přes inkoust: od kraje osnov
    // doleva/doprava jen dokud jsou sloupce prázdné. Když hned vedle stojí
    // nápis hlasu („R. Organ“), rámeček se zastaví před ním — žádná půlka
    // písmene u okraje.
    const padPx = Math.max(2, Math.round(w * 0.012));
    const colClean = (x) => {
      if (x < 0 || x >= w) return false;
      for (let y = 0; y < h; y++) if (ink[y * w + x]) return false;
      return true;
    };
    let lx = hx0, rx = hx1 + 1;
    for (let k = 0; k < padPx && colClean(lx - 1); k++) lx--;
    for (let k = 0; k < padPx && colClean(rx); k++) rx++;
    x0 = lx / w;
    x1 = rx / w;
  } else {
    // Pojistka: osnovy se nenašly → celý inkoust jako dřív.
    const cx = (rawX0 + rawX1) / 2;
    const halfW = Math.max(0.06, (rawX1 - rawX0) / 2 + padX);
    x0 = cx - halfW; x1 = cx + halfW;
  }

  // --- SVISLE SE ŘÍDÍ OSNOVAMI --------------------------------------------
  // Číslo stránky ani nadpis nesmí nafouknout výřez (Jan: „nahoře je hrozně
  // moc místa“). Nahoru se bere PRVNÍ OSNOVA a nad ni už jen inkoust, který
  // k ní patří (noty s pomocnými linkami) — tedy tahy s mezerou do ~2 roztečí
  // osnov. Číslo stránky / název jsou od osnovy dál, takže zůstanou venku.
  // Dřív se nad osnovu přidávalo pevných 2,5 % výšky stránky a tím se do
  // výřezu vtáhlo i číslo stránky → nahoře zůstal prázdný pruh vysoký jako
  // horní lišta (Jan to četl jako „pořád to počítá s lištou“).
  let vy0 = ey0, vy1 = ey1;
  let sy0 = -1, sy1 = -1;
  for (let y = 0; y < h; y++) {
    if (staves.staffRows[y]) { if (sy0 < 0) sy0 = y; sy1 = y; }
  }
  const edgePad = Math.max(2, Math.round(h * 0.012));   // vzduch kolem obsahu
  // Řádky se posuzují JEN ve sloupcích, které výřez opravdu obsahuje — jinak
  // by číslo stránky v levém okraji (mimo výřez) zase nafouklo horní okraj.
  const cx0 = Math.max(0, Math.floor(x0 * w));
  const cx1 = Math.max(cx0 + 1, Math.min(w, Math.ceil(x1 * w)));
  const rowHasInk = (y) => {
    const base = y * w;
    for (let x = cx0; x < cx1; x++) if (ink[base + x]) return true;
    return false;
  };
  let bandTop;
  if (sy0 >= 0 && sy1 > sy0) {
    vy0 = Math.max(0, sy0);
    vy1 = ey1;
    // Nahoru od první osnovy se berou i SAMOSTATNÉ PÁSY TEXTU nad osnovou —
    // název části skladby, název skladby, tempové označení (Jan: „často je nad
    // notami název části skladby, to tam musí zůstat“). Číslo stránky nebo
    // taktu je úzký pás (pár pixelů) → ten horní okraj neurčuje.
    const gapTol = Math.max(2, Math.round((staves.spacing || 4) * 1.2));
    const on = new Uint8Array(sy0 + 1);
    for (let y = 0; y <= sy0; y++) on[y] = rowHasInk(y) ? 1 : 0;
    const bands = [];
    let s = -1, last = -1;
    for (let y = 0; y <= sy0; y++) {
      if (on[y]) { if (s < 0) s = y; last = y; }
      else if (s >= 0 && y - last > gapTol) { bands.push([s, last]); s = -1; }
    }
    if (s >= 0) bands.push([s, last]);
    const maxGap = Math.round(h * 0.08);   // nad tím už je jiná část stránky
    let top = sy0;
    for (let i = bands.length - 1; i >= 0; i--) {
      const [a, b] = bands[i];
      if (top - b > maxGap) break;
      // Šířka pásu = nejširší řádek (linky osnov jsou v 560px podkladu
      // přerušované, takže rozsah přes celý pás by je podhodnotil).
      let widest = 0;
      for (let y = a; y <= b; y++) {
        const base = y * w;
        let lo = w, hi = -1;
        for (let x = cx0; x < cx1; x++) if (ink[base + x]) { if (x < lo) lo = x; if (x > hi) hi = x; }
        if (hi >= 0 && hi - lo + 1 > widest) widest = hi - lo + 1;
      }
      // Široký pás = skutečný text (název, tempové označení). Úzký = číslo.
      if (widest >= w * 0.04) top = a;
    }
    // Antialiasovaný okraj tahu je světlejší než práh inkoustu — bez tohohle
    // dorovnání zůstane na horní hraně uříznutá špička dříku noty nebo písmene.
    const softThr = Math.min(250, Math.round(thr + (paper - thr) * 0.5));
    const rowHasSoft = (yy) => {
      const base = yy * w;
      for (let x = cx0; x < cx1; x++) if (gray[base + x] < softThr) return true;
      return false;
    };
    let soft = 0;
    while (top > 0 && soft < 6 && rowHasSoft(top - 1)) { top--; soft++; }
    bandTop = top;
  } else {
    // Pojistka bez osnov: pás souvislého inkoustu.
    bandTop = Math.max(0, Math.round(vy0 - 0.025 * h));
    while (bandTop > 0 && rowHasInk(bandTop - 1)) bandTop--;
  }
  let y0 = Math.max(0, bandTop - Math.min(edgePad, Math.max(2, Math.round((staves.spacing || 4) * 1.2)))) / h;
  let bandBot = vy1;
  while (bandBot < h - 1 && rowHasInk(bandBot + 1)) bandBot++;
  // Dole je rezerva větší než nahoře: nejnižší basové noty s pomocnými linkami
  // nesmí na displeji vypadat uříznuté (Jan: „basové noty jsou oříznuté“).
  const bottomPad = Math.max(edgePad, Math.round(h * 0.022));
  let y1 = (Math.min(h - 1, bandBot + bottomPad) + 1) / h;
  staffOut.vy0 = vy0 / h; staffOut.vy1 = (vy1 + 1) / h;
  staffOut.inkY = [ey0 / h, (ey1 + 1) / h];
  staffOut.sy = [sy0 / h, sy1 / h];
  // Rámeček smí přesáhnout okraj stránky jen o PADDING. Dřív se při přetečení
  // POSOUVAL, aby zůstal celý na papíře — jenže tím se na jedné straně okraj
  // přidal a na druhé zmizel (dole pak nejnižší basové noty seděly na hraně,
  // nahoře zbylo 20 px). Rovnoměrné okraje jsou důležitější; plocha mimo
  // stránku je bílá, takže to vypadá jako papír s okrajem.
  x0 = Math.max(-padX, x0);
  x1 = Math.min(1 + padX, x1);
  y0 = Math.max(-0.012, y0);
  y1 = Math.min(1.012, y1);

  // --- PRÁZDNÉ MEZERY mezi obsahem (vertikální roztahování) ---------------
  // Roztahovat smí JEN skutečně prázdné řádky UVNITŘ výřezu — jinak by se od
  // not odtrhl text, který k nim patří (název části, dynamika, text pod osnovou).
  // Krajní mezery se nepočítají: ty drží okraj stránky (nahoře/dole vzduch).
  // `staffOut.gaps` = [[y0, y1], …] v poměrech výšky stránky.
  const gapMin = Math.max(3, Math.round((staves.spacing || 4) * 2));
  const gy0 = Math.max(0, Math.round(y0 * h));
  const gy1 = Math.min(h - 1, Math.round(y1 * h));
  const gaps = [];
  let runStart = -1;
  for (let y = gy0; y <= gy1 + 1; y++) {
    const hasInk = y <= gy1 && rowHasInk(y);
    if (!hasInk) {
      if (runStart < 0 && y <= gy1) runStart = y;
      continue;
    }
    if (runStart >= 0) {
      if (y - runStart >= gapMin && runStart > gy0 && y < gy1) {
        gaps.push([runStart / h, y / h]);
      }
      runStart = -1;
    }
  }
  staffOut.gaps = gaps;

  return {
    crop: { x: x0, y: y0, w: x1 - x0, h: y1 - y0 },
    angle,
    staff: staffOut,
    ok: true,
    ink: inkCount / (w * h),
  };
}
