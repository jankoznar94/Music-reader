<template>
  <div
    class="viewer"
    :class="{ 'mode-button': !isGestureMode }"
    ref="viewerEl"
    :style="{ '--topbar-h': barPad + 'px', '--page-pad': 'calc(8px + max(env(safe-area-inset-top, 0px), env(safe-area-inset-bottom, 0px)))', '--page-pad-b': 'calc(8px + max(env(safe-area-inset-top, 0px), env(safe-area-inset-bottom, 0px)))', '--edge-w': edgeW + 'px' }"
    @touchstart.passive="onTouchStart"
    @touchmove.passive="onTouchMove"
    @touchend.passive="onTouchEnd"
    @touchcancel.passive="onTouchCancel"
    @click="onTap"
  >
    <!-- JEDINÁ HORNÍ LIŠTA — trvale viditelná, vše na jednom místě.
         Jeden řádek: zpět · název skladby · počítadlo stránek · anotace · záložka · skok ·
         zvětšení (panel) · přehled stránek · listování sestavou
         Ploché, bez hover/focus efektů — jediný feedback je :active (Jan: mobilní PWA). -->
    <div class="top-bar" :class="{ hidden: barHidden }" ref="barEl">
      <div class="tb-row">
        <!-- Levá skupina -->
        <div class="tb-side left">
          <button class="tb-btn" @click="goBack" title="Zpět">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5"/><path d="M12 19l-7-7 7-7"/></svg>
          </button>
          <span v-if="group" class="tb-song">{{ songName }}</span>
          <!-- Listování sestavou — navigace, proto vlevo (a vyvažuje lištu) -->
          <div v-if="group" class="tb-nav">
            <button class="tb-btn" @click="prevSong" :disabled="groupIndex <= 0" title="Předchozí skladba">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M15 18l-6-6 6-6"/></svg>
            </button>
            <span class="tb-grp">{{ groupIndex + 1 }}/{{ groupSongs.length }}</span>
            <button class="tb-btn" @click="nextSong" :disabled="groupIndex >= groupSongs.length - 1" title="Další skladba">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg>
            </button>
          </div>
          <!-- SKUPINA „ORIENTACE V NOTÁCH“ — záložky, značky, skoky a čísla taktů
               v jedné svislé liště (Jan, listopad 2026: „horní lišta už je
               přeplněná“). Dotek lištu rozbalí, tah vybírá, puštění otevře
               okno, které dřív dělalo kliknutí na jednotlivé tlačítko. -->
          <!-- ANIMOVANÝ režim: jedna ikona pro celou skupinu (svislá lišta).
               TLAČÍTKOVÝ režim: stejná čtyři samostatná tlačítka jako dřív —
               skupina patří gestu, ne tlačítkům (Jan, prosinec 2026: „v
               tlačítkovém režimu musí zůstat vše při starém“). -->
          <button v-if="isGestureMode" class="tb-btn" data-gm-group="navig"
                  @pointerdown.prevent="onGroupDown($event, 'navig')"
                  :class="{ on: (gm.open && gm.mode === 'panel' && gm.groupKey === 'navig') || bookmarkMode || mkPanelOpen || jumpMode || barnumMode }"
                  title="Záložky, značky, skoky a čísla taktů">🔖</button>
          <template v-else>
            <button class="tb-btn" @click="openBookmark" :class="{ on: bookmarkMode }" title="Přidat záložku na tuto stránku">🔖</button>
            <button class="tb-btn tb-mark" @click="openMarks" :class="{ on: mkPanelOpen }"
                    title="Značky — skoky na písmena a čísla záchytných bodů">A</button>
            <button class="tb-btn" @click="toggleJumpMode" :class="{ on: jumpMode }" title="Vytvořit skok (Da Capo / VIDE)">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17L17 7"/><path d="M7 7h10v10"/></svg>
            </button>
            <button class="tb-btn" @click="toggleBarnum" :class="{ on: barnumMode }"
                    title="Číslování taktů — vkládat čísla a číst vytištěná (lupa)">
              <span class="tb-glyph-1">1</span>
            </button>
          </template>
        </div>
        <!-- Rezerva: drží místo pro počítadlo, které je na přesném středu lišty -->
        <div class="tb-mid-space" />
        <!-- Počítadlo stránek — na PŘESNÉM středu lišty (klik otevře zadání stránky).
             Je UVNITŘ .tb-row (ne jako sourozenec), aby se na úzkém displeji dalo
             přepnout do toku a nikdy nepřekrylo tlačítka — absolutní pozicování
             se pořád počítá proti .top-bar, protože .tb-row je statický. -->
        <button class="tb-page tb-page-center" @click="openPageGo" title="Přejít na stránku">
          {{ withOffset(dispPage(currentPage)) }} / {{ withOffset(totalPages) }}<span v-if="hiddenPages.length" class="tb-page-of"> (z {{ withOffset(rawPageCount) }})</span>
        </button>
        <!-- Pravá skupina -->
        <div class="tb-side right">
        <!-- ZPĚT / DOPŘEDU — GLOBÁLNĚ na hlavní liště (Jan, listopad 2026:
             „aby platily pro všechny nástroje globálně a bylo snadné akci
             vrátit bez zbytečného otevírání menu“). Reagují na pointerdown,
             pero doručovalo click až napodruhé. -->
        <button class="tb-btn" @pointerdown.prevent="undoAnnot" :disabled="!canUndo" title="Zpět (poslední akce)">
          <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7v6h6"/><path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13"/></svg>
        </button>
        <button class="tb-btn" @pointerdown.prevent="redoAnnot" :disabled="!canRedo" title="Dopředu (vrátit akci)">
          <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 7v6h-6"/><path d="M3 17a9 9 0 0 1 9-9 9 9 0 0 1 6 2.3L21 13"/></svg>
        </button>
        <!-- ANOTACE — v animovaném režimu se podržením tlačítka rozbalí nabídka
             nástrojů tahem (viz gmOpen). Krátké ťuknutí dělá totéž co dřív
             (zapne/vypne anotační režim), aby se ovládání nemátlo. -->
        <button class="tb-btn" ref="annotBtnEl" @click="onAnnotBtnClick"
                @pointerdown="onAnnotBtnDown" @pointerup="onAnnotBtnUp" @pointercancel="onAnnotBtnUp"
                :class="{ on: annotMode && !barnumMode, 'gm-armed': isGestureMode }"
                title="Anotace / listování">✏️</button>
        <!-- ČÍSLOVÁNÍ TAKTŮ SE PŘESUNULO DO SKUPINY „ORIENTACE V NOTÁCH“ vedle
             záložek, značek a skoků (Jan, listopad 2026) — na hlavní liště
             zůstala jedna ikona pro celou skupinu. -->
        <!-- ULOŽENÍ / SDÍLENÍ — vlastní tlačítko s ikonou diskety na HLAVNÍ LIŠTĚ
             (Jan, Nov 2026: „sekci Sdílet vyndáme z Anotačního okna. Dáme na
             hlavní lištu vlastní tlačítko s ikonou pro uložení.“). Panel nabídne
             dvě cesty podle příjemce (viz exportPdf). -->
        <button class="tb-btn" @click="toggleSharePanel" :class="{ on: sharePanelOpen }"
                title="Uložit a sdílet noty s poznámkami (vypálit PDF / PDF + JSON)">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><path d="M17 21v-8H7v8"/><path d="M7 3v5h8"/></svg>
        </button>
        <!-- Uložení stavu a vycentrování — na HLAVNÍ LIŠTĚ, ne v panelu zoomu.
             Ukládací tlačítka měla dosud stejnou podobu jako ostatní akce panelu
             a uživatel nerozeznal, které z nich ukládá STRÁNKU a které CELOU
             SKLADBU (Jan: „když ho teď sdílí dvě různé funkce“). Na liště jsou
             vidět trvale a jejich stav (uloženo / neuloženo) je po ruce. -->
        <!-- Jedno tlačítko pro veškeré uložené zobrazení: po klepnutí se
             otevře menu preferencí (stránka / celá skladba / rám) s vlastním
             košem u každé skupiny. -->
        <!-- SKUPINA „ZOBRAZENÍ“ — v animovaném režimu jedna svislá lišta; na
             tlačítku zůstává VIDĚT zvětšení. V TLAČÍTKOVÉM režimu zůstávají
             tři samostatná tlačítka jako dřív (vycentrovat · zvětšení · rotace). -->
        <button v-if="isGestureMode" class="tb-btn zoom-btn" data-gm-group="view"
                @pointerdown.prevent="onGroupDown($event, 'view')"
                :class="{ on: (gm.open && gm.mode === 'panel' && gm.groupKey === 'view') || zoomPanelOpen || rotPanelOpen || prefsPanelOpen }"
                title="Zobrazení — zvětšení, rotace a vycentrování">
          {{ Math.round(zoom * 100) }}%
        </button>
        <template v-else>
          <button class="tb-btn sm" :class="{ on: prefsPanelOpen }" @click="togglePrefsPanel"
                  title="Vycentrovat a preference zobrazení">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4"/></svg>
          </button>
          <button class="tb-btn zoom-btn" @click="toggleZoomPanel" :class="{ on: zoomPanelOpen }" title="Zvětšení a posun">
            {{ Math.round(zoom * 100) }}%
          </button>
          <button class="tb-btn zoom-btn" @click="toggleRotPanel" :class="{ on: rotPanelOpen }" title="Rotace stránky">
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-3-6.7"/><path d="M21 4v5h-5"/></svg>
            <span class="tb-rot-deg">{{ rotLabel }}</span>
          </button>
        </template>
        <button class="tb-btn" @click="toggleSlider" :class="{ on: sliderOpen }" title="Slider stránek">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18M15 3v18"/></svg>
        </button>
        <!-- Odebrání stránek — vlastní nabídka (odebrat / vrátit). -->
        <button class="tb-btn" @click="togglePagesPanel" :class="{ on: pagesPanelOpen }" title="Odebrat stránky">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 9h8M8 13h8M9 17h6"/><path d="M3 3l18 18"/></svg>
        </button>
        </div>
      </div>
      <!-- Počítadlo stránek se přesunulo DOVNITŘ .tb-row (viz výše) — tady už není. -->
    </div>

    <!-- ANIMOVANÝ REŽIM OVLÁDÁNÍ (volba v nastavení knihovny).
         Podržením ✏️ vyletí jeho duch do levého horního rohu pod hlavní lištu
         a tam se hned rozbalí svislá lišta nástrojů (ne pod tlačítkem — zakrýval
         by ji prst). Tahem svisle se vybírá nástroj; puštění ho potvrdí
         a otevře kruhový výběr voleb uprostřed stránky. -->
    <div v-if="gm.open" class="gm-root" :class="{ closing: gm.closing, panel: gm.mode === 'panel' }">
      <!-- Zachytávač dotyků, když lišta stojí otevřená a čeká na volbu (skupina
           z hlavní lišty i nabídka po ťuknutí na ✏️): dotyk mimo ni ji zavře,
           jinak by spadl do not a něco nakreslil. -->
      <div v-if="(gm.mode === 'panel' || gm.mode === 'tap') && !gm.holding" class="gm-catch"
           @pointerdown.stop.prevent="gmClose" />
      <div v-if="gm.ghost" class="gm-ghost"
           :style="{ left: gm.ghostX + 'px', top: gm.ghostY + 'px',
                     '--gx': (gm.btnCx - gm.ghostX) + 'px',
                     '--gy': (gm.btnCy - gm.ghostY) + 'px' }">
        <span class="gm-ghost-ico">{{ gm.ghostIco }}</span>
      </div>
      <!-- SLOUPEC POD TLAČÍTKEM: prázdná plocha, ve které se pohybuje puntík
           podle svislé polohy prstu; spojka z puntíku do vybraného kolečka
           ukazuje, že výběr patří prstu, který drží tlačítko. -->
      <svg v-if="gm.colH" class="gm-track" :class="{ closing: gm.closing }">
        <rect class="gm-track-band" :x="gm.btnCx - gm.btnW / 2" :y="gm.colY"
              :width="gm.btnW" :height="gm.colH" :rx="gm.btnW / 2" />
        <line class="gm-track-link" :x1="gmDotX" :y1="gmDotY"
              :x2="gmLinkX2" :y2="gmItemCy" />
        <circle class="gm-track-dot" :cx="gmDotX" :cy="gmDotY" r="10" />
      </svg>
      <div class="gm-col" :style="{ left: gm.colX + 'px', top: gm.colY + 'px' }">
        <button v-for="(it, i) in gmList" :key="it.key" class="gm-item"
                :class="{ active: gm.active === i }"
                :style="{ '--i': i, '--n': gmList.length }"
                :title="it.label || ''"
                @pointerdown.stop.prevent="gmTapItem(i)"
                @touchstart.stop.prevent="noopTouch" @touchend.stop="noopTouch">
          <span class="gm-circle" :class="{ sel: it.sel }">
            <span v-if="it.icon" class="gm-ico" :class="it.cls">{{ it.icon }}</span>
            <svg v-else class="gm-glyph-svg" :viewBox="it.vb">
              <text x="0" y="0" font-size="1" font-family="NotyDyn">{{ it.glyph }}</text>
            </svg>
          </span>
        </button>
      </div>
    </div>

    <!-- UNIVERZÁLNÍ ZAVÍRACÍ KŘÍŽEK (Jan, listopad 2026): jedno tlačítko
         v pravém dolním rohu zavře to, co je právě otevřené — nejdřív okno
         (panely, výběr čísla, umisťování značky/skoku), a když žádné není,
         ukončí anotační režim. Dřív šel režim vypnout jen dalším ťuknutím
         na ✏️ a okna zavíralo jen klepnutí mimo ně. -->
    <button v-if="overlayCloseVisible" class="overlay-close" @click.stop="closeTopOverlay"
            @pointerdown.stop @pointerup.stop @touchstart.stop="noopTouch"
            @touchend.stop="noopTouch" title="Zavřít">✕</button>

    <!-- KRUHOVÝ VÝBĚR VOLEB NÁSTROJE — uprostřed je tlačítko s fajfkou.
         Jeden parametr = koláč kolem fajfky; víc parametrů = SAMOSTATNÉ koláče
         kolem fajfky, každý se svou vybranou hodnotou ve středu. -->
    <svg v-if="pie.open" class="pie-svg" :class="{ closing: pie.closing }"
         :viewBox="'0 0 ' + pie.vw + ' ' + pie.vh">
      <circle class="pie-scrim" :cx="pie.cx" :cy="pie.cy" :r="Math.max(pie.vw, pie.vh)" />
      <!-- Název nástroje se tu ZÁMĚRNĚ nekreslí: každý koláč má vlastní popisek
           parametru a velký nápis uprostřed nahoře lezl do horního koláče
           (Jan, listopad 2026). -->
      <!-- Spojky rodič → vedlejší koláč: hierarchie musí být vidět hned. -->
      <g v-if="pie.links.length" class="pie-links">
        <line v-for="(l, i) in pie.links" :key="'lnk' + i" class="pie-link"
              :x1="l.x1" :y1="l.y1" :x2="l.x2" :y2="l.y2" />
      </g>
      <text v-for="(p, pi) in pie.pies" :key="'l' + p.key" class="pie-label"
            :class="{ minor: p.minor }"
            :x="p.cx" :y="p.lblY" text-anchor="middle">{{ p.label }}</text>
      <g v-for="(p, pi) in pie.pies" :key="p.key"
         :data-pie="pi" :data-cx="p.cx" :data-cy="p.cy" :data-r0="p.r0" :data-r1="p.r1"
         :data-parent="p.parent" :class="{ 'pie-minor': p.minor }">
        <!-- Výseč nese i SVŮJ NÁZEV (`<title>`): bez něj neměly výseče žádný
             popisek a u „Akce“ se čtyři ikony (↶ ↷ 🗑 ✕) daly snadno splést —
             uživatel hlásil, že „všechna tlačítka říkají smazat všechny
             anotace“ (Jan, prosinec 2026). -->
        <path v-for="(s, i) in p.sectors" :key="s.key" :d="s.d"
              class="pie-sec" :class="{ col: s.kind === 'color',
                                        hover: pie.hoverPie === pi && pie.hoverIdx === i,
                                        on: p.items[i].on, off: s.disabled }"
              :style="s.kind === 'color' ? { fill: s.color } : null"
              @pointerdown.stop.prevent="pieTapSector(pi, i)">
          <title>{{ p.items[i].label || '' }}</title>
        </path>
        <template v-for="(s, i) in p.sectors" :key="'ic' + s.key">
          <svg v-if="s.kind === 'glyph'" class="pie-glyph"
               :x="s.ix - s.isz / 2" :y="s.iy - s.isz / 2" :width="s.isz" :height="s.isz"
               :viewBox="s.vb">
            <text x="0" y="0" font-size="1" font-family="NotyDyn">{{ s.text }}</text>
          </svg>
          <text v-else-if="s.kind === 'text'" class="pie-ico txt" :class="{ on: p.items[i].on }"
                :x="s.ix" :y="s.iy"
                :style="'font-size:' + Math.max(11, Math.min(18, (p.r1 - p.r0) * 0.62)).toFixed(0) + 'px'"
                text-anchor="middle" dominant-baseline="central">{{ s.text }}</text>
          <!-- Styl rámu se nepopisuje slovem — kreslí se kroužek PRÁVĚ tím
               stylem (plný, čárkovaný, tečkovaný, dvojitý). Uživatel vidí, jak
               rám bude vypadat, bez čtení názvů (Jan, listopad 2026). -->
          <g v-else-if="s.kind === 'style'" class="pie-style-prev">
            <circle v-for="(c, ci) in styleRings(s.style, s.ix, s.iy, s.pzr)" :key="ci"
                    :cx="c.cx" :cy="c.cy" :r="c.r" :stroke-width="c.w"
                    :stroke-dasharray="c.dash" />
          </g>
          <g v-else>
            <!-- Barva = CELÁ výseč je tou barvou (Jan, listopad 2026: „při
                 vybírání barev bych spíš vybarvil danou barvou celou výseč“),
                 takže žádné malé kolečko uvnitř. Vybranou barvu drží akcentový
                 obrys výseče (třída `on`). -->
          </g>
        </template>
        <!-- Střed samostatného koláče = právě vybraná hodnota parametru -->
        <g v-if="p.hub" class="pie-hub">
          <circle class="pie-hub-bg" :cx="p.cx" :cy="p.cy" :r="p.r0 - 3" />
          <circle v-if="p.hub.kind === 'color'" :cx="p.cx" :cy="p.cy" :r="p.r0 - 7"
                  :fill="p.hub.color" stroke="rgba(231,226,220,0.9)" stroke-width="3" />
          <svg v-else-if="p.hub.kind === 'glyph'"
               :x="p.cx - p.hub.isz / 2" :y="p.cy - p.hub.isz / 2"
               :width="p.hub.isz" :height="p.hub.isz" :viewBox="p.hub.vb">
            <text x="0" y="0" font-size="1" font-family="NotyDyn">{{ p.hub.text }}</text>
          </svg>
          <g v-else-if="p.hub.kind === 'style'" class="pie-style-prev">
            <circle v-for="(c, ci) in styleRings(p.hub.style, p.cx, p.cy, p.hub.r)" :key="ci"
                    :cx="c.cx" :cy="c.cy" :r="c.r" :stroke-width="c.w"
                    :stroke-dasharray="c.dash" />
          </g>
          <text v-else class="pie-hub-txt" :x="p.cx" :y="p.cy" text-anchor="middle"
                :style="'font-size:' + Math.max(11, Math.min(20, p.r0 * 0.85)).toFixed(0) + 'px'"
                dominant-baseline="central">{{ p.hub.text }}</text>
        </g>
      </g>
      <g class="pie-hub-g" :class="{ hover: pie.hubHover }">
        <circle class="pie-check-bg" :cx="pie.cx" :cy="pie.cy" :r="pie.checkR - 2" />
        <circle class="pie-check-in" :cx="pie.cx" :cy="pie.cy" :r="pie.checkInR" />
        <path class="pie-check" :d="pie.checkD" :stroke-width="pie.checkW" />
      </g>
    </svg>

    <!-- Panel ZVĚTŠENÍ A POSUNU — otevírá se z tlačítka s procenty v liště.
         Dokud je otevřený, gesto dvěma prsty dělá POUZE zoom a posun
         (rotace je vypnutá) — Jan: „Při otevření nabídky zoomu se bude dělat
         zoom a změna pozice.“ -->
    <div v-if="zoomPanelOpen" class="zoom-panel zoom-panel-prefs" data-panel="zoom" :style="panelStyle('zoom')">
      <button class="panel-grip" title="Tažením přesuň panel, klepnutím zpět na výchozí místo"
              @pointerdown="panelDragStart($event, 'zoom')" @pointermove="panelDragMove"
              @pointerup="panelDragEnd" @pointercancel="panelDragEnd"
              @touchstart.stop.prevent="noopTouch" @touchmove.stop.prevent="noopTouch"
              @touchend.stop="noopTouch" @touchcancel.stop="noopTouch">⠿</button>

      <!-- Vycentrovat je na HLAVNÍ LIŠTĚ a tovární reset v menu preferencí.
           Ukládací ikony (zobrazení stránky / celé skladby) jsou i tady
           (Jan, Dec 2026): po zoomu a posunu musí být uložení po ruce,
           stejně jako v panelu rotace po otočení. -->
      <button class="zp-btn" @click="zoomOut" title="Oddálit">−</button>
      <span class="zp-val">{{ Math.round(zoom * 100) }} %</span>
      <button class="zp-btn" @click="zoomIn" title="Přiblížit">+</button>
      <button class="zp-btn num wide" @click="zoomFit" title="Zpět na 100 % (fit na šířku)">100 %</button>
      <span class="zp-sep" />
      <!-- Zoom dolů pod 100 % (Jan: „abych mohl oddálit stránku, když je
           originál moc velký") — meze jsou v ZOOM_MIN/ZOOM_MAX. -->
      <button class="zp-btn num" @click="zoomOutBig" title="Oddálit po 10 %">−10</button>
      <button class="zp-btn num" @click="zoomInBig" title="Přiblížit po 10 %">+10</button>
      <div class="prefs-row zoom-prefs-row">
        <div class="prefs-slot">
          <button class="zp-btn prefs-icon" :class="{ on: hasSavedPageView }"
                  @click="savePageViewAsDefault" title="Uložit zobrazení této stránky">
            <svg width="18" height="18" viewBox="0 0 24 24" :fill="hasSavedPageView ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 3h11l5 5v13H4z"/><path d="M15 3v5h5"/><path d="M9 13h6M9 17h4"/></svg>
          </button>
          <button v-if="hasSavedPageView" class="prefs-trash-badge" @click="deletePageView"
                  title="Smazat uložené zobrazení této stránky">
            <svg width="9" height="9" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16"/><path d="M9.5 7V4.5h5V7"/><path d="M6.5 7l1 13h9l1-13"/></svg>
          </button>
        </div>
        <div class="prefs-slot">
          <button class="zp-btn prefs-icon" :class="{ on: hasSavedZoom }"
                  @click="saveZoomAsDefault" title="Uložit zobrazení celé skladby">
            <svg width="18" height="18" viewBox="0 0 24 24" :fill="hasSavedZoom ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.6 6.8 19.1l1-5.8L3.5 9.2l5.9-.9z"/></svg>
          </button>
          <button v-if="hasSavedZoom" class="prefs-trash-badge" @click="deleteSongView"
                  title="Smazat výchozí zobrazení celé skladby">
            <svg width="9" height="9" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16"/><path d="M9.5 7V4.5h5V7"/><path d="M6.5 7l1 13h9l1-13"/></svg>
          </button>
        </div>
      </div>
    </div>

    <!-- MENU PREFERENCÍ — otevírá ho tlačítko „Vycentrovat“ na hlavní liště.
         Plochá řada ikon zarovnaná DOLEVA: stránka / hvězda / ořez / střed.
         Stejné ikony, jaké měla tato tlačítka dřív na liště (Jan: „ponechal
         bych původní design tlačítek pro uložení“); textové „Uložit“ mizí.
         Koše jsou druhá, drobná řada — jen pro položky, které jsou uložené. -->
    <div v-if="prefsPanelOpen" class="zoom-panel prefs-panel" data-panel="prefs" :style="panelStyle('prefs')">
      <button class="panel-grip" title="Tažením přesuň panel, klepnutím zpět na výchozí místo"
              @pointerdown="panelDragStart($event, 'prefs')" @pointermove="panelDragMove"
              @pointerup="panelDragEnd" @pointercancel="panelDragEnd"
              @touchstart.stop.prevent="noopTouch" @touchmove.stop.prevent="noopTouch"
              @touchend.stop="noopTouch" @touchcancel.stop="noopTouch">⠿</button>

      <div class="prefs-row">
        <div class="prefs-slot">
          <button class="zp-btn prefs-icon" :class="{ on: hasSavedPageView }"
                  @click="savePageViewAsDefault" title="Uložit zobrazení této stránky">
            <svg width="18" height="18" viewBox="0 0 24 24" :fill="hasSavedPageView ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 3h11l5 5v13H4z"/><path d="M15 3v5h5"/><path d="M9 13h6M9 17h4"/></svg>
          </button>
          <!-- Koš je IKONA, ne text (Jan), ale sedí přesně v rohu ikony stránky,
               takže je jasné, kterou preferenci maže. -->
          <button v-if="hasSavedPageView" class="prefs-trash-badge" @click="deletePageView"
                  title="Smazat uložené zobrazení této stránky">
            <svg width="9" height="9" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16"/><path d="M9.5 7V4.5h5V7"/><path d="M6.5 7l1 13h9l1-13"/></svg>
          </button>
        </div>
        <div class="prefs-slot">
          <button class="zp-btn prefs-icon" :class="{ on: hasSavedZoom }"
                  @click="saveZoomAsDefault" title="Uložit zobrazení celé skladby">
            <svg width="18" height="18" viewBox="0 0 24 24" :fill="hasSavedZoom ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.6 6.8 19.1l1-5.8L3.5 9.2l5.9-.9z"/></svg>
          </button>
          <button v-if="hasSavedZoom" class="prefs-trash-badge" @click="deleteSongView"
                  title="Smazat výchozí zobrazení celé skladby">
            <svg width="9" height="9" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16"/><path d="M9.5 7V4.5h5V7"/><path d="M6.5 7l1 13h9l1-13"/></svg>
          </button>
        </div>
        <span class="zp-sep" />
        <button class="zp-btn prefs-icon" :class="{ on: pageFramed }"
                @click="toggleGlobalFrame" title="Oříznout okraje — celá skladba">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 3v15h15"/><path d="M3 6h15v15"/></svg>
        </button>
        <!-- RUČNÍ ROZTAŽENÍ SYSTÉMŮ (jen s rámem): automatika vyplní displej
             naplno, tady jde přitáhnout nebo zase přidat. Ploché ikony, stav
             jen podle `disabled` — žádné hover efekty. -->
        <button class="zp-btn prefs-icon" :class="{ on: stretchFactor < 0.999 }"
                :disabled="!pageFramed || stretchFactor >= 0.999"
                @click="stretchMore"
                :title="'Roztáhnout systémy' + (pageFramed ? '' : ' (zapni ořez okrajů)')">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v18"/><path d="M8 6l4-3 4 3"/><path d="M8 18l4 3 4-3"/></svg>
        </button>
        <button class="zp-btn prefs-icon" :class="{ on: stretchFactor < 0.999 }"
                :disabled="!pageFramed || stretchFactor <= 0.001"
                @click="stretchLess" title="Stáhnout systémy k sobě">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v18"/><path d="M8 8l4 3 4-3"/><path d="M8 16l4-3 4 3"/></svg>
        </button>
        <span class="zp-sep" />
        <button class="zp-btn prefs-icon" @click="resetView"
                title="Vycentrovat na uložené zobrazení">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4"/></svg>
        </button>
        <span class="zp-sep" />
        <!-- TOVÁRNÍ RESET zobrazení: smaže všechny preference (všechny stránky,
             celou skladbu i rám). Dvě klepnutí — první jen „nabije“ tlačítko
             (bez dialogu, Jan dialogy nechce), druhé do 4 s opravdu smaže. -->
        <button class="zp-btn prefs-icon prefs-reset" :class="{ armed: resetArmed }"
                @click="factoryResetViews"
                :title="resetArmed ? 'Klepni znovu — smaže všechny preference' : 'Smazat všechny preference (tovární reset zobrazení)'">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16"/><path d="M9.5 7V4.5h5V7"/><path d="M6.5 7l1 13h9l1-13"/><path d="M10 11v6M14 11v6"/></svg>
        </button>
      </div>
    </div>

    <!-- Panel ODEBRÁNÍ STRÁNEK — vlastní nabídka v liště. Odebírání je VRATNÉ:
         nic se nevyhazuje z PDF, jen se stránka přestane zobrazovat a listovat
         přes ni (anotace, záložky a skoky na ní zůstávají v datech). -->
    <div v-if="pagesPanelOpen" class="zoom-panel" data-panel="pages" :style="panelStyle('pages')">
      <button class="panel-grip" title="Tažením přesuň panel, klepnutím zpět na výchozí místo"
              @pointerdown="panelDragStart($event, 'pages')" @pointermove="panelDragMove"
              @pointerup="panelDragEnd" @pointercancel="panelDragEnd"
              @touchstart.stop.prevent="noopTouch" @touchmove.stop.prevent="noopTouch"
              @touchend.stop="noopTouch" @touchcancel.stop="noopTouch">⠿</button>

      <button class="zp-btn" @click="removeCurrentPage" :disabled="totalPages <= 1" title="Odebrat tuto stránku ze skladby">−</button>
      <span class="zp-val">Odebrat str. {{ dispPage(currentPage) }}</span>
      <span class="zp-sep" />
      <!-- Posun číslování (jiné vydání / noty začínající vyšší stránkou).
           Krok o 1 je dost rychlý (držení tlačítka nechci — Janovy PWA
           nesmí mít hover/focus stavy; klik = akce) a hrubý skok se dělá
           zadáním „první stránky“ v dialogu Přejít na stránku. -->
      <button class="zp-btn" @click="bumpOffset(-1)" :disabled="pagesOffset <= 0" title="Posunout číslování o 1 níž">−</button>
      <span class="zp-val" :class="{ dim: pagesOffset === 0 }">posun {{ pagesOffset > 0 ? '+' : '' }}{{ pagesOffset }}</span>
      <button class="zp-btn" @click="bumpOffset(1)" title="Posunout číslování o 1 výš">+</button>
      <span class="zp-sep" />
      <button class="zp-btn" @click="restoreRemovedPages" :disabled="!hiddenPages.length" title="Vrátit odebrané stránky">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/></svg>
      </button>
      <span class="zp-val" :class="{ dim: !hiddenPages.length }">odebráno {{ hiddenPages.length }}</span>
      <span class="zp-sep" />
      <button class="zp-btn" @click="pagesListOpen = !pagesListOpen" :class="{ on: pagesListOpen }" title="Seznam odebraných stránek">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 6h16M4 12h16M4 18h16"/></svg>
      </button>
    </div>
    <!-- Seznam odebraných stránek — jednotlivé navrácení (vždy jde o stránky
         původního PDF, proto ukazujeme původní číslo, ne pořadí v oříznuté skladbě). -->
    <div v-if="pagesPanelOpen && pagesListOpen" class="pages-list">
      <div class="jp-subtitle">Odebrané stránky</div>
      <div v-if="!hiddenPages.length" class="jp-hint">Žádná stránka není odebraná.</div>
      <div v-for="p in hiddenPages" :key="p" class="jp-item">
        <span class="jp-item-label">Původní str. {{ p + 1 }}</span>
        <button class="jp-btn" @click="restorePage(p)" title="Vrátit tuto stránku">Vrátit</button>
      </div>
    </div>

    <!-- Panel ROTACE — samostatná nabídka s VLASTNÍM tlačítkem v liště.
         Vše, co souvisí s otáčením stránky, je jen tady (dřív to bylo společně
         s zoomem v jednom panelu a gesto pak nevědělo, co má dělat).
         Dokud je otevřený, gesto dvěma prsty dělá POUZE rotaci.
         Referenční mřížka se zobrazuje JEN u rotace, u zoomu ne. -->
    <div v-if="rotPanelOpen" class="zoom-panel rot-panel" data-panel="rot" :style="panelStyle('rot')">
      <button class="panel-grip" title="Tažením přesuň panel, klepnutím zpět na výchozí místo"
              @pointerdown="panelDragStart($event, 'rot')" @pointermove="panelDragMove"
              @pointerup="panelDragEnd" @pointercancel="panelDragEnd"
              @touchstart.stop.prevent="noopTouch" @touchmove.stop.prevent="noopTouch"
              @touchend.stop="noopTouch" @touchcancel.stop="noopTouch">⠿</button>

      <!-- Otočení stránky: hrubé po 90° (na šířku), jemné po 1° a nejjemnější
           po 0,1° (křivý sken). Tlačítka 1° a 0,1° jdou DRŽET — úhel plynule
           nabíhá, takže se dostane i na velký úhel bez mnoha klepání. -->
      <button class="zp-btn" @click="rotateBy(-90)" title="Otočit vlevo o 90°">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/></svg>
      </button>
      <button class="zp-btn" @click="rotateClick(-1)" title="Otočit vlevo o 1° (drž pro plynulé otáčení)"
              @pointerdown="rotHoldStart(-1)" @pointerup="rotHoldStop" @pointercancel="rotHoldStop" @pointerleave="rotHoldStop">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M15 18l-6-6 6-6"/></svg>
      </button>
      <button class="zp-btn fine" @click="rotateClick(-0.1)" title="Otočit vlevo o 0,1° (drž pro plynulé doladění)"
              @pointerdown="rotHoldStart(-0.1)" @pointerup="rotHoldStop" @pointercancel="rotHoldStop" @pointerleave="rotHoldStop">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M15 18l-6-6 6-6"/></svg>
      </button>
      <button class="zp-rot" @click="resetRotation" title="Klepnutím zrušit otočení">{{ rotLabel }}</button>
      <button class="zp-btn fine" @click="rotateClick(0.1)" title="Otočit vpravo o 0,1° (drž pro plynulé doladění)"
              @pointerdown="rotHoldStart(0.1)" @pointerup="rotHoldStop" @pointercancel="rotHoldStop" @pointerleave="rotHoldStop">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg>
      </button>
      <button class="zp-btn" @click="rotateClick(1)" title="Otočit vpravo o 1° (drž pro plynulé otáčení)"
              @pointerdown="rotHoldStart(1)" @pointerup="rotHoldStop" @pointercancel="rotHoldStop" @pointerleave="rotHoldStop">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg>
      </button>
      <button class="zp-btn" @click="rotateBy(90)" title="Otočit vpravo o 90°">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-3-6.7"/><path d="M21 4v5h-5"/></svg>
      </button>
      <!-- UKLÁDÁNÍ ZOBRAZENÍ PŘÍMO V PANELU ROTACE (Jan, Dec 2026):
           „Zobrazení menu preferencí po rotaci nefunguje. Bylo by lepší ho
           zobrazit rovnou zároveň s menu pro rotaci. Třeba pod něj.“
           Panel rotace se otvírá SÁM tříprstým gestem, takže ukládací ikony
           (zobrazení stránky / celé skladby) jsou po otočení vždy po ruce —
           bez druhého okna a bez spoléhání na konec dotyku. -->
      <div class="prefs-row rot-prefs-row">
        <div class="prefs-slot">
          <button class="zp-btn prefs-icon" :class="{ on: hasSavedPageView }"
                  @click="savePageViewAsDefault" title="Uložit zobrazení této stránky">
            <svg width="18" height="18" viewBox="0 0 24 24" :fill="hasSavedPageView ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 3h11l5 5v13H4z"/><path d="M15 3v5h5"/><path d="M9 13h6M9 17h4"/></svg>
          </button>
          <button v-if="hasSavedPageView" class="prefs-trash-badge" @click="deletePageView"
                  title="Smazat uložené zobrazení této stránky">
            <svg width="9" height="9" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16"/><path d="M9.5 7V4.5h5V7"/><path d="M6.5 7l1 13h9l1-13"/></svg>
          </button>
        </div>
        <div class="prefs-slot">
          <button class="zp-btn prefs-icon" :class="{ on: hasSavedZoom }"
                  @click="saveZoomAsDefault" title="Uložit zobrazení celé skladby">
            <svg width="18" height="18" viewBox="0 0 24 24" :fill="hasSavedZoom ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.6 6.8 19.1l1-5.8L3.5 9.2l5.9-.9z"/></svg>
          </button>
          <button v-if="hasSavedZoom" class="prefs-trash-badge" @click="deleteSongView"
                  title="Smazat výchozí zobrazení celé skladby">
            <svg width="9" height="9" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16"/><path d="M9.5 7V4.5h5V7"/><path d="M6.5 7l1 13h9l1-13"/></svg>
          </button>
        </div>
      </div>
    </div>

    <!-- Panel ULOŽENÍ (Sdílet) — vlastní nabídka tlačítka diskety v liště.
         Vyndané z Anotačního okna (Jan, Nov 2026). Dvě cesty podle příjemce:
         vypálené PDF pro kohokoli a čisté PDF + overlay.json pro naši appku. -->
    <div v-if="sharePanelOpen" class="zoom-panel share-panel" data-panel="share" :style="panelStyle('share')">
      <button class="panel-grip" title="Tažením přesuň panel, klepnutím zpět na výchozí místo"
              @pointerdown="panelDragStart($event, 'share')" @pointermove="panelDragMove"
              @pointerup="panelDragEnd" @pointercancel="panelDragEnd"
              @touchstart.stop.prevent="noopTouch" @touchmove.stop.prevent="noopTouch"
              @touchend.stop="noopTouch" @touchcancel.stop="noopTouch">⠿</button>
      <button class="ap-share-btn" :disabled="!!exporting" @click="exportPdf('burn')"
              title="Vypálit poznámky do PDF — otevře kdokoli, i bez aplikace">
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4"/><path d="M9 15l4-4 4 4"/><path d="M13 11v7"/></svg>
        <span>Vypálit PDF</span>
      </button>
      <button class="ap-share-btn" :disabled="!!exporting" @click="exportPdf('bundle')"
              title="Čisté PDF + overlay.json v .zip — pro naši aplikaci">
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7l9-4 9 4v10l-9 4-9-4z"/><path d="M3 7l9 4 9-4"/><path d="M12 11v10"/></svg>
        <span>PDF + JSON</span>
      </button>
    </div>

    <!-- Aktivní stránka (vlastní oblast pod lištou — lišta noty nepřekrývá) -->
    <div class="page-area" ref="pageAreaEl">
    <!-- Bílé plátno POD stránkou — VŽDY, pro každou stránku (Jan, Sep 2026:
         „Tohle by měl být výchozí stav u všech stránek. I neupravených.“).
         Dřív svítilo jen u transformovaného papíru a výchozí stav nechával
         tmavý rám, takže neupravená stránka vypadala opticky menší než
         upravená — po zoomu/rotaci se okolí vybílilo a papír „přiskočil“.
         Je to viewport-ový overlay pod lištou, takže kryje celou čtecí plochu
         bez ohledu na to, jak je papír zrovna transformovaný. -->
    <div class="sheet-backdrop" aria-hidden="true" />
    <!-- POČÍTADLO STRÁNEK I SE SCHOVANOU LIŠTOU (Jan, 27. 11. 2026): malý
         ukazatel nahoře uprostřed, aby uživatel věděl, kde v notách je, i když
         čte naplno. Ťuknutí otevře stejné zadání stránky jako počítadlo v liště. -->
    <button v-if="barHidden && !pie.open && !gm.open" class="tb-page-float"
            @click.stop="openPageGo" title="Přejít na stránku">
      {{ withOffset(dispPage(currentPage)) }} / {{ withOffset(totalPages) }}
    </button>

    <!-- Pruhy u okrajů = místo, kde se listuje PRSTEM (jen při čtení).
         Vizuální pomůcka, nedrží dotyk — ten dojde až na .viewer.
         Šířku drží --edge-w, aby vizuál odpovídal přesně tomu, kde listování
         opravdu funguje (edgeWidth() v JS). -->
    <div v-if="!jumpPlaceMode && !jumpTargetMode && !annotMode" class="edge-hint left" />
    <div v-if="!jumpPlaceMode && !jumpTargetMode && !annotMode" class="edge-hint right" />

    <!-- Přepínání stránek v ANOTAČNÍM režimu. Okrajové tap zóny v anotaci
         mizí (jinak by nešlo psát poznámky až do kraje), takže listování
         obstarají dvě samostatná tlačítka — jen v anotaci. -->
    <div v-if="annotMode" class="annot-nav">
      <button class="annot-nav-btn" :disabled="!canPrevPage" @click.stop="prevPage"
              title="Předchozí stránka">
        <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M15.5 5L8.5 12l7 7"/></svg>
      </button>
      <button class="annot-nav-btn" :disabled="!canNextPage" @click.stop="nextPage"
              title="Další stránka">
        <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 5l7 7-7 7"/></svg>
      </button>
    </div>
    <!-- .stage = vnější box, jehož rozměry odpovídají tomu, jak stránka zabírá
         na obrazovce PO OTOČENÍ (při 90°/270° prohozené). Nese zoom a posun.
         .rotor uvnitř je přesně velký jako neotočená stránka a otáčí se kolem
         svého středu — díky tomu se canvas, anotační vrstva I tlačítka skoků
         otočí SPOLU a poznámky zůstanou přilepené k notám. -->
    <div class="stage backdrop" :class="{ rotated: rot !== 0 }" :style="stageStyle"
         @pointerleave="onLayerUp" @pointercancel="onLayerUp">
     <div class="rotor" :style="rotorStyle">
      <canvas ref="canvasEl" class="pdf-canvas" />
      <!-- Anotační vrstva nad PDF -->
      <svg
        ref="layerSvgEl"
        class="annot-layer"
        :class="{ active: annotMode || jumpPlaceMode || jumpTargetMode || mkPickMode || mkPanelOpen || !!jumpSel }"
        :width="cssW"
        :height="cssH"
        :viewBox="viewBoxStr"
        @pointerdown.prevent="onLayerDown($event)"
        @pointermove.prevent="onLayerMove($event)"
        @pointerup.prevent="onLayerUp"
        @pointercancel.prevent="onLayerUp"
        @pointerleave.prevent="onLayerUp"
      >
        <!-- Překreslené anotace aktuální stránky -->
        <g v-for="it in pageItems" :key="it.id" :data-id="it.id" :transform="warpTransform(it)">
          <!-- Vykreslit tah (tužka / zvýraznění) -->
          <path
            v-if="isStroke(it)"
            :d="pathD(it)"
            fill="none"
            :stroke="it.color"
            :stroke-width="it.width"
            :opacity="it.opacity"
            stroke-linecap="round"
            stroke-linejoin="round"
            :class="{ hl: it.tool === 'highlighter' }"
          />
          <!-- Zvýrazňovač: čtyřúhelník postavený vodorovně se čtečkou, uložený
               v souřadnicích vrstvy (poly) — drží se not i při rotaci. -->
          <path
            v-else-if="it.tool === 'highlighter' && it.poly"
            :d="hlPathD(it)"
            :fill="it.color" :opacity="it.opacity != null ? it.opacity : 1"
            class="hl"
          />
          <!-- Starší zvýrazňovače bez poly (uložené před opravou) — obdélník -->
          <rect
            v-else-if="it.tool === 'highlighter'"
            :x="Math.min(it.x1, it.x2)" :y="Math.min(it.y1, it.y2)"
            :width="Math.abs(it.x2 - it.x1)" :height="Math.abs(it.y2 - it.y1)"
            :fill="it.color" :opacity="it.opacity != null ? it.opacity : 1"
            class="hl"
          />
          <!-- Textová anotace — volitelně v hranatém rámečku (Jan, Oct 2026).
               Rámeček se počítá ze STEJNÉ geometrie jako výběr rukou a hit-test
               (textBorderBox), aby rám seděl na text a prvek šel chytit uvnitř něj. -->
          <g v-else-if="isText(it)">
            <!-- Značky (mk) mají rámec VŽDY — je to jejich označení; rámeček se
                 počítá ze stejného (na bod vycentrovaného) otisku jako text,
                 takže i on sedí středem na bodu ťuknutí (Jan, 20. 11. 2026). -->
            <rect
              v-for="r in ((it.border || it.mk) ? textBorderRects(it) : [])" :key="r.key"
              :x="r.x" :y="r.y" :width="r.width" :height="r.height"
              :stroke-dasharray="r.dash || undefined"
              class="text-border"
              fill="none" :stroke="it.color" stroke-width="1.5"
              :opacity="it.opacity != null ? it.opacity : 1"
            />
            <text
              :x="it.x" :y="textRenderY(it)"
              :fill="it.color"
              :font-size="it.size"
              font-family="system-ui, sans-serif"
              :opacity="it.opacity != null ? it.opacity : 1"
              :text-anchor="it.mk ? 'middle' : 'start'"
            >{{ it.text }}</text>
          </g>
          <!-- Dynamika (p, f, mp...) — notační font NotyDyn (SMuFL glyfy) -->
          <text
            v-else-if="it.tool === 'dynamic'"
            :x="it.x" :y="it.y"
            :fill="it.color"
            :font-size="it.size"
            font-family="'NotyDyn', serif"
            :opacity="it.opacity != null ? it.opacity : 1"
            text-anchor="middle"
          >{{ annotDisplayText(it) }}</text>
          <!-- Značky pro výšky not (posuvky, ozdoby, artikulace) a VLOŽENÉ NOTY —
               stejný princip jako dynamika: klepnutím na dlaždici se glyf položí na
               noty. Nota se kreslí týmž prvkem i ukotvením (střed = místo klepnutí). -->
          <g
            v-else-if="it.tool === 'mark' || it.tool === 'note'"
            :opacity="it.opacity != null ? it.opacity : 1"
          >
            <text
              :x="it.x" :y="it.y"
              :transform="noteFlipTransform(it)"
              :fill="it.color"
              :stroke="it.tool === 'note' ? it.color : 'none'"
              :stroke-width="noteStroke(it)"
              paint-order="stroke"
              :font-size="it.size"
              font-family="'NotyDyn', serif"
              text-anchor="middle"
            >{{ annotDisplayText(it) }}</text>
            <!-- Tečka tečkovaného rytmu — font ji neobsahuje, kreslí se jako kruh
                 stejnou barvou a stejným ztlustňujícím tahem jako nota. -->
            <circle
              v-if="noteDot(it)"
              :cx="noteDot(it).cx" :cy="noteDot(it).cy" :r="noteDot(it).r"
              :fill="it.color" :stroke="it.color" :stroke-width="noteStroke(it)"
            />
            <!-- Pomocné (příčné) linky — kreslí se MIMO zrcadlení noty: patří
                 osnově, ne orientaci noty. -->
            <line
              v-for="(l, li) in noteLedgers(it)" :key="'lg' + li"
              :x1="l.x1" :y1="l.y1" :x2="l.x2" :y2="l.y2"
              :stroke="it.color" :stroke-width="noteStroke(it)" stroke-linecap="butt"
            />
          </g>
          <!-- Crescendo (otvírá se vpravo) / decrescendo (otvírá se vlevo) -->
          <!-- Uložený klín: špička (x1,y1), dvě ramena (x2,y2) a (x3,y3). ŽÁDNÁ středová čára. -->
          <g v-else-if="it.tool === 'crescendo' || it.tool === 'decrescendo'"
             :opacity="it.opacity != null ? it.opacity : 1">
            <line :x1="it.x1" :y1="it.y1" :x2="it.x2" :y2="it.y2" :stroke="it.color" :stroke-width="it.width" stroke-linecap="round" />
            <line :x1="it.x1" :y1="it.y1" :x2="it.x3" :y2="it.y3" :stroke="it.color" :stroke-width="it.width" stroke-linecap="round" />
          </g>
        </g>
        <!-- Aktivní prvek -->
        <!-- Aktivní tah / klín / umístění textu -->
        <g v-if="activeItem" :transform="warpTransform(activeItem)">
          <path
            v-if="isStroke(activeItem)"
            :d="pathD(activeItem)"
            fill="none" :stroke="activeItem.color" :stroke-width="activeItem.width"
            :opacity="activeItem.opacity" stroke-linecap="round" stroke-linejoin="round"
            :class="{ hl: activeItem.tool === 'highlighter' }"
          />
          <line v-else-if="activeItem.tool === 'crescendo' || activeItem.tool === 'decrescendo'"
            :x1="activeItem.x1" :y1="activeItem.y1" :x2="activeItem.x2" :y2="activeItem.y2"
            :stroke="activeItem.color" :stroke-width="activeItem.width" stroke-linecap="round" />
          <!-- Dynamika / značka: náhled budoucího glyfu (text zatím prázdný → tečka), ať uživatel vidí, co dostane -->
          <g
            v-else-if="isNotationText(activeItem) && activeItem.text"
            :opacity="activeItem.opacity != null ? activeItem.opacity : 1"
          >
            <text
              :x="activeItem.x" :y="activeItem.y"
              :transform="noteFlipTransform(activeItem)"
              :fill="activeItem.color"
              :font-size="activeItem.size"
              font-family="'NotyDyn', serif"
              text-anchor="middle"
            >{{ annotDisplayText(activeItem) }}</text>
            <circle
              v-if="noteDot(activeItem)"
              :cx="noteDot(activeItem).cx" :cy="noteDot(activeItem).cy" :r="noteDot(activeItem).r"
              :fill="activeItem.color"
            />
            <!-- Pomocné linky už při umísťování — uživatel vidí, co dostane. -->
            <line
              v-for="(l, li) in noteLedgers(activeItem)" :key="'alg' + li"
              :x1="l.x1" :y1="l.y1" :x2="l.x2" :y2="l.y2"
              :stroke="activeItem.color" :stroke-width="noteStroke(activeItem)" stroke-linecap="butt"
            />
          </g>
          <!-- Text: náhled rámečku už při umísťování — uživatel vidí čtverec
               ještě předtím, než napíše text (jinak by „border“ objevil až po uložení). -->
          <g v-else-if="activeItem.tool === 'text'">
            <rect
              v-for="r in (activeItem.border ? textBorderRects(activeItem) : [])" :key="r.key"
              :x="r.x" :y="r.y" :width="r.width" :height="r.height"
              :stroke-dasharray="r.dash || undefined"
              class="text-border"
              fill="none" :stroke="activeItem.color" stroke-width="1.5"
              :opacity="activeItem.opacity != null ? activeItem.opacity : 1"
            />
            <circle :cx="activeItem.x" :cy="activeItem.y" r="6"
              fill="none" :stroke="activeItem.color" stroke-width="2" />
          </g>
          <circle v-else :cx="activeItem.x" :cy="activeItem.y" r="6"
            fill="none" :stroke="activeItem.color" stroke-width="2" />
        </g>

        <!-- Live preview při sběru bodů zobáčku — kam uživatel klikl, než se klín vykreslí -->
        <g v-if="wedgePoints.length" class="wedge-preview" :transform="warpTransform(wedgePoints[0])">
          <line
            v-if="wedgePoints.length >= 2"
            :x1="wedgePoints[0].x" :y1="wedgePoints[0].y"
            :x2="wedgePoints[1].x" :y2="wedgePoints[1].y"
            :stroke="annotColor" :stroke-width="annotSize" stroke-linecap="round"
            :opacity="0.5"
          />
          <circle
            v-for="(pt, i) in wedgePoints" :key="i"
            :cx="pt.x" :cy="pt.y" r="9"
            fill="none" :stroke="annotColor" stroke-width="2.5"
          />
          <circle
            v-for="(pt, i) in wedgePoints" :key="'c'+i"
            :cx="pt.x" :cy="pt.y" r="3.5"
            :fill="annotColor"
          />
        </g>

        <!-- Umisťování tlačítka skoku: náhled TAŽENÉHO obdélníku (rectangle
             select). Táhne se z rohu do rohu — tlačítko pak má přesně ty
             rozměry, které uživatel vidí. -->
        <g v-if="jumpPlaceMode && jumpDragRect" class="wedge-preview" :transform="warpTransform(jumpDragRect)">
          <rect
            :x="jumpDragRect.x" :y="jumpDragRect.y"
            :width="jumpDragRect.w" :height="jumpDragRect.h"
            fill="rgba(216,166,87,0.10)" stroke="var(--accent,#d8a657)" stroke-width="2"
            stroke-dasharray="6 4" rx="4"
          />
        </g>

        <!-- Náhled označení taktu/systému při číslování taktů (tažení myší/perem) -->
        <g v-if="barDragRect" class="wedge-preview" :transform="warpTransform(barDragRect)">
          <rect
            :x="barDragRect.x" :y="barDragRect.y"
            :width="barDragRect.width" :height="barDragRect.height"
            fill="none" :stroke="annotColor" stroke-width="1.5" stroke-dasharray="6 4"
          />
        </g>

        <!-- ZVÝRAZNĚNÍ TAKTU PO SKOKU (Jan, listopad 2026: „když použiji funkci
             na skok na konkrétní takt, tak by se mohl daný takt nějak výrazně
             označit, aby uživatel takt hned viděl“). Plochý rámeček + jemné
             podbarvení přes takt, sám zmizí po 4 s; žádná animace ani glow. -->
        <g v-if="barJumpMark && barJumpMark.page === currentPage" class="bar-jump-mark" :transform="warpTransform(barJumpMark)">
          <rect
            :x="barJumpMark.x - 4" :y="barJumpMark.y - 20"
            :width="barJumpMark.w + 8" :height="barJumpMark.h + 26"
            rx="5"
            fill="rgba(11,107,255,0.10)"
            stroke="#0b6bff" stroke-width="3"
          />
        </g>

        <!-- Náhled dočíslování systému: čárkované čáry + čísla, kam padnou.
             Nic z toho ještě není uložené — uživatel to potvrdí nebo zruší. -->
        <g v-if="barFillPreview && barFillPreview.page === currentPage" class="barfill-preview" :transform="warpTransform(barFillPreview.items && barFillPreview.items[0])">
          <line v-for="(it, i) in barFillPreview.items" :key="'bl' + i"
                :x1="it.x" :y1="it.y1 != null ? it.y1 : it.y - 26" :x2="it.x" :y2="it.y2 != null ? it.y2 : it.y + 120"
                stroke="#0b6bff" stroke-width="2.5" stroke-dasharray="7 4" />
          <text v-for="(it, i) in barFillPreview.items" :key="'bt' + i"
                :x="it.x" :y="it.y" :font-size="barSize" text-anchor="start"
                fill="#0b6bff" font-family="system-ui, sans-serif" font-weight="600"
                class="barfill-num">{{ it.text }}</text>
        </g>

        <!-- Live preview bodů zvýrazňovače — kam uživatel klikl + náhled boxu -->
        <g v-if="tool === 'highlighter' && hlPoints.length" class="wedge-preview" :transform="warpTransform(hlPoints[0])">
          <path
            v-if="hlPreviewD"
            :d="hlPreviewD"
            :fill="annotColor" opacity="0.3" :stroke="annotColor" stroke-width="1.5" stroke-dasharray="4 3"
            class="hl-preview"
          />
          <circle
            v-for="(pt, i) in hlPoints" :key="'o'+i"
            :cx="pt.x" :cy="pt.y" r="9"
            fill="none" :stroke="annotColor" stroke-width="2.5"
          />
          <circle
            v-for="(pt, i) in hlPoints" :key="'f'+i"
            :cx="pt.x" :cy="pt.y" r="3.5"
            :fill="annotColor"
          />
        </g>

        <!-- Kolečko gumy — ukazuje, kam míříš a jaký rozsah guma promaže -->
        <circle
          v-if="tool === 'eraser' && activeItem && activeItem.points && activeItem.points.length"
          :cx="activeItem.points[activeItem.points.length - 1].x"
          :cy="activeItem.points[activeItem.points.length - 1].y"
          :r="Math.max(4, activeItem.width || 4) / 2"
          class="eraser-cursor"
        />

        <!-- ⚠️ VYBRANÝ INDEX (číslo taktu) v okně Číslování: nástroj „Výběr
             indexu“ dřív jen zobrazil lištu dole a v notách NEBYLO vidět,
             které číslo je vybrané (Jan, listopad 2026). Ploché modré
             podbarvení + rámeček kolem čísla, stejná modrá jako náhled
             dočíslování, aby to drželo jedno vizuální pravidlo. -->
        <g v-if="annotMode && barnumMode && editingAnnot && editingAnnot.barNum && selectedBox"
           class="barnum-selected" :transform="warpTransform(selectedBox)">
          <rect :x="selectedBox.x - 4" :y="selectedBox.y - 4"
                :width="selectedBox.w + 8" :height="selectedBox.h + 8"
                rx="5" fill="#0b6bff" opacity="0.16" />
          <rect :x="selectedBox.x - 4" :y="selectedBox.y - 4"
                :width="selectedBox.w + 8" :height="selectedBox.h + 8"
                rx="5" fill="none" stroke="#0b6bff" stroke-width="2" />
        </g>

        <!-- Označení vybraného prvku v režimu Upravit (ruka) — plochý čárkovaný rámeček.
             Podmínka drží i tool === 'edit' a annotMode: rámeček smí existovat JEN
             v nástroji Ruka a jen když je anotační režim zapnutý. I kdyby někde
             zůstal viset editingId, rámeček se nevykreslí. -->
        <g v-if="annotMode && tool === 'edit' && editingAnnot && (hlSelPath || selectedBox)" class="annot-selected" :transform="warpTransform(editingAnnot)">
          <!-- Zvýrazňovač: rám jde po JEHO hranách (i když je pás pootočený) -->
          <path v-if="hlSelPath" :d="hlSelPath"
                fill="none" stroke="var(--accent,#d8a657)" stroke-width="1.5"
                stroke-dasharray="6 4" />
          <rect v-else
            :x="selectedBox.x" :y="selectedBox.y"
            :width="selectedBox.w" :height="selectedBox.h"
            fill="none" stroke="var(--accent,#d8a657)" stroke-width="1.5"
            stroke-dasharray="6 4" rx="5"
          />
          <!-- Úchytky stran: tažením za kteroukoli z nich se hýbe JEN ta strana.
               Jsou kousek VNĚ pásu se stopkou, aby úzký pás zůstal chytitelný
               uprostřed (posun celého pásu) — viz hlEdgePoints. -->
          <template v-if="hlHandles.length">
            <g v-for="h in hlHandles" :key="'grip-' + h.key">
              <line :x1="h.sx" :y1="h.sy" :x2="h.x" :y2="h.y" class="hl-grip-line" />
              <rect :x="h.x - hlHandleSize / 2" :y="h.y - hlHandleSize / 2"
                    :width="hlHandleSize" :height="hlHandleSize" class="hl-grip" />
            </g>
            <g v-if="hlRotHandle">
              <line :x1="hlRotHandle.sx" :y1="hlRotHandle.sy"
                    :x2="hlRotHandle.x" :y2="hlRotHandle.y" class="hl-grip-line" />
              <circle :cx="hlRotHandle.x" :cy="hlRotHandle.y"
                      :r="hlHandleSize * 0.72" class="hl-grip" />
            </g>
          </template>
        </g>
        <!-- Aktuální anotační prvky — pro SKUTEČNÉ měření textu v prohlížeči.
             Je to potřeba proto, že rámeček kolem textu se musí trefit přesně:
             odhad šířky znaku a výšky písma se od skutečného vykreslení liší
             (Jan: „text teď není v rámečku vycentrovaný“). Změřeno u systému:
             skutečná výška písma 12 px vs odhad 12,24 px a skutečná šířka znaku
             0,553 em vs odhad 0,62 em → odchylka ~3,8 px. Měření je proto zdroj
             pravdy a odhad slouží jen jako záloha (první vykreslení po startu).
             `aria-hidden` + neviditelný styl, aby to nerušilo čtečku obrazovky. -->
        <text
          v-for="(it, i) in measurableTexts" :key="'m' + (it.id || i)"
          :id="it.id"
          ref="textProbeEls" class="text-measure" aria-hidden="true"
          x="0" y="0" text-anchor="start" fill="none"
          :font-size="it.size || 20" font-family="system-ui, sans-serif"
        >{{ it.text }}</text>
      </svg>

      <!-- Skoky (Da Capo / VIDE) umístěné PŘÍMO NA NOTÁCH.
           Uvnitř .stage → posouvají se a zoomují spolu s notami, takže tlačítko
           drží na místě, kam ho uživatel naklepal (třemi body). Souřadnice
           place {x,y,w,h} jsou ve stejné soustavě jako anotační vrstva. -->
      <!-- NÁHLED umístění: hned po naklepání tří bodů je vidět, kde a jak velké
           tlačítko bude. Dřív se ukázalo až po uložení skoku — uživatel tedy
           po "Umístění: hotovo" neviděl nic a nevěděl, co se stalo. -->
      <!-- DUCH TLAČÍTKA JEN NA SVÉ STRÁNCE (Jan, Dec 2026): „Když vložím
           tlačítko na startovní stránku, zůstane tam viset i když listuji na
           další stránky, abych umístil cíl.“ Náhled se proto kreslí jen na
           stránce, kam byl obdélník položen — jinak putuje přes celou skladbu. -->
      <div v-if="jumpPlace && jumpPlace.page === currentPage" class="jump-on-page" :class="{ 'edit-mode': (annotMode && tool === 'edit') || jumpSel }">
        <div class="jump-on-btn preview" :style="jumpBoxStyle({ place: jumpPlace, color: jumpColor })">
          {{ (jumpLabel || '').trim() || 'Skok' }}
        </div>
      </div>
      <div v-if="placerJumps.length" class="jump-on-page" :class="{ 'edit-mode': (annotMode && tool === 'edit') || jumpSel }">
        <button
          v-for="j in placerJumps"
          :key="j.id"
          class="jump-on-btn"
          :class="{ selected: jumpSel && jumpSel.id === j.id && jumpSel.part === 'btn' }"
          :style="jumpBoxStyle(j)"
          :data-jump-id="j.id"
          @click="goJump(j)"
          :title="'Skok na str. ' + withOffset(dispPage(j.toPage))"
        >{{ j.label }}</button>
      </div>
      <!-- CÍL SKOKU na této stránce (Jan, 18. 11. 2026: „na stránce, na kterou
           skáčeme, by to chtělo vložit značku na místo, kam chce uživatel
           konkrétně skočit“). Plochý čárkovaný rámeček v barvě skoku — je vidět
           i při ručním listování, takže uživatel nemusí skákat, aby našel, kde
           má začít. Po použití skoku se na 4 s rozsvítí plnou barvou. -->
      <div v-if="shownTargetMarks.length" class="jump-on-page">
        <div v-for="m in shownTargetMarks" :key="'tm-' + m.id" class="jump-target-mark"
             :class="{ preview: m.preview, selected: m.sel }" :style="jumpMarkStyle(m)" />
      </div>
      <div v-if="jumpFlashOnPage" class="jump-on-page">
        <div class="jump-target-mark flash" :style="jumpMarkStyle(jumpFlashOnPage)" />
      </div>
    </div>
    </div>
    </div>

    <!-- Ruční zadání čísla stránky (plovoucí modal, stejná logika jako u skoku na skladbu) -->
    <div v-if="pageGoOpen" class="page-go-backdrop" @click.self="closePageGo">
      <div class="page-go">
        <span class="pg-label">Přejít na stránku</span>
        <div class="pg-row">
          <input
            ref="pageGoInputEl"
            v-model="pageGoValue"
            class="pg-input"
            type="text"
            inputmode="numeric"
            pattern="[0-9]*"
            @keydown.enter="goToTypedPage"
            @keydown.esc="closePageGo"
          />
          <span class="pg-total">/ {{ withOffset(totalPages) }}</span>
          <button class="pg-btn primary" @click="goToTypedPage">Přejít</button>
          <button class="pg-btn" @click="closePageGo">Zavřít</button>
        </div>
        <!-- Posun číslování: noty často začínají až 7. stranou nebo jsou proti
             jinému vydání posunuté. Tady se jen řekne, jaké číslo má první
             stránka PDF — číslování se srovná, noty se nemění. -->
        <div class="pg-offset">
          <span class="pg-offset-label">První stránka má číslo</span>
          <input
            v-model="firstPageValue"
            class="pg-offset-input"
            type="text"
            inputmode="numeric"
            pattern="-?[0-9]*"
            placeholder="např. 7"
            @keydown.enter="applyFirstPage"
          />
          <button class="pg-btn" @click="applyFirstPage">Nastavit</button>
        </div>
        <div class="pg-hint">
          Číslování je posunuté o {{ pagesOffset > 0 ? '+' : '' }}{{ pagesOffset }}
          (1. stránka PDF = {{ 1 + pagesOffset }}.).
        </div>
        <!-- SKOKY V ČÍSLOVÁNÍ — noty, kde jsou vynechané stránky sólistů, mají
             v číslech díry. Na libovolné stránce se prostě řekne, jaké číslo
             na papíře MÁ, a od té stránky dál se počítadlo posune. Skok drží,
             dokud se nezruší, a ukládá se na skladbu (putuje do zálohy). -->
        <div class="pg-offset">
          <span class="pg-offset-label">Tato stránka má číslo</span>
          <input
            v-model="thisPageValue"
            class="pg-offset-input"
            type="text"
            inputmode="numeric"
            pattern="[0-9]*"
            placeholder="např. 9"
            @keydown.enter="applyNumberHere"
          />
          <button class="pg-btn" @click="applyNumberHere">Nastavit odsud</button>
        </div>
        <div v-if="numberJumpsSorted.length" class="pg-jumps">
          <div class="jp-subtitle">Skoky v číslování</div>
          <div v-for="j in numberJumpsSorted" :key="j.page" class="jp-item">
            <span class="jp-item-label">od str. {{ withOffset(jumpSlot(j)) }} dál</span>
            <span class="jp-item-pages">skok {{ j.delta > 0 ? '+' : '' }}{{ j.delta }}</span>
            <button class="jp-btn" @click="removeNumberJump(j.page)" title="Zrušit tento skok">Zrušit</button>
          </div>
        </div>
        <div v-if="hiddenPages.length" class="pg-hint">Stránky {{ hiddenLabel }} jsou odebrané — čísluje se {{ withOffset(totalPages) }} zobrazenými z {{ withOffset(rawPageCount) }} původních.</div>
      </div>
    </div>

    <!-- Loading overlay při prvním načtení / přechodu mezi skladbami -->
    <div v-if="loading" class="viewer-loading">
      <div class="spinner" />
      <div class="loading-text">Načítám noty…</div>
    </div>

    <!-- Hláška o uložení výchozího zobrazení. Tlačítko se sice vybarví, ale to
         znamená jen „pro tuhle stránku/skladbu je něco uložené" — po dalším
         stisknutí z vybarvení nepoznáš, že se uložil NOVÝ stav. Proto se po
         každém skutečném zápisu do DB ukáže tahle krátká zpráva. -->
    <div v-if="toast" class="viewer-toast">{{ toast }}</div>

    <!-- Referenční mřížka pro srovnání horizontální rovnosti not. Patří VÝHRADNĚ
         k rotaci (Jan: „Mřížka pro porovnání horizontální rovnosti se zobrazí jen
         u rotace. U zoomu ne.") — u zoomu a posunu by jen překážela. -->
    <div v-if="rotPanelOpen" class="rot-grid" aria-hidden="true" />

    <div v-if="edgeJumps.length" class="jump-strip">
      <button v-for="j in edgeJumps" :key="j.id" class="jump-btn" :style="jumpStripStyle(j)" @click="goJump(j)" :title="'Skok na str. ' + withOffset(dispPage(j.toPage))">{{ j.label }}</button>
    </div>

    <!-- Nápověda při umisťování — malá lišta, aby nezakrývala noty, na které se klepá -->
    <div v-if="jumpPlaceMode" class="jp-place-hint">
      <span>{{ jumpPlaceHint }}</span>
      <span class="jp-place-count">str. {{ withOffset(dispPage(currentPage)) }}</span>
    </div>
    <!-- Nápověda při označování CÍLE skoku (kam po skoku začít hrát) -->
    <div v-if="jumpTargetMode" class="jp-place-hint">
      <span>Ťukni na místo, kde máš po skoku začít{{ jumpEnd !== null ? ' (cíl je str. ' + withOffset(dispPage(jumpEnd)) + ')' : '' }}</span>
      <button class="jp-btn" @click="jumpTargetMode = false">Zrušit</button>
    </div>
    <!-- Prvek skoku označený z okna Skoky — dá se táhnout po notách -->
    <div v-if="jumpSel && !jumpPlaceMode && !jumpTargetMode" class="jp-place-hint">
      <span>{{ jumpSel.part === 'btn' ? 'Tlačítko skoku' : 'Značka cíle' }} — tažením přesuň, vzhled měň v okně Skoky</span>
      <button class="jp-btn" @click="jumpSel = null">Hotovo</button>
    </div>

    <!-- Panel pro vytváření skoku (při umisťování se schová — jinak zakrývá noty) -->
    <!-- ZNAČKY — skoky na písmena/čísla záchytných bodů (Jan, listopad 2026).
         Ruční indexace: ťuknu na místo v notách a opíšu, co tam stojí. Skoky
         platí v rozsahu AKTUÁLNÍ ZÁLOŽKY; bez záložek v celém díle. -->
    <div v-if="mkPanelOpen" class="jump-panel marks-panel" data-panel="marks" :style="panelStyle('marks')">
      <button class="panel-grip" title="Tažením přesuň panel, klepnutím zpět na výchozí místo"
              @pointerdown="panelDragStart($event, 'marks')" @pointermove="panelDragMove"
              @pointerup="panelDragEnd" @pointercancel="panelDragEnd"
              @touchstart.stop.prevent="noopTouch" @touchmove.stop.prevent="noopTouch"
              @touchend.stop="noopTouch" @touchcancel.stop="noopTouch">⠿</button>

      <div class="jp-title">Značky</div>
      <div class="jp-row">
        <button class="jp-btn primary" @click="startMarkPick" :class="{ on: mkPickMode }">
          {{ mkPickMode ? 'Ťukni na značku v notách…' : 'Přidat značku' }}
        </button>
        <button v-if="mkPickMode" class="jp-btn" @click="cancelMarkPick" title="Zrušit vkládání">✕</button>
      </div>
      <div v-if="mkInsertAt" class="jp-row marks-new">
        <input ref="mkInputEl" v-model="mkLabel" class="jp-input"
               placeholder="Co je v notách? (A, B, 7…)"
               @keydown.enter="saveMark" @keydown.esc="cancelMarkInsert" />
        <button class="jp-btn primary" @click="saveMark">Uložit</button>
        <button class="jp-btn" @click="cancelMarkInsert">Zrušit</button>
      </div>
      <div class="jp-row">
        <input v-model="mkJumpValue" class="jp-input" placeholder="Skok na značku (A, B, 12…)"
               @keydown.enter="goToTypedMark" />
        <button class="jp-btn primary" @click="goToTypedMark">Jdi</button>
      </div>
      <div class="jp-row">
        <span class="jp-lbl">Velikost</span>
        <button v-for="s in MARK_SIZES" :key="s.k" class="jp-btn sm" :class="{ on: mkSize === s.k }"
                @click="setMarkSize(s.k)" :title="'Velikost písma značek ' + s.t">{{ s.t }}</button>
      </div>
      <div class="jp-row">
        <button class="jp-btn" :class="{ on: mkVisible }" @click="toggleMarkVisible"
                title="Značky v notách: jako text, nebo jen neviditelný index pro skok">
          {{ mkVisible ? 'V notách: zobrazené' : 'V notách: jen index' }}
        </button>
      </div>
      <div class="jp-hint">{{ mkScopeHint }}</div>
      <!-- Seznam značek — STEJNÝ design i ovládání jako seznam záložek
           (Jan, Nov 2026): táhlo pro pořadí, tužka pro přejmenování na řádku,
           koš pro smazání. Řazení tažením se ukládá (mkOrder u anotací), do té
           doby platí výchozí pořadí: čísla číselně, pak písmena abecedně. -->
      <div v-if="marksOrdered.length" class="jp-list">
        <!-- Značky jsou vizuálně rozdělené podle ZÁLOŽEK (Jan, 20. 11. 2026).
             Nadpis skupiny je statický text záložky — needituje se tu, záložky
             se spravují ve svém panelu; mění se jen značky pod ním. -->
        <template v-for="g in mkGroupsView" :key="g.key">
          <div v-if="g.title" class="jp-subtitle mk-group-title">{{ g.title }}</div>
          <div class="mk-group">
          <template v-for="row in g.rows" :key="row.k">
            <div v-if="row.gap" class="jp-gap" :style="{ height: mkRowH + 'px' }" />
            <div v-else class="jp-item" :data-mk-id="row.m.id" :class="{ dragging: mkDragId === row.m.id }">
              <button
                class="jp-drag"
                title="Přetáhnout pro změnu pořadí"
                @pointerdown="mkDragStart($event, row.m)"
                @touchstart.stop.prevent="mkNoop"
                @touchmove.stop.prevent="mkNoop"
                @touchend.stop="mkNoop"
                @touchcancel.stop="mkNoop"
              >
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 9h16"/><path d="M4 15h16"/></svg>
              </button>

              <!-- Režim úpravy: název značky se mění PŘÍMO na řádku (jako záložky).
                   Enter/Blur uloží, Escape zavře bez uložení. -->
              <template v-if="mkEditingId === row.m.id">
                <span class="jp-item-label dim">str. {{ withOffset(dispPage(row.m.page)) }}</span>
                <input
                  :ref="setMkEditInput"
                  v-model="mkEditText"
                  class="jp-input jp-input-edit"
                  placeholder="Co je v notách? (A, B, 7…)"
                  @keyup.enter="commitMarkEdit"
                  @keyup.esc="cancelMarkEdit"
                  @blur="commitMarkEdit"
                  @touchstart.stop
                  @touchmove.stop
                  @touchend.stop
                />
                <span class="jp-actions">
                  <button class="jp-icon" @mousedown.prevent @click="commitMarkEdit" title="Uložit">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>
                  </button>
                  <button class="jp-icon del" @mousedown.prevent @click="cancelMarkEdit" title="Zrušit">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18"/><path d="M6 6l12 12"/></svg>
                  </button>
                </span>
              </template>
              <template v-else>
                <button class="jp-item-label mk-label" @click="goMark(row.m)" :title="'Skoč na značku ' + row.m.text">
                  <span class="marks-text">{{ row.m.text }}</span>
                  <span class="jp-item-pages">str. {{ withOffset(dispPage(row.m.page)) }}</span>
                </button>
                <span class="jp-actions">
                  <button class="jp-icon" @click="startMarkEdit(row.m)" title="Přejmenovat">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 3a2.8 2.8 0 0 1 4 4L7.5 20.5 2 22l1.5-5.5z"/></svg>
                  </button>
                  <button class="jp-icon del" @click="deleteMark(row.m)" title="Smazat">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/></svg>
                  </button>
                </span>
              </template>
            </div>
          </template>
          </div>
        </template>
      </div>
      <div v-else class="jp-hint">
        Zatím žádné značky — přidej je tlačítkem „Přidat značku“.
      </div>
      <button class="jp-close" @click="closeMarks">Zavřít</button>
    </div>

    <div v-if="jumpMode && !jumpPlaceMode && !jumpTargetMode" class="jump-panel" data-panel="jump" :style="panelStyle('jump')">
      <button class="panel-grip" title="Tažením přesuň panel, klepnutím zpět na výchozí místo"
              @pointerdown="panelDragStart($event, 'jump')" @pointermove="panelDragMove"
              @pointerup="panelDragEnd" @pointercancel="panelDragEnd"
              @touchstart.stop.prevent="noopTouch" @touchmove.stop.prevent="noopTouch"
              @touchend.stop="noopTouch" @touchcancel.stop="noopTouch">⠿</button>

      <div class="jp-title">{{ jumpEditId ? 'Úprava skoku' : 'Nový skok' }}</div>
      <div class="jp-row">
        <button class="jp-btn" @click="setJumpStart" :class="{ on: jumpStart !== null }">
          {{ jumpStart === null ? 'Start' : 'Start: str. ' + withOffset(dispPage(jumpStart)) }}
        </button>
        <button class="jp-btn" @click="setJumpEnd" :disabled="jumpStart === null" :class="{ on: jumpEnd !== null }">
          {{ jumpEnd === null ? 'Konec' : 'Konec: str. ' + withOffset(dispPage(jumpEnd)) }}
        </button>
      </div>
      <div class="jp-row">
        <input v-model="jumpLabel" class="jp-input" placeholder="Text tlačítka (např. Da Capo)" />
      </div>
      <!-- VZHLED: barva a velikost tlačítka (Jan, 18. 11. 2026). Každý skok si
           nese vlastní — VIDE a Da Capo se pak poznají na první pohled. -->
      <div class="jp-row jp-swatches" data-cfg="btn-color">
        <span class="jp-lbl">Barva</span>
        <button v-for="c in JUMP_COLORS" :key="c" class="jp-sw" :class="{ on: jumpColor === c }"
                :style="{ background: c, borderColor: c }" @click="jumpColor = c"
                :title="'Barva tlačítka'"></button>
      </div>
      <div class="jp-row">
        <span class="jp-lbl">Velikost</span>
        <button v-for="s in JUMP_SIZES" :key="s.k" class="jp-btn sm" :class="{ on: jumpSize === s.k }"
                @click="jumpSize = s.k">{{ s.t }}</button>
      </div>
      <!-- Umístění tlačítka přímo na noty — tři body jako u zvýrazňovače.
           Uživatel často potřebuje tlačítko tam, kde mu končí noty, ne na okraji displeje. -->
      <div class="jp-row">
        <button class="jp-btn" @click="startJumpPlace" :class="{ on: jumpPlaceMode }">
          {{ jumpPlaceMode ? 'Umísťuji… (táhni obdélník)' : (jumpPlace ? 'Tlačítko: umístěno' : 'Umístit tlačítko na noty') }}
        </button>
        <button v-if="jumpPlace" class="jp-btn" @click="jumpPlace = null" title="Zrušit umístění">✕</button>
      </div>
      <div v-if="jumpPlaceMode" class="jp-hint">{{ jumpPlaceHint }}</div>
      <!-- CÍL: kde přesně na cílové stránce začít hrát. Značka je NEPOVINNÁ —
           bez ní skok jen otevře cílovou stránku. Když je na cílové stránce
           umístěná, po skoku se rozsvítí. -->
      <div class="jp-row">
        <button class="jp-btn" @click="startJumpTarget" :class="{ on: jumpTargetMode }">
          {{ jumpToMark ? 'Cíl: str. ' + withOffset(dispPage(jumpToMark.page)) : 'Označit cíl na stránce' }}
        </button>
        <button v-if="jumpToMark" class="jp-btn" @click="jumpToMark = null" title="Zrušit cíl">✕</button>
      </div>
      <!-- VZHLED ZNAČKY CÍLE: velikost, tvar, barva, tloušťka, výplň.
           Ukládá se u každého skoku zvlášť. -->
      <div v-if="jumpToMark" class="jp-mark-cfg">
        <div class="jp-row">
          <span class="jp-lbl">Velikost</span>
          <button v-for="s in JUMP_MARK_SIZES" :key="'ms' + s.k" class="jp-btn sm"
                  :class="{ on: jumpMarkW === s.w && jumpMarkH === s.h }"
                  @click="setJumpMarkSize(s)">{{ s.t }}</button>
        </div>
        <div class="jp-row">
          <span class="jp-lbl">Šířka</span>
          <input type="range" class="jp-range" min="24" max="260" step="2" v-model.number="jumpMarkW" />
        </div>
        <div class="jp-row">
          <span class="jp-lbl">Výška</span>
          <input type="range" class="jp-range" min="12" max="180" step="2" v-model.number="jumpMarkH" />
        </div>
        <div class="jp-row jp-swatches">
          <span class="jp-lbl">Tvar</span>
          <button v-for="s in JUMP_MARK_SHAPES" :key="'msh' + s.k" class="jp-btn sm"
                  :class="{ on: jumpMarkShape === s.k }" @click="jumpMarkShape = s.k">{{ s.t }}</button>
        </div>
        <div class="jp-row jp-swatches" data-cfg="mark-color">
          <span class="jp-lbl">Barva</span>
          <button class="jp-sw mark-sw same" :class="{ on: !jumpMarkColor }" :style="{ borderColor: jumpColor }"
                  @click="jumpMarkColor = ''" title="Stejná jako tlačítko">=</button>
          <button v-for="c in JUMP_COLORS" :key="'mc' + c" class="jp-sw mark-sw"
                  :class="{ on: jumpMarkColor === c }" :style="{ background: c, borderColor: c }"
                  @click="jumpMarkColor = c" title="Barva značky cíle"></button>
        </div>
        <div class="jp-row jp-swatches">
          <span class="jp-lbl">Tloušťka</span>
          <button v-for="b in [1, 2, 3, 4]" :key="'mb' + b" class="jp-btn sm"
                  :class="{ on: jumpMarkBorder === b }" @click="jumpMarkBorder = b">{{ b }}</button>
          <button class="jp-btn sm" :class="{ on: jumpMarkFill }" @click="jumpMarkFill = !jumpMarkFill"
                  :title="'Výplň značky barvou'">{{ jumpMarkFill ? 'Výplň' : 'Bez výplně' }}</button>
        </div>
      </div>
      <div v-if="!jumpToMark" class="jp-hint">
        Bez značky skok jen otevře cílovou stránku.
      </div>
      <div class="jp-row">
        <span class="jp-item-pages">Str. {{ withOffset(dispPage(currentPage)) }}</span>
        <button class="jp-btn primary" @click="saveJump" :disabled="jumpStart === null || jumpEnd === null">
          {{ jumpEditId ? 'Uložit změny' : 'Uložit skok' }}
        </button>
      </div>
      <button v-if="jumpEditId" class="jp-close" @click="resetJumpDraft">Zrušit úpravu</button>
      <div v-if="jumps.length" class="jp-list">
        <div class="jp-subtitle">Existující skoky</div>
        <!-- Každý skok má pod sebou SVÉ prvky jako samostatné objekty:
             tlačítko a značku cíle. Klepnutí = skoč tam a označ prvek. -->
        <div v-for="j in jumps" :key="j.id" class="jp-jump-card" :class="{ editing: jumpEditId === j.id }">
          <div class="jp-item">
            <span class="jp-dot" :style="{ background: j.color || JUMP_COLORS[0] }" />
            <span class="jp-item-label">{{ j.label }}</span>
            <span class="jp-item-pages">str. {{ withOffset(dispPage(j.fromPage)) }} → {{ withOffset(dispPage(j.toPage)) }}</span>
            <button class="jp-del" @click="editJump(j)" title="Upravit skok (text, barvu, velikost, cíl)">✎</button>
            <button class="jp-del" @click="deleteJump(j)" title="Smazat skok">🗑</button>
          </div>
          <div class="jp-parts">
            <button class="jp-part"
                    :class="{ on: jumpSel && jumpSel.id === j.id && jumpSel.part === 'btn' }"
                    @click="selectJumpPart(j, 'btn')"
                    :title="j.place ? 'Skočit na tlačítko a označit ho' : 'Tlačítko je zatím na okraji displeje — klepnutím ho umístíš na noty'">
              <span class="jp-part-ic">▭</span>
              <span class="jp-part-name">Tlačítko</span>
              <span class="jp-part-where">{{ j.place ? 'str. ' + withOffset(dispPage(j.place.page != null ? j.place.page : j.fromPage)) : 'na okraji displeje' }}</span>
            </button>
            <button class="jp-part"
                    :class="{ on: jumpSel && jumpSel.id === j.id && jumpSel.part === 'mark' }"
                    @click="selectJumpPart(j, 'mark')"
                    :title="j.toMark ? 'Skočit na značku cíle a označit ji' : 'Značka cíle není — klepnutím ji umístíš'">
              <span class="jp-part-ic">◎</span>
              <span class="jp-part-name">Značka cíle</span>
              <span class="jp-part-where">{{ j.toMark ? 'str. ' + withOffset(dispPage(j.toMark.page)) : 'není' }}</span>
            </button>
          </div>
        </div>
      </div>
      <button class="jp-close" @click="toggleJumpMode">Zavřít</button>
    </div>

    <!-- Panel pro vytváření záložky. ÚPRAVA existující záložky se děje PŘÍMO
         na jejím řádku v seznamu níže (Jan, Oct 2026): plnit při úpravě pole
         „Nová záložka“ nahoře bylo zavádějící — nebylo jasné, kterou záložku
         uživatel vlastně mění. Horní pole slouží VÝHRADNĚ k vytvoření nové. -->
    <div v-if="bookmarkMode" class="jump-panel" data-panel="bookmark" :style="panelStyle('bookmark')">
      <button class="panel-grip" title="Tažením přesuň panel, klepnutím zpět na výchozí místo"
              @pointerdown="panelDragStart($event, 'bookmark')" @pointermove="panelDragMove"
              @pointerup="panelDragEnd" @pointercancel="panelDragEnd"
              @touchstart.stop.prevent="noopTouch" @touchmove.stop.prevent="noopTouch"
              @touchend.stop="noopTouch" @touchcancel.stop="noopTouch">⠿</button>

      <div class="jp-title">Nová záložka</div>
      <div class="jp-row">
        <span class="jp-cur">Stránka {{ withOffset(dispPage(currentPage)) }}</span>
      </div>
      <div class="jp-row">
        <input v-model="bookmarkLabel" class="jp-input" placeholder="Text záložky (např. Coda)" />
        <button class="jp-btn primary" @click="saveBookmark">Přidat</button>
      </div>

      <!-- Seznam existujících záložek (editace + řazení + smazání) -->
      <div v-if="bookmarks.length" class="jp-list">
        <div class="jp-subtitle">Záložky</div>
        <!-- Řazení tažením (Jan, Nov 2026): seznam se během tažení NEPŘEROVNÁVÁ
             v datech — tažený řádek se z něj vyjme a na cílové místo se vloží
             jen prázdný „slot“ (dashed). Skutečné pořadí se zapíše jednou při
             puštění, takže položka nikdy „nedojede jinam“, než kde stál duch. -->
        <template v-for="row in bmRowsView" :key="row.k">
          <div v-if="row.gap" class="jp-gap" :style="{ height: bmRowH + 'px' }" />
          <div v-else class="jp-item" :class="{ dragging: bmDragId === row.b.id }">
            <button
              class="jp-drag"
              title="Přetáhnout pro změnu pořadí"
              @pointerdown="bmDragStart($event, row.b)"
              @touchstart.stop.prevent="bmNoop"
              @touchmove.stop.prevent="bmNoop"
              @touchend.stop="bmNoop"
              @touchcancel.stop="bmNoop"
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 9h16"/><path d="M4 15h16"/></svg>
            </button>

            <!-- Režim úpravy: název I STRÁNKA se mění PŘÍMO tady na řádku
                 (Jan, Oct 2026 název; prosinec 2026 stránka — dřív se musela
                 záložka s chybnou stránkou smazat a udělat znovu).
                 Enter/Blur uloží, Escape zavře bez uložení. -->
            <template v-if="bookmarkEditingId === row.b.id">
              <input
                :ref="setBmEditInput"
                v-model="bmEditPage"
                class="jp-input bm-page-input"
                inputmode="numeric"
                placeholder="Str."
                title="Číslo stránky záložky"
                @pointerdown="bmEditFieldDown"
                @keyup.enter="commitBookmarkEdit"
                @keyup.esc="cancelBookmarkEdit"
                @blur="commitBookmarkEdit"
                @touchstart.stop
                @touchmove.stop
                @touchend.stop
              />
              <input
                v-model="bmEditLabel"
                class="jp-input jp-input-edit"
                placeholder="Text záložky"
                @pointerdown="bmEditFieldDown"
                @keyup.enter="commitBookmarkEdit"
                @keyup.esc="cancelBookmarkEdit"
                @blur="commitBookmarkEdit"
                @touchstart.stop
                @touchmove.stop
                @touchend.stop
              />
              <span class="jp-actions">
                <!-- mousedown.prevent: tlačítko si nesmí vzít fokus, jinak by
                     input vyhodil blur a uložil rozepsaný text dřív, než se
                     stihne vyhodnotit klik (✓ uloží, ✕ zahodí). -->
                <button class="jp-icon" @mousedown.prevent @click="commitBookmarkEdit" title="Uložit">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>
                </button>
                <button class="jp-icon del" @mousedown.prevent @click="cancelBookmarkEdit" title="Zrušit">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18"/><path d="M6 6l12 12"/></svg>
                </button>
              </span>
            </template>
            <template v-else>
              <span class="jp-item-label" :class="{ dim: !row.b.label }">str. {{ withOffset(dispPage(row.b.page)) }}<template v-if="row.b.label"> · {{ row.b.label }}</template></span>
              <span class="jp-actions">
                <button class="jp-icon" @click="startBookmarkEdit(row.b)" title="Přejmenovat">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 3a2.8 2.8 0 0 1 4 4L7.5 20.5 2 22l1.5-5.5z"/></svg>
                </button>
                <button class="jp-icon del" @click="deleteBookmark(row.b)" title="Smazat">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/></svg>
                </button>
              </span>
            </template>
          </div>
        </template>
      </div>

      <button class="jp-close" @click="closeBookmarkPanel">Zavřít</button>
    </div>

    <!-- Záložky — lišta u spodní hrany; chová se STEJNĚ jako horní lišta:
         tap na střed not ji schová i ukáže (Jan: „jak se schová/zobrazí hlavní
         lišta, tak stejně i spodní lišta se záložkami“). -->
    <!-- SPODNÍ LIŠTA: ZÁLOŽKY ↔ ZNAČKY v jednom pruhu (Jan, 27. 11. 2026).
         Značky byly jen v panelu („příliš hluboko na přesun po score“), proto
         má lišta vlevo přepínač a obě sady se v ní kreslí STEJNĚ: odznak
         s číslem stránky + text, klepnutí = skok. Skrytá, když se upravuje
         vybraný prvek (edit-bar by s ní splýval). -->
    <div v-if="stripVisible" class="bottom-strip">
      <div v-if="stripHasSwitch" class="strip-switch">
        <!-- Ikony STEJNÉ jako na horní liště: 🔖 = záložky, A = značky — ale
             kreslené jako SVG, protože emoji 🔖 se v některých prohlížečích
             vykreslí jako prázdný rámeček (naměřeno v Chromu v náhledu). -->
        <button class="strip-switch-btn" :class="{ on: stripMode === 'bm' }"
                @click="setStripMode('bm')" title="Lišta: záložky">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor"
               stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M6 3h12a1 1 0 0 1 1 1v17l-7-4.2L5 21V4a1 1 0 0 1 1-1z"/>
          </svg>
        </button>
        <button class="strip-switch-btn" :class="{ on: stripMode === 'mk' }"
                @click="setStripMode('mk')" title="Lišta: značky (A, B, 7…)">A</button>
      </div>
      <div class="bookmark-strip" ref="bmStripEl"
           @scroll.passive="bmStripOnScroll">
        <template v-if="stripMode === 'mk'">
          <!-- Značky jsou POD ZÁLOŽKAMI (Jan, 27. 11. 2026): v liště proto
               nejsou jako jeden dlouhý seznam, ale jako rozbalovací tlačítka
               s názvem záložky. Otevřená je VŽDY JEN TA, ve které právě stojíš
               — ostatní jsou sbalené. Klepnutí na název záložky skočí na její
               začátek, čímž se i otevře (jeden princip: aktivní = aktuální). -->
          <template v-if="mkStripGroups">
            <template v-for="g in mkStripGroups" :key="g.key">
              <button class="strip-group" :class="{ on: g.key === mkStripOpenKey }"
                      @click="goStripGroup(g)"
                      :title="g.key === mkStripOpenKey
                        ? 'Zavřít tuto záložku — ostatní se tím v liště uvolní'
                        : 'Záložka ' + g.title + ' — klepnutím skočíš na její začátek a rozbalíš značky'">
                <span class="strip-group-caret">{{ g.key === mkStripOpenKey ? '▾' : '▸' }}</span>
                <span class="strip-group-name">{{ g.title }}</span>
                <span class="strip-group-n">{{ g.marks.length }}</span>
              </button>
              <template v-if="g.key === mkStripOpenKey">
                <button
                  v-for="m in g.marks"
                  :key="m.id"
                  class="bookmark-btn"
                  :class="{ on: m.id === mkActiveId }"
                  :aria-current="m.id === mkActiveId ? 'true' : undefined"
                  @click="goMark(m)"
                  :title="'Značka ' + m.text + ' na str. ' + withOffset(dispPage(m.page))"
                >
                  <span class="bk-num">{{ withOffset(dispPage(m.page)) }}</span>
                  <span class="bk-label">{{ m.text }}</span>
                </button>
              </template>
            </template>
          </template>
          <template v-else>
            <button
              v-for="m in marksOrdered"
              :key="m.id"
              class="bookmark-btn"
              :class="{ on: m.id === mkActiveId }"
              :aria-current="m.id === mkActiveId ? 'true' : undefined"
              @click="goMark(m)"
              :title="'Značka ' + m.text + ' na str. ' + withOffset(dispPage(m.page))"
            >
              <span class="bk-num">{{ withOffset(dispPage(m.page)) }}</span>
              <span class="bk-label">{{ m.text }}</span>
            </button>
          </template>
        </template>
        <template v-else>
          <button
            v-for="b in bookmarks"
            :key="b.id"
            class="bookmark-btn"
            :class="{ on: b.id === bmActiveId, circle: !b.label }"
            :aria-current="b.id === bmActiveId ? 'true' : undefined"
            @click="goBookmark(b)"
            :title="'Záložka na str. ' + bookmarkPageNo(b)"
          >
            <span class="bk-num">{{ bookmarkPageNo(b) }}</span>
            <span v-if="b.label" class="bk-label">{{ b.label }}</span>
          </button>
        </template>
      </div>
    </div>

    <!-- Slider stránek s miniaturami.
         POZOR: pás se vykresluje VIRTUÁLNĚ — v DOM jsou jen prvky okolo
         aktuální stránky (viz visibleThumbs). Dřív tu byl prvek pro KAŽDOU
         stránku a `thumbs` (reaktivní Mapa) se četla přes thumbs.get(i-1)
         v každém z nich, takže každá dorazivší miniatura přerenderovala celý
         pás stovek prvků → při rychlém tažení sliderem se appka zhroutila. -->
    <div v-if="sliderOpen" class="slider-panel">
      <div class="thumb-strip" ref="thumbStripEl">
        <div class="thumb-spacer" :style="{ width: thumbPadLeft + 'px' }" aria-hidden="true" />
        <button
          v-for="i in visibleThumbs"
          :key="i.slot"
          class="thumb-item"
          :class="{ on: i.slot === pageSlider }"
          :data-idx="i.slot"
          @click="gotoPage(i.idx)"
          :title="'Stránka ' + withOffset(i.slot + 1)"
        >
          <img v-if="i.src" :src="i.src" :alt="'Stránka ' + withOffset(i.slot + 1)" />
          <div v-else class="thumb-loading">…</div>
          <span class="thumb-num">{{ withOffset(i.slot + 1) }}</span>
          <!-- Odebrání stránky přímo z pásu miniatur (Jan chce odebrat
               KONKRÉTNÍ stránky, ne jen tu, na které právě stojí). -->
          <button class="thumb-x" @click.stop="removePage(i.idx)" title="Odebrat tuto stránku">✕</button>
        </button>
        <div class="thumb-spacer" :style="{ width: thumbPadRight + 'px' }" aria-hidden="true" />
      </div>
      <input
        type="range"
        class="slider"
        min="0"
        :max="Math.max(0, totalPages - 1)"
        step="1"
        :value="pageSlider"
        @input="onSliderInput($event)"
      />
    </div>

    <!-- ČÍSLA TAKTŮ — SAMOSTATNÉ malé okno (Jan, Nov 2026): „Okno, ve kterém si
         volím číslo taktu a velikost kroku musí být separované, malé a nesmí
         zavazet.“ Velký anotační panel je vysoký a při počítání taktů v systému
         ho uživatel musel pořád schovávat/posouvat — a s ním zmizelo i číslo
         a krok. Tenhle panel drží JEN číslování, je úzký, dá se odtáhnout
         a zmizí s přepnutím nástroje. -->
    <!-- PŘI NÁHLEDU CELÉ STRÁNKY se okno SMRSKNE na potvrzení (Jan, listopad 2026):
         náhled se kreslí do not, takže panel s počítadlem, krokem a lupou jen
         překáží — zůstanou Vidět JEN „Vložit“ a „Zrušit“ (plus jeden řádek
         souhrnu, ať je vidět, co se potvrzuje). Po Vložení/Zrušení se okno
         vrátí samo, protože `barFillPreview` se vyprázdní. Skrývá se přes CSS
         (ne `v-if`), aby pole „Další“/„Krok“ zůstala v DOM pro `syncBarFieldsFromDom`. -->
    <div v-if="annotMode && barnumMode && !jumpPlaceMode && !jumpTargetMode && (tool === 'barnumber' || tool === 'barpick')"
         class="barnum-panel"
         :class="{ 'preview-only': barFillPreview && barFillPreview.pageMode }"
         data-panel="barnum" :style="panelStyle('barnum')">
      <div class="bn-head">
        <span class="bn-title">{{ tool === 'barpick' ? 'Lupa na čísla' : 'Čísla taktů' }}</span>
        <!-- Zavřít číslování = zpět do čtení a ZPĚT HORNÍ LIŠTA (v číslování je
             schovaná, aby nepřekrývala horní takty) — Jan, Nov 2026. -->
        <button class="bn-close" @click="toggleBarnum" title="Zavřít číslování a vrátit horní lištu">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor"
               stroke-width="2.6" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>
        </button>
        <!-- LUPA: klepnutím na vytištěné číslo v PDF z něj udělá skrytý index
             pro skok na takt (u not s textovou vrstvou). -->
        <button class="bn-fill" :class="{ on: barFillArmed }" @click="armBarFill"
                title="Dočíslovat systém — klepni do systému, doplním zbytek taktů podle taktových čar (počet se ověří proti Kroku)">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor"
               stroke-width="2.2" stroke-linecap="round"><path d="M4 5v14M10 5v14M16 5v14M21 5v14"/><path d="M6 12h3M12 12h3"/></svg>
        </button>
        <button class="bn-pick" :class="{ on: tool === 'barpick' }" @click="toggleBarPick"
                :title="tool === 'barpick'
                  ? 'Lupa je zapnutá — klepni na vytištěné číslo taktu (vypneš ji znovu tady)'
                  : 'Lupa: klepni na vytištěné číslo taktu — najde ho a udělá skrytý index pro skok'">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor"
               stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="11" cy="11" r="7"/><path d="M16.5 16.5L21 21"/>
          </svg>
        </button>
        <button class="bn-pick" :class="{ on: barSelArmed }" @click="toggleBarSelect"
                :title="barSelArmed
                  ? 'Výběr indexu je zapnutý — klepni na číslo taktu, ukáže se lišta se Smazat (vypneš tady)'
                  : 'Vybrat index: klepni na existující číslo taktu a smaž/přepiš ho (bez přepínání do Anotací)'">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor"
               stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M6 3v12"/><circle cx="6" cy="17" r="2.4"/>
            <path d="M11 5h9M11 10h9M11 15h6"/>
          </svg>
        </button>
        <button class="panel-grip" title="Tažením přesuň panel, klepnutím zpět na výchozí místo"
                @pointerdown="panelDragStart($event, 'barnum')" @pointermove="panelDragMove"
                @pointerup="panelDragEnd" @pointercancel="panelDragEnd"
                @touchstart.stop.prevent="noopTouch" @touchmove.stop.prevent="noopTouch"
                @touchend.stop="noopTouch" @touchcancel.stop="noopTouch">⠿</button>
      </div>
      <!-- VKLÁDAT (Jan, listopad 2026): dřív se číslo vložilo KAPLÝM dotykem do
           not, kdykoli bylo tohle okno otevřené — „uživatel omylem vkládá indexy
           do not, aniž by o tom věděl“. Teď vkládá JEN tenhle přepínač: okno
           samo noty nechá na pokoji, dokud ho uživatel nezapne. Výchozí stav je
           VYPNUTO (každé otevření číslování). -->
      <div class="bn-row">
        <button class="bn-insert" :class="{ on: barInsertArmed }" @click="toggleBarInsert"
                :title="barInsertArmed
                  ? 'Vkládání zapnuto — klepnutím nebo tažením v notách vložíš číslo taktu (vypneš tady)'
                  : 'Vkládání vypnuto — dotyk do not nic nevloží. Zapni, až budeš číslovat.'">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor"
               stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 5v14M5 12h14"/>
          </svg>
          <span>{{ barInsertArmed ? 'Vkládat · zapnuto' : 'Vkládat · vypnuto' }}</span>
        </button>
      </div>
      <div class="bn-row">
        <span class="bn-label">Další</span>
        <button class="bn-btn" @click="bumpBarNext(-1)" title="Předchozí číslo">−</button>
        <input
          class="bn-input"
          type="number" min="1" step="1"
          :value="barNext"
          @change="setBarNext($event.target.value)"
          @keydown.enter="$event.target.blur()"
          title="Číslo, které vloží příští ťuknutí (skladba může začínat taktem 37)"
        />
        <button class="bn-btn" @click="bumpBarNext(1)" title="Další číslo">+</button>
      </div>
      <div class="bn-row">
        <span class="bn-label">Krok</span>
        <button class="bn-btn" @click="bumpBarStep(-1)" title="Menší krok">−</button>
        <input
          class="bn-input"
          type="number" min="1" max="64" step="1"
          :value="barStep"
          @change="setBarStep($event.target.value)"
          @keydown.enter="$event.target.blur()"
          title="O kolik se další číslo zvýší = počet taktů v systému (např. 4)"
        />
        <button class="bn-btn" @click="bumpBarStep(1)" title="Větší krok">+</button>
      </div>
      <div class="bn-row">
        <span class="bn-label">Vel.</span>
        <button class="bn-btn" @click="bumpBarSize(-1)" title="Menší číslo">−</button>
        <span class="bn-val">{{ barSize }}</span>
        <button class="bn-btn" @click="bumpBarSize(1)" title="Větší číslo">+</button>
        <!-- U not s VYTISKNUTÝMI čísly se vložené číslo jen schová (skok na takt
             funguje dál) — vidět a smazat je jen v režimu Ruka. -->
        <button class="bn-toggle" @click="toggleBarNumsHidden" :class="{ on: barNumsHidden }"
                title="Vložená čísla taktů jen pro skok na takt — v notách je nevidět (pro noty s vytištěnými čísly)">
          {{ barNumsHidden ? 'skrytá' : 'viditelná' }}
        </button>
      </div>
      <div class="bn-row">
        <!-- VÝŠKA (Jan, listopad 2026): dočíslování sází číslo 2 b nad horní
             linku systému — na většině skenů to vypadá nalepené. Tohle pole
             čísla zvedne (0 = jak to bylo), aby se dala dostat nad text
             písně i dynamiku. Platí pro Dočíslovat systém i celou stránku. -->
        <span class="bn-label">Výška</span>
        <button class="bn-btn" @click="bumpBarLift(-1)" title="Níž (blíž osnově)">−</button>
        <span class="bn-val">{{ barLift }}</span>
        <button class="bn-btn" @click="bumpBarLift(1)" title="Výš (dál od osnovy)">+</button>
      </div>
      <div class="bn-row">
        <!-- ZPĚT: poslední vložené číslo zpátky (a počítadlo s ním) — Jan:
             „ať kvůli každé chybě nemusí zapínat anotační okno a pak se vracet“.
             Undo je stejný jako v anotačním panelu, jen po ruce tady. -->
        <button class="bn-undo" @click="undoBarNum" :disabled="!canUndo"
                title="Zpět — vrátí poslední vložené číslo a počítadlo na něj">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor"
               stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
            <path d="M9 7L4 12l5 5"/><path d="M4 12h10a5 5 0 0 1 0 10h-2"/>
          </svg>
          <span>Zpět</span>
        </button>
        <!-- Smazání číslování v CELÉM souboru (všechny stránky skladby).
             Destruktivní akce bez dialogu (Jan dialogy nechce): první klepnutí
             tlačítko jen „nabije“, druhé do 4 s teprve maže — stejný vzor jako
             tovární reset zobrazení v panelu preferencí. -->
        <button class="bn-clear" :class="{ armed: barClearArmed }" @click="clearAllBarNums"
                :title="barClearArmed
                  ? 'Klepni znovu — smaže všechna čísla taktů v celé skladbě'
                  : 'Smazat všechna čísla taktů v celé skladbě (všechny stránky)'">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor"
               stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M4 7h16"/><path d="M9.5 7V4.5h5V7"/><path d="M6.5 7l1 13h9l1-13"/>
            <path d="M10 11v6M14 11v6"/>
          </svg>
          <span>{{ barClearArmed ? 'Opravdu smazat?' : 'Smazat všechny' }}</span>
        </button>
      </div>
      <div class="bn-row">
        <!-- Jen TATO stránka: při opravě jedné rozbité stránky se nemusí mazat
             číslování celé skladby (Jan, listopad 2026). Vlastní řádek — vedle
             „Smazat všechny“ byla obě tlačítka namačkaná. -->
        <button class="bn-clear bn-clear-wide" :class="{ armed: barClearPageArmed }" @click="clearPageBarNums"
                :title="barClearPageArmed
                  ? 'Klepni znovu — smaže čísla taktů na této stránce'
                  : 'Smazat čísla taktů jen na této stránce (ostatní stránky zůstanou)'">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor"
               stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8.5 15.5l7-7"/>
          </svg>
          <span>{{ barClearPageArmed ? 'Opravdu tuto?' : 'Smazat číslování této stránky' }}</span>
        </button>
      </div>
      <!-- SKOK NA TAKT — dřív v dialogu stránky, teď tady (Jan, listopad 2026):
           čísla taktů se počítají v tomhle okně, tak se z něj i skáče. Zdroj
           pravdy jsou vložená čísla (anotace `barNum`) + textová vrstva PDF. -->
      <div class="bn-row">
        <span class="bn-label">Takt</span>
        <input
          class="bn-input bn-go"
          v-model="barGoValue"
          type="text" inputmode="numeric" pattern="[0-9]*"
          placeholder="např. 45"
          title="Skoč na takt — přesné číslo, jinak nejbližší známý v této části skladby"
          @keydown.enter="goToTypedBar"
        />
        <button class="bn-btn bn-go-btn" @click="goToTypedBar" title="Skoč na takt">Jdi</button>
      </div>
      <div class="bn-hint" v-if="barScanning">Načítám čísla taktů z PDF…</div>
      <div class="bn-hint" v-else-if="barIndex.length">
        Známých taktů: {{ barIndex.length }} ({{ barIndex[0].n }}–{{ barIndex[barIndex.length - 1].n }})<template v-if="pdfBars.length"> · z PDF {{ pdfBars.length }}</template>.
      </div>
      <div class="bn-hint" v-else>
        Bez čísel taktů (sken) — očísluj je tlačítkem Dočíslovat.
      </div>
      <!-- CELÁ STRÁNKA: jeden náhled pro všechny systémy stránky. Osnovy i
           hranice systémů se hledají JEDNOU pro celou stránku, takže se systémy
           nemůžou sejít dvakrát ani slit dohromady. -->
      <button class="bn-page" :class="{ on: barFillPageBusy }" :disabled="barFillPageBusy"
              @click="runBarFillPage"
              :title="barFillPageBusy
                ? 'Procházím stránku…'
                : 'Dočíslovat celou stránku: najdu všechny systémy a doplním čísla popořadě (náhled, pak Vložit)'">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="4" y="2.5" width="16" height="19" rx="2"/>
          <path d="M7.5 7h4M7.5 11.5h4M7.5 16h4M14.5 7h2M14.5 11.5h2M14.5 16h2"/>
        </svg>
        <span>{{ barFillPageBusy ? 'Procházím stránku…' : 'Dočíslovat celou stránku' }}</span>
      </button>
      <!-- NEJEDNOZNAČNÉ ČTENÍ: lupa našla dvě různá čísla (např. 15 vs. 153).
           Většinou je jedno z nich správné, takže uživatel jen ťukne — žádné
           opisování. Tlačítka drží i místo klepnutí, index se vloží tam. -->
      <div class="bn-choice" v-if="barPickChoice">
        <span class="bn-choice-q">Které číslo?</span>
        <button v-for="n in barPickChoice.nums" :key="n" class="bn-choice-btn"
                @click="chooseBarPick(n)" :title="'Vložit ' + n + ' jako index pro skok'">{{ n }}</button>
        <button class="bn-choice-x" @click="barPickChoice = null" title="Zrušit výběr">✕</button>
      </div>
      <!-- POTVRZENÍ NÁHLEDU: dočíslování systémů nic neuloží, dokud to
           uživatel nepotvrdí. Vidí čárkované čáry a čísla přímo v notách. -->
      <div class="bn-fill-preview" v-if="barFillPreview">
        <span class="bn-fill-q" v-if="barFillPreview.pageMode">Celá stránka: {{ barFillPreview.systems }} systémů → {{ barFillPreview.bars }} čísel ({{ barFillPreview.start }}–{{ barFillPreview.start + barFillPreview.bars - 1 }}), {{ barFillPreview.withFirst }} prvních taktů dopočteno</span>
        <span class="bn-fill-q" v-else>{{ barFillPreview.bars }} čísel: {{ barFillPreview.start }}–{{ barFillPreview.start + barFillPreview.bars - 1 }} (1. takt = {{ barFillPreview.first }}{{ barFillPreview.firstSrc === 'next' ? ' z pole Další' : (barFillPreview.firstSrc === 'prevPage' ? ' z posledního indexu' : ' z indexu systému') }})</span>
        <span class="bn-fill-warn" v-if="barFillPreview.mismatch">Krok {{ barFillPreview.krokBars + 1 }} nesedí na {{ barFillPreview.bars }} čar — platí čáry</span>
        <button class="bn-fill-ok" @click="commitBarFill" title="Vložit čísla taktů">Vložit</button>
        <button class="bn-fill-no" @click="cancelBarFill" title="Nic nevkládat">Zrušit</button>
      </div>
      <div class="bn-diag" v-if="barPickDiag">{{ barPickDiag }}</div>
      <div class="bn-hint" v-if="tool === 'barpick'">Lupa: klepni na VYTIŠTĚNÉ číslo taktu — appka ho přečte (u skenu z obrázku) a nastaví skrytý index pro skok. Nic se do not nekreslí.</div>
      <!-- Vypnuté vkládání se musí říct PŘED návodem „ťukni na roh systému“ —
           jinak uživatel ťuká a nic se neděje (přesně to byl původní problém). -->
      <div class="bn-hint" v-else-if="!barInsertArmed">Vkládání je vypnuté — zapni „Vkládat“ nahoře, pak ťukni na levý horní roh systému.</div>
      <div class="bn-hint" v-else>Ťukni na levý horní roh systému — číslo se vloží nad bod. Tažením přes systém se vloží do rohu označení.</div>
    </div>

    <!-- Plovoucí panel anotací (v anotačním režimu; při umisťování skoku schovaný,
         aby nezakrýval noty, na které se klepá) -->
    <div v-if="annotMode && !barnumMode && !jumpPlaceMode && !jumpTargetMode && !isGestureMode" class="annot-panel" data-panel="annot" :style="panelStyle('annot')">
      <!-- Hlavička: sbalit/rozbalit -->
      <div class="ap-header">
        <span class="ap-title">Anotace</span>
        <button class="panel-grip" title="Tažením přesuň panel, klepnutím zpět na výchozí místo"
                @pointerdown="panelDragStart($event, 'annot')" @pointermove="panelDragMove"
                @pointerup="panelDragEnd" @pointercancel="panelDragEnd"
                @touchstart.stop.prevent="noopTouch" @touchmove.stop.prevent="noopTouch"
                @touchend.stop="noopTouch" @touchcancel.stop="noopTouch">⠿</button>

        <button class="ap-collapse" @click="annotCollapsed = !annotCollapsed" :title="annotCollapsed ? 'Rozbalit' : 'Sbalit'">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path v-if="!annotCollapsed" d="M6 9l6 6 6-6"/><path v-else d="M6 15l6-6 6 6"/></svg>
        </button>
      </div>

      <template v-if="!annotCollapsed">
      <!-- Kategorie: Nástroje -->
      <div class="ap-cat">
        <div class="ap-cat-label">Nástroje</div>
        <div class="ap-row">
          <button class="ap-tool" @click="setTool('pencil')" :class="{ on: tool === 'pencil' }" title="Tužka"><span class="ap-glyph emoji">✏️</span></button>
          <button class="ap-tool" @click="setTool('highlighter')" :class="{ on: tool === 'highlighter' }" title="Zvýraznění"><span class="ap-glyph emoji">🖍️</span></button>
          <button class="ap-tool" @click="setTool('eraser')" :class="{ on: tool === 'eraser' }" title="Guma (maže anotace, přes které přejede)"><span class="ap-glyph emoji">🧽</span></button>
          <button class="ap-tool" @click="setTool('text')" :class="{ on: tool === 'text' }" title="Text (klávesnice)"><span class="ap-glyph t-glyph">T</span></button>
          <!-- Notové nástroje (dřív samostatná kategorie „Značky“) mají vlastní
               tlačítko s ikonou noty; řádek nástrojů se rozbalí až po kliknutí
               (Jan, Nov 2026: „vždy by toho mělo být vidět minimum“).
               Tlačítko svítí JEN když je vybraný notový nástroj — jako každé
               jiné tlačítko řady (žádný nástroj nesvítí dva najednou). -->
          <button class="ap-tool nota-tool" @click="toggleNotaGroup" :class="{ on: isNotaTool }" title="Noty a značky — crescendo, dynamika, posuvky, vkládání not">
            <!-- Dvě osminy spojené linkou (pár) — Jan, Nov 2026: „ikonu nástroje
                 Značky změníme na jinou notu, teď jsou pod sebou dvě tlačítka se
                 stejným obrázkem“. Skládá se ze DVOU glyfů čtvrťové noty z fontu
                 (hlavička + nožička, bez praporku) a jedné linky mezi špičkami
                 nožiček — font NotyDyn pár osmin nemá (76 glyfů, žádné trámce). -->
            <svg class="ico-pair nota-ico" viewBox="-0.06 -1.06 1.02 1.26" aria-hidden="true">
              <g fill="currentColor">
                <text x="0" y="0" font-size="1" font-family="'NotyDyn', serif">{{ noteGlyph('ctvrt_h').text }}</text>
                <text x="0.55" y="0" font-size="1" font-family="'NotyDyn', serif">{{ noteGlyph('ctvrt_h').text }}</text>
                <rect x="0.302" y="-0.995" width="0.58" height="0.12" />
              </g>
            </svg>
          </button>
          <button class="ap-tool" @click="setTool('edit')" :class="{ on: tool === 'edit' }" title="Upravit / přesunout text či dynamiku"><span class="ap-glyph emoji">✋</span></button>
        </div>
        <!-- Řádek notových nástrojů — jen po rozbalení tlačítkem Značky -->
        <div v-if="notaGroupOpen" class="ap-row ap-nota-row">
          <button class="ap-tool mus" @click="setTool('crescendo')" :class="{ on: tool === 'crescendo' }" title="Crescendo (3 body)"><span class="ap-glyph">&lt;</span></button>
          <button class="ap-tool mus" @click="setTool('decrescendo')" :class="{ on: tool === 'decrescendo' }" title="Decrescendo (3 body)"><span class="ap-glyph">&gt;</span></button>
          <button class="ap-tool" @click="setTool('dynamic')" :class="{ on: tool === 'dynamic' }" title="Dynamika (p, f, mf, sfz...)">
            <span class="dyn-ico">{{ dynGlyph('mf').text }}</span>
          </button>
          <button class="ap-tool" @click="setTool('mark')" :class="{ on: tool === 'mark' }" title="Značky pro výšky not (béčko, odrážka, křížek, ozdoby...)">
            <span class="dyn-ico">{{ markGlyph('k').text }}</span>
          </button>
          <button class="ap-tool" @click="setTool('note')" :class="{ on: tool === 'note' }" title="Vkládání not (celá, půlová, čtvrťová, osminová, šestnáctinová a pomlky) — v dialogu lze zapnout tečkovaný rytmus">
            <span class="dyn-ico nota-ico">{{ noteGlyph('ctvrt_h').text }}</span>
          </button>
          <!-- Čísla taktů tu ZÁMĚRNĚ NEJSOU (Jan, Nov 2026): okno číslování
               se otevírá JEN tlačítkem v horní liště a z anotačního panelu
               se otevírat nesmí. -->
        </div>
        <!-- Zvýrazňovač má tři způsoby: tři body (celé osnovy), obdélník ze dvou
             bodů s nastavitelnou výškou (text) a volné kreslení jako tužka.
             Volba se pamatuje; přepnutí způsobu zahodí nasbírané body. -->
        <template v-if="tool === 'highlighter'">
          <div class="ap-row ap-hl-modes">
            <button
              v-for="m in HL_MODE_LIST" :key="m.key"
              class="ap-mode" :class="{ on: hlMode === m.key }"
              @click="setHlMode(m.key)" :title="m.title"
            >{{ m.label }}</button>
          </div>
          <div v-if="hlMode === 'rect'" class="ap-row ap-select-row">
            <span class="ap-op-label">Výška</span>
            <input
              type="number" class="ap-num" min="4" max="300" step="2"
              :value="hlRectHeight"
              @input="hlRectHeight = Number($event.target.value) || 0"
              @change="saveHlRectHeight"
            />
            <span class="ap-op-val">px</span>
          </div>
          <div v-if="hlMode === 'rect'" class="ap-hint">Dva body určí okraje i sklon pásu; výška je kolmo na spojnici.</div>
        </template>
      </div>

      <!-- Kategorie „Čísla taktů“ tu ZÁMĚRNĚ NENÍ — má vlastní malé okno
           (.barnum-panel), aby se dalo anotační okno sbalit a počítat takty v systému,
           aniž by uživatel přišel o číslo a krok (Jan, Nov 2026). -->

      <!-- Kategorie: Styl — jen to, co daný nástroj OPRAVDU používá
           (Jan, Nov 2026: „vždy by toho mělo být vidět minimum“):
           tužka barva + tloušťka + krytí, zvýrazňovač barva (+ tloušťka jen
           při volném kreslení), guma jen tloušťka, text jen barva,
           ruka a notové nástroje nic. -->
      <div v-if="styleParts.any" class="ap-cat">
        <div class="ap-row" v-if="styleParts.color">
          <button
            v-for="c in colors"
            :key="c"
            class="ap-color"
            :class="{ on: annotColor === c }"
            :style="{ background: c }"
            @click="annotColor = c"
            :title="'Barva'"
          ></button>
        </div>
        <div v-if="styleParts.size" class="ap-row ap-select-row">
          <span class="ap-op-label">{{ styleParts.sizeLabel }}</span>
          <!-- GUMA MÁ VLASTNÍ ČÍSLO (poloměr v px), ne tloušťku pera: jinak se
               „Poloměr 22" z panelu rovnal poloměru 11 a s tužkou se to nedalo
               srovnat (Jan, prosinec 2026). Panel nabízí celou řadu 1–50,
               koláč jen rozumné kroky — obojí ale znamená POLOMĚR.
               ⚠️ VLASTNÍ ROZBALOVACÍ SEZNAM, ne <select>: nativní select na
               tabletu nešel zavřít opětovným ťuknutím (Jan, prosinec 2026) —
               tady druhé ťuknutí menu zavře a volba je vidět rovnou. -->
          <button class="ap-select ap-select-btn" :class="{ open: sizeMenuOpen }"
                  @click="sizeMenuOpen = !sizeMenuOpen" title="Vybrat velikost">
            <span>{{ sizeValue }} px</span><span class="ap-caret">▾</span>
          </button>
        </div>
        <div v-if="styleParts.size && sizeMenuOpen" class="ap-size-menu">
          <button v-for="n in sizeList" :key="n" class="ap-size-item"
                  :class="{ on: n === sizeValue }" @click="pickSize(n)">{{ n }} px</button>
        </div>
        <div v-if="styleParts.opacity" class="ap-row op-row">
          <span class="ap-op-label">Krytí</span>
          <input
            type="range"
            class="ap-opacity"
            min="10" max="100" step="5"
            :value="annotOpacity"
            @input="annotOpacity = Number($event.target.value)"
          />
          <span class="ap-op-val">{{ annotOpacity }}%</span>
        </div>
      </div>

      <!-- Kategorie: Akce -->
      <div class="ap-cat">
        <div class="ap-cat-label">Akce</div>
        <div class="ap-row">
          <!-- Zpět / Dopředu reagují na POLOŽENÍ (pointerdown), ne na click.
               Pero často poslalo click až napodruhé (Jan: „tlačítko zpět
               reaguje až na druhé kliknutí, zejména při prvním použití“) —
               pointerdown dorazí vždy a hned, u pera, prstu i myši. -->
          <button class="ap-tool" @pointerdown.prevent="undoAnnot" title="Zpět" :disabled="!canUndo">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7v6h6"/><path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13"/></svg>
          </button>
          <button class="ap-tool" @pointerdown.prevent="redoAnnot" title="Dopředu" :disabled="!canRedo">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 7v6h-6"/><path d="M3 17a9 9 0 0 1 9-9 9 9 0 0 1 6 2.3L21 13"/></svg>
          </button>
          <button v-if="hasAnnotations" class="ap-tool" @click="clearAnnots" title="Smazat všechny anotace (celá skladba)">🗑️</button>
          <button v-if="hasPageItems" class="ap-tool" @click="clearPageAnnots" title="Smazat anotace na této stránce">🗑️<span class="ap-delpage">str.</span></button>
          <button class="ap-tool pen-only" @click="penOnly = !penOnly" :class="{ on: penOnly }" title="Kreslit jen perem (ignorovat dotyk rukou)"><span class="ap-glyph emoji">🖊️</span></button>
          <span class="ap-pen-label" @click="penOnly = !penOnly">Jen pero</span>
        </div>
      </div>

      <!-- Kategorie „Sdílet“ tu UŽ NENÍ — export má vlastní tlačítko s ikonou
           diskety na hlavní liště (Jan, Nov 2026). -->

      </template>
    </div>

    <!-- Pásmo úprav vybrané textové/dynamické anotace (jen v nástroji Ruka).
         POJISTKA: lišta se objevuje až PO vybrání prvku, tedy pod prstem, kterým
         uživatel vybíral — kompatibilitní `click` z téhož dotyku by jinak spadl
         na tlačítko, které se tam právě vykreslilo (nejčastěji 🗑 = „hned se to
         smaže“). Lišta proto přijme jen klepnutí, jemuž předcházelo POLOŽENÍ
         uvnitř ní. -->
    <div v-if="(annotMode && tool === 'edit' && editingId) || (editingAnnot && editingAnnot.barNum)" class="edit-bar"
         ref="editBarEl" :style="editBarStyle"
         @pointerdown.capture="editBarArmed = true"
         @click.capture="onEditBarClickCapture">
      <!-- DVA ŘÁDKY, které se samy zalamují (Jan, Oct 2026: „nabídka možností je
           tak široká, že tlačítko ‚smazat‘ s ikonou koše utíká mimo lištu“).
           Naměřeno na tabletu 800 px: obsah 903 px do 764 px, koš na x=887..921
           (mimo displej i mimo lištu). Proto: hlavní řádek drží VŽDY viditelné
           ovládání prvku (přepsat, velikost, hotovo, smazat) a řádek rámečku
           s čipy se vejde pod něj. Koš tak zůstává uvnitř displeje. -->
      <div class="eb-row">
        <span class="eb-type">{{ editingTypeLabel }}</span>
        <!-- Zvýraznění nemá text ani „velikost" — mění se tažením za úchytky
             přímo na notách. Tlačítka pro text by tu mátla (a přepsání textu
             by čtyřúhelník rozbilo). -->
        <template v-if="editingAnnot && editingAnnot.tool === 'highlighter'">
          <span class="eb-hint">Táhni za čtverečky · kolečko otáčí</span>
        </template>
        <template v-else>
          <button class="eb-btn" @click="editText(editingAnnot)" title="Přepsat text">✏️</button>
          <!-- Značka (A, B, 7…) nemá vlastní velikost ani barvu — velikost je
               jedna pro celou skladbu (S/M/L v okně Značek) a barvu má danou.
               Nabízet tu „−/+“ by znamenalo, že se jedna značka vymyká ostatním. -->
          <template v-if="!(editingAnnot && editingAnnot.mk)">
            <span class="eb-size">Velikost</span>
            <button class="eb-btn" @click="resizeAnnot(editingAnnot, -1)" title="Zmenšit">−</button>
            <span class="eb-val">{{ editingAnnot ? Math.round(editingAnnot.size) : 0 }}</span>
            <button class="eb-btn" @click="resizeAnnot(editingAnnot, 1)" title="Zvětšit">+</button>
          </template>
        </template>
        <!-- Rámeček se dá zapnout/vypnout i u UŽ VLOŽENÉHO textu — jinak by uživatel
             musel text smazat a vložit znovu, když si to rozmyslí. Volba se propíše
             i do „další text“ (stejně jako velikost zůstává nastavená).
             Tlačítko zůstává v HLAVNÍM řádku, protože musí být po ruce i tehdy,
             když je rámeček VYPNUTÝ (jinak by nešel zapnout). -->
        <button v-if="editingAnnot && editingAnnot.tool === 'text' && !editingAnnot.mk"
                class="eb-btn" :class="{ on: editingAnnot.border }"
                @click="toggleTextBorder(editingAnnot)"
                :title="editingAnnot.border ? 'Zrušit rámeček' : 'Hranatý rámeček kolem textu'">▢</button>
        <button class="eb-btn done" @click="endEdit" title="Hotovo">✓</button>
        <button class="eb-btn" @click="deleteEditing" title="Smazat">🗑</button>
      </div>
      <!-- Šířka a styl rámu u VLOŽENÉHO textu — jinak by šly měnit jen při vkládání
           a uživatel by musel text smazat a napsat znovu, když si to rozmyslí.
           Vlastní řádek = čipy neodsouvají koš z lišty. -->
      <!-- Zrcadlení UŽ VLOŽENÉ noty — jinak by šlo měnit jen při vkládání a nota by
           se musela smazat a vložit znovu. Vlastní řádek = čipy neodsouvají koš. -->
      <div v-if="editingAnnot && editingAnnot.tool === 'note'"
           class="eb-row eb-row-frame">
        <span class="eb-size">Rytmus</span>
        <button class="eb-chip" :class="{ on: !!editingAnnot.dot }"
                @click="toggleNoteDot(editingAnnot)"
                title="Tečkovaný rytmus — čtvrtka s tečkou, půlka s tečkou…">Tečka</button>
      </div>
      <div v-if="editingAnnot && editingAnnot.tool === 'note'"
           class="eb-row eb-row-frame">
        <span class="eb-size">Zrcadlení</span>
        <button class="eb-chip" :class="{ on: !!editingAnnot.flipX }"
                @click="toggleNoteFlip(editingAnnot, 'x')"
                title="Vodorovně — nožička i praporek na druhou stranu">Vodorovně</button>
        <button class="eb-chip" :class="{ on: !!editingAnnot.flipY }"
                @click="toggleNoteFlip(editingAnnot, 'y')"
                title="Svisle — nožička nahoru/dolů">Svisle</button>
      </div>
      <!-- Pomocné linky UŽ VLOŽENÉ noty — jinak by se musela smazat a vložit znovu.
           POMLKY linky nemají (Jan, Nov 2026) — řádek se u nich vůbec neukáže. -->
      <div v-if="editingAnnot && editingAnnot.tool === 'note' && !isRestKey(editingAnnot.text)"
           class="eb-row eb-row-frame">
        <span class="eb-size">Linky</span>
        <button v-for="n in 4" :key="'lg' + n" class="eb-chip"
                :class="{ on: (editingAnnot.ledgers || 0) === n - 1 }"
                @click="setLedgersOf(editingAnnot, n - 1)"
                :title="n === 1 ? 'Bez pomocných linek' : (n - 1) + ' pomocné linky'">{{ n - 1 }}</button>
        <template v-if="(editingAnnot.ledgers || 0) > 0">
          <button class="eb-chip" :class="{ on: editingAnnot.ledgerSide === 'up' }"
                  @click="setLedgerSideOf(editingAnnot, 'up')"
                  title="Linky jdou od noty nahoru (nota je pod osnovou)">Nahoru</button>
          <button class="eb-chip" :class="{ on: editingAnnot.ledgerSide !== 'up' }"
                  @click="setLedgerSideOf(editingAnnot, 'down')"
                  title="Linky jdou od noty dolů (nota je nad osnovou)">Dolů</button>
          <button class="eb-chip" :class="{ on: !!editingAnnot.ledgerGap }"
                  @click="toggleLedgerGapOf(editingAnnot)"
                  title="Nota leží v mezeře — první linka je o půl mezery dál">Mezera</button>
        </template>
      </div>
      <div v-if="editingAnnot && editingAnnot.tool === 'text' && editingAnnot.border"
           class="eb-row eb-row-frame">
        <span class="eb-size">Rám</span>
        <button
          v-for="w in TEXT_BORDER_WIDTHS" :key="'w' + w"
          class="eb-chip" :class="{ on: (editingAnnot.borderWidth || 6) === w }"
          @click="setTextBorderWidth(editingAnnot, w)"
          :title="'Odstup textu od rámečku'">{{ w }}</button>
        <button
          v-for="s in TEXT_BORDER_STYLES" :key="'s' + s.key"
          class="eb-chip" :class="{ on: (editingAnnot.borderStyle || 'solid') === s.key }"
          @click="setTextBorderStyle(editingAnnot, s.key)"
          :title="s.label">{{ s.label }}</button>
      </div>
    </div>

    <!-- Vstup pro text / dynamiku -->
    <!-- POJISTKA PROTI ZBLOUDILÉ UDÁLOSTI: dialog se otevírá až po ZVEDNUTÍ pera,
         kterým uživatel dynamiku umístil. Tentýž dotyk ale prohlížeč vyřídí ještě
         jako kompatibilitní `click` a ten spadne DO tohoto dialogu — vybere dlaždici
         pod místem položení pera („vloží se jiná dynamika, pokaždé jiná") nebo trefí
         Zrušit („okno se ani neotevře"). Dialog proto přijme jen klepnutí, kterému
         předcházelo POLOŽENÍ prstu/pera UVNITŘ dialogu. -->
    <div v-if="editingAnnotationId" class="text-input-overlay"
         @pointerdown.capture="dialogArmed = true"
         @click.capture="onDialogClickCapture">
      <div class="text-input-card" :class="{ 'ti-card-note': editingAnnotTool === 'note' }">
        <span class="ti-label">{{ editingAnnotIsMark ? 'Značka' : editingAnnotTool === 'dynamic' ? 'Dynamika' : editingAnnotTool === 'mark' ? 'Značka' : editingAnnotTool === 'note' ? 'Nota' : 'Text' }}</span>

        <!-- Rychlý výběr: klepni na dynamiku, vyplní se do pole (a rovnou se uloží) -->
        <div v-if="editingAnnotTool === 'dynamic'" class="dyn-grid">
          <button
            v-for="d in DYN_PICK"
            :key="d.key"
            class="dyn-btn"
            :class="{ on: dynKey(annotTextDraft) === d.key }"
            @pointerdown.prevent="pickDyn(d.key)"
            :title="d.key"
          >{{ d.glyph }}</button>
        </div>

        <!-- Značky pro výšky not — dlaždice rozdělené do sekcí (posuvky / ozdoby / drobnosti).
             Stejná dlaždice, stejná past: reaguje na POLOŽENÍ, ne na `click`. -->
        <template v-if="editingAnnotTool === 'mark'">
          <div v-for="g in MARK_GROUPS" :key="g.label" class="mark-sec">
            <div class="mark-sec-label">{{ g.label }}</div>
            <div class="dyn-grid">
              <button
                v-for="m in g.items"
                :key="m.key"
                class="dyn-btn"
                :class="{ on: annotTextDraft.trim().toLowerCase() === m.key }"
                @pointerdown.prevent="pickMark(m.key)"
                :title="m.label"
              >{{ markGlyph(m.key).text }}</button>
            </div>
          </div>
        </template>

        <!-- OKNO VKLÁDÁNÍ NOTY JE DVOU SLOUPCŮ (Jan, Nov 2026): VLEVO dlaždice
             a nastavení (velikost, tečka, zrcadlení, linky), VPRAVO náhled přes
             celou pravou část okna — čárkovaný rám, světlé písmo i border.
             Dlaždice reagují na POLOŽENÍ, ne na `click`. -->
        <div v-if="editingAnnotTool === 'note'" class="ti-note-body">
          <div class="ti-note-left">
          <div v-for="g in NOTE_GROUPS" :key="g.label" class="mark-sec">
            <div class="mark-sec-label">{{ g.label }}</div>
            <div class="dyn-grid">
              <button
                v-for="n in g.items.filter(x => !x.hide)"
                :key="n.key"
                class="dyn-btn"
                :class="{ on: annotTextDraft.trim().toLowerCase() === n.key }"
                @pointerdown.prevent="pickNote(n.key)"
                :title="n.label"
              ><span class="nota-glyf"
                 :style="{ transform: 'translateY(' + noteTileNudge(n.key, noteFlipY) + 'px)' }"
              >{{ noteGlyphFor(n.key, noteFlipY).text }}</span></button>
            </div>
          </div>

          <!-- Velikost noty se tu NENABÍZÍ (Jan, Nov 2026: „při upravování noty,
               kterou chci vložit, nemá smysl zobrazovat velikost — nastavíme ji
               až rukou po vložení“), ale náhled ji používá: bere uloženou
               velikost `noteSize` a ruka ji hned po vložení může měnit. -->
          <div class="ti-row">
          <span class="ti-size-label">Tečka</span>
          <button class="ti-toggle" :class="{ on: noteDotDraft }" @click="toggleNoteDotDraft()"
                  title="Tečkovaný rytmus — čtvrtka s tečkou, půlka s tečkou…">Tečkovaný rytmus</button>
        </div>

        <!-- Zrcadlení noty PŘED vložením — vodorovně (nožička i praporek na druhou
             stranu) i svisle (nožička nahoru/dolů). Zrcadlí se KOLEM UKOTVENÍ, takže
             hlavička zůstane přesně v místě klepnutí. Volba se NEPAMATUJE: zrcadlení
             je vlastnost jedné noty, ne skladby (velikost naopak ano). -->
        <div class="ti-row">
          <span class="ti-size-label">Zrcadlení</span>
          <button class="ti-toggle" :class="{ on: noteFlipX }" @click="toggleFlip('x')"
                  title="Vodorovně — nožička i praporek na druhou stranu">Vodorovně</button>
          <button class="ti-toggle" :class="{ on: noteFlipY }" @click="toggleFlip('y')"
                  title="Svisle — nožička nahoru/dolů">Svisle</button>
        </div>

        <!-- Pomocné (příčné) linky: nota mimo osnovu (nad ní nebo pod ní) je
             potřebuje. Aplikace neví, kde osnova je — nota se klade volně — takže
             počet linek, stranu i „nota v mezeře“ určuje uživatel (Jan, Nov 2026).
             POMLKY linky NEMAJÍ (Jan, Nov 2026) — nemají nožičku ani výšku. -->
        <div v-if="!isRestKey(annotTextDraft)" class="ti-row">
          <span class="ti-size-label">Linky</span>
          <button class="ti-size-btn" @click="bumpLedgers(-1)" title="Ubrat pomocnou linku">−</button>
          <span class="ti-size-val">{{ noteLedgersDraft }}</span>
          <button class="ti-size-btn" @click="bumpLedgers(1)" title="Přidat pomocnou linku (nota nad/pod osnovou)">+</button>
        </div>
        <!-- Umístění linek: VŠECHNY TŘI volby na JEDNOM řádku (Jan, Nov 2026:
             „dole, nahoře i uprostřed noty musí být na jednom řádku“) — dřív
             bylo „Nahoru/Dolů“ v řádku Linky a „Nota v mezeře“ o řádek níž,
             takže to vypadalo jako dvě nesouvisející volby. -->
        <div v-if="!isRestKey(annotTextDraft) && noteLedgersDraft > 0" class="ti-row ti-row-seg">
          <button class="ti-toggle" :class="{ on: noteLedgerSideDraft === 'up' }" @click="setLedgerSide('up')"
                  title="Linky jdou od noty nahoru (nota je pod osnovou)">Nahoru</button>
          <button class="ti-toggle" :class="{ on: noteLedgerSideDraft !== 'up' }" @click="setLedgerSide('down')"
                  title="Linky jdou od noty dolů (nota je nad osnovou)">Dolů</button>
          <button class="ti-toggle" :class="{ on: noteLedgerGapDraft }" @click="toggleLedgerGap()"
                  title="Nota neleží na lince, ale v mezeře mezi linkami — první pomocná linka je o půl mezery dál">Mezera</button>
        </div>
            </div><!-- /ti-note-left -->

            <!-- NÁHLED: celá pravá část okna, čárkovaný rám a světlé písmo.
                 Kreslí se stejnou geometrií jako nota v notách, jen s pevným
                 měřítkem (viz notePreview) — proporce hodnot zůstávají. -->
            <div class="ti-note-prev">
              <svg class="nota-nahled" :viewBox="notePreview.vb"
                   :style="{ width: notePreview.w + 'px', height: notePreview.h + 'px' }"
                   preserveAspectRatio="xMidYMid meet" aria-hidden="true">
                <line v-for="(l, i) in notePreview.lines" :key="'nl' + i"
                      :x1="l.x1" :y1="l.y1" :x2="l.x2" :y2="l.y2"
                      :stroke="notePreview.it.color" :stroke-width="notePreview.stroke"
                      stroke-linecap="butt" />
                <text :x="0" :y="0" :transform="notePreview.transform"
                      :fill="notePreview.it.color" :stroke="notePreview.it.color"
                      :stroke-width="notePreview.stroke" paint-order="stroke"
                      :font-size="notePreview.it.size" font-family="'NotyDyn', serif"
                      text-anchor="middle">{{ notePreview.glyph }}</text>
                <circle v-if="notePreview.dot"
                        :cx="notePreview.dot.cx" :cy="notePreview.dot.cy" :r="notePreview.dot.r"
                        :fill="notePreview.it.color" :stroke="notePreview.it.color"
                        :stroke-width="notePreview.stroke" />
              </svg>
            </div>
          </div><!-- /ti-note-body -->

        <!-- Ruční zadání klíče. U NOT SE NEPOUŽÍVÁ — nota se vybírá dlaždicí
             a pole jen ukazovalo technický klíč („ctvrt_h“), takže v okně noty
             není (Jan, Nov 2026: „vždy by toho mělo být vidět minimum“). -->
        <input
          v-if="editingAnnotTool !== 'note'"
          v-model="annotTextDraft"
          class="ti-input"
          :placeholder="editingAnnotIsMark ? 'co v notách stojí (A, B, 7…)' : editingAnnotTool === 'dynamic' ? 'nebo napiš vlastní (např. mf)' : editingAnnotTool === 'mark' ? 'vyber značku z nabídky výše' : 'Text poznámky'"
          @keydown.enter="confirmTextAnnot"
        />

        <div v-if="editingAnnotTool === 'text' && !editingAnnotIsMark" class="ti-size-row">
          <span class="ti-size-label">Velikost</span>
          <button class="ti-size-btn" @click="bumpTextSize(-1)" title="Menší text">−</button>
          <span class="ti-size-val">{{ textSizeDraft }}</span>
          <button class="ti-size-btn" @click="bumpTextSize(1)" title="Větší text">+</button>
          <!-- Náhled: když je zapnutý rámeček, ukáže se i s ním — ve STEJNÉM
               tvaru, v jakém se text opravdu vloží (čtverec, stejná barva).
               Když rámeček zapnutý není, náhled patří k přepínači níž. -->
          <span v-if="!textBorderDraft" class="ti-size-sample">
            <span class="ti-size-aa" :style="textPreviewStyle">{{ annotTextDraft || 'Aa' }}</span>
          </span>
        </div>

        <!-- Barva textu a rámeček PŘÍMO V TOMTO OKNĚ (Jan, Oct 2026): uživatel
             vybírá velikost i způsob vložení tady, takže barva nemá být jinde.
             Stejná paleta jako pero; volba se pamatuje (stejně jako velikost). -->
        <div v-if="editingAnnotTool === 'text' && !editingAnnotIsMark" class="ti-row">
          <span class="ti-size-label">Barva</span>
          <div class="ti-colors">
            <button
              v-for="c in PEN_COLORS" :key="c"
              class="ti-color" :class="{ on: textColorDraft === c }"
              :style="{ background: c }"
              @click="textColorDraft = c"
              :title="'Barva textu'"
            ></button>
          </div>
        </div>
        <!-- Velikost a styl rámečku (Jan, Oct 2026): „velikost a styl rámečku by
             měl být taky na výběr“. Velikost = odstup textu od rámu (Šířka),
             styl = plná / čárkovaná / tečkovaná / dvojitá. Vlastní rámeček se
             přitom zvětšuje sám podle textu, takže „velikost“ je jen odstup —
             jinak by delší text přetekl ven. -->
        <div v-if="editingAnnotTool === 'text' && !editingAnnotIsMark" class="ti-row">
          <span class="ti-size-label">Rámeček</span>
          <button class="ti-toggle" :class="{ on: textBorderDraft }"
                  @click="textBorderDraft = !textBorderDraft"
                  title="Hranatý rámeček kolem textu — stejnou barvou, do čtverce">
            {{ textBorderDraft ? 'Zapnutý' : 'Vypnutý' }}
          </button>
          <!-- Náhled rámečku i tady: tvar a styl musí být vidět dřív, než text vložíš. -->
          <span class="ti-size-sample">
            <span class="ti-size-aa" :style="textPreviewStyle">{{ annotTextDraft || 'Aa' }}</span>
          </span>
        </div>
        <template v-if="editingAnnotTool === 'text' && textBorderDraft && !editingAnnotIsMark">
          <div class="ti-row">
            <span class="ti-size-label">Šířka</span>
            <button
              v-for="w in TEXT_BORDER_WIDTHS" :key="w"
              class="ti-chip" :class="{ on: textBorderWidthDraft === w }"
              @click="textBorderWidthDraft = w"
              :title="'Odstup textu od rámečku'">{{ w }}</button>
          </div>
          <div class="ti-row">
            <span class="ti-size-label">Styl</span>
            <button
              v-for="s in TEXT_BORDER_STYLES" :key="s.key"
              class="ti-chip" :class="{ on: textBorderStyleDraft === s.key }"
              @click="textBorderStyleDraft = s.key"
              :title="s.label">{{ s.label }}</button>
          </div>
        </template>
        <!-- Neznámý výraz: font pro něj nemá glyf → zobrazil by se rozbitý znak -->
        <span v-if="editingAnnotTool === 'dynamic' && annotTextDraft.trim() && !dynGlyph(annotTextDraft).known" class="ti-warn">
          Tuhle dynamiku font nezná — vyber ji z nabídky výše.
        </span>
        <span v-if="editingAnnotTool === 'mark' && annotTextDraft.trim() && !markGlyph(annotTextDraft).known" class="ti-warn">
          Tuhle značku font nezná — vyber ji z nabídky výše.
        </span>
        <span v-else-if="editingAnnotTool === 'mark' && markLabel(annotTextDraft)" class="ti-note">
          {{ markLabel(annotTextDraft) }}
        </span>
        <span v-if="editingAnnotTool === 'note' && annotTextDraft.trim() && !noteGlyph(annotTextDraft).known" class="ti-warn">
          Tuhle notu font nezná — vyber ji z nabídky výše.
        </span>
        <!-- Název noty malým písmem dole UŽ NENÍ (Jan, Nov 2026: „úplně dole já
             malým písmem název noty. To bych smazal.“) — název je vidět
             v nabídce dlaždic a tvar v náhledu, řádek jen zabíral místo. -->

        <div class="ti-actions">
          <button class="jp-btn" @click="cancelTextAnnot">Zrušit</button>
          <!-- Ruka se po vložení zapne SAMA (Jan, Nov 2026: „ruka by se na prvek
               měla aktivovat automaticky po každém vložení“ — tlačítko „Uložit
               a ruka“ tím ztratilo smysl). -->
          <button class="jp-btn primary" @click="confirmTextAnnot()">Uložit</button>
        </div>
      </div>
    </div>

    <!-- Sběr bodů zobáčku (crescendo / decrescendo) -->
    <div v-if="wedgePoints.length || (tool === 'highlighter' && hlMode !== 'drag' && hlPoints.length)" class="wedge-overlay">
      <div class="wedge-hint">{{ wedgeHintText }}
        <span class="wedge-cancel" @click="wedgePoints = []; hlPoints = []">Zrušit</span>
      </div>
    </div>

    <!-- HLÁŠKA „VYBER MÍSTO“ — po potvrzení voleb (fajfka) se čeká na klepnutí
         do not; bez ní to vypadá, že se jen zavřela okna. Zatmavení je jen
         lehké a NEBLOKUJE dotyk — uživatel naopak musí do not klepnout. -->
    <div v-if="placeHint" class="place-hint-wrap">
      <div class="place-hint-scrim" />
      <div class="place-hint">{{ placeHint }}</div>
    </div>

  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted, onUnmounted, nextTick, toRaw } from 'vue';
import { useRouter } from 'vue-router';
import { dbGetSong, dbSaveSong, dbSaveAnnotations, dbGetAnnotations, dbGetGroup, dbGetAllSongs, dbGetJumps, dbSaveJumps, dbGetBookmarks, dbSaveBookmarks, dbGetSongView, dbSaveSongView, dbDeleteSongView, dbSavePageView, dbGetPageView, dbGetAllPageViews, dbDeletePageView, dbDeleteAllPageViews } from '../db.js';
import { renderPage, renderPageRegion, getPageWidthHeight, getPageCount, readBarNumbers, readPageTextNumbers } from '../pdf.js';
import { ocrDigitsFromCanvas, ocrDigitsPerCell, binarizeCanvas, findDigitClusters, cropCanvas, inkBox, normalizeForOcr } from '../ocrDigits.js';
import { detectBarlines, detectPageSystems } from '../barLines.js';
import { detectMultiRests } from '../multiRest.js';

import { analyzeContent } from '../contentBounds.js';
import { planStretch } from '../pageStretch.js';
// share.js (pdf-lib + zip) se načítá až při exportu — jinak by ~0,5 MB
// leželo v hlavním bundlu a zpomalovalo start čtečky.

const props = defineProps({ id: { type: String, required: true } });
const router = useRouter();

// Skupina (setlist) — pokud je otevřeno přes skupinu, umožní plynulý přechod mezi notami
const group = ref(null);        // { id, name, songIds: [] }
const groupSongs = ref([]);     // načtené noty ve skupině (v pořadí)
const groupIndex = ref(-1);     // index aktuální noty ve skupině

const viewerEl = ref(null);
const barEl = ref(null);       // horní lišta (měříme její výšku → vejde se stránka pod ni)
const pageAreaEl = ref(null);  // oblast stránky pod lištou (z ní se počítá fit na šířku/výšku)
const canvasEl = ref(null);
const layerSvgEl = ref(null);
const thumbStripEl = ref(null);

const song = reactive({ data: null, name: '', fileName: '', id: props.id });

const totalPages = ref(0);
const currentPage = ref(0); // 0-based, INDEX DO PDF (viz hiddenPages — číslování se může lišit)
const loading = ref(true);  // loading overlay při prvním načtení / přechodu mezi skladbami
const zoom = ref(1.0);     // výchozí zoom 100 % (1 = fit šířce)
const rot = ref(0);        // otočení stránky ve stupních (libovolný úhel, kladné = vpravo)
// Uložené výchozí zobrazení SKLADBY (globální): { zoom, panX, panY, rot }
// null = nic uloženo → fit 100 %, bez posunu, bez rotace
const songView = ref(null);
const songZoom = ref(1.0); // odvozeně: uložený výchozí zoom skladby (fallback 1.0)
// True, když má aktuální skladba nastavený (uložený) výchozí pohled
const hasSavedZoom = ref(false);
// Uložená zobrazení JEDNOTLIVÝCH stránek: Map(pageIdx -> {zoom,panX,panY,rot,manual}).
// Mají přednost před globálním nastavením skladby (Jan: „v případě vycentrování prioritu").
const pageViews = reactive(new Map());
const hasSavedPageView = ref(false);
const panX = ref(0);        // posun stránky (dvouprstý pan)
const panY = ref(0);

// --- Hláška o uložení (toast) ---
// Uložení výchozího zobrazení se musí uživateli POTVRDIT: tlačítko se sice
// vybarví, ale to říká jen „něco je uložené" — při dalším stisku z něj
// nepoznáš, že se uložil nový stav. Hláška se ukazuje až PO skutečném zápisu
// do IndexedDB (await výše), takže nemůže lhát o neuloženém stavu.
const toast = ref('');
let toastTimer = null;
// `ms = 0` = hláška NEZMIZÍ sama — používá se pro „pracuji…“, které se nahradí
// výsledkem. Bez toho „Čtu číslo z obrázku…“ po 2,2 s zmizelo a uživatel koukal
// na prázdno, i když OCR ještě běželo (Jan: „výsledek až při dalším pokusu“).
function showToast(msg, ms = 2200) {
  toast.value = msg;
  if (toastTimer) { clearTimeout(toastTimer); toastTimer = null; }
  if (!ms) return;
  toastTimer = window.setTimeout(() => { toast.value = ''; }, ms);
}

const annotMode = ref(false);
// Režim ČÍSLOVÁNÍ TAKTŮ (vlastní tlačítko v liště): zapíná anotační vrstvu
// (aby šel dotyk zachytit), ale NECHÁVÁ zavřený velký anotační panel — na
// notách tak zůstane jen malé okno s číslem, krokem a lupou.
const barnumMode = ref(false);
function toggleBarnum() {
  if (barnumMode.value) {
    barnumMode.value = false;
    annotMode.value = false;      // číslování bylo jediný důvod anotace
    tool.value = 'pencil';        // ať se okno číslování neobjeví v anotaci
    // Jednorázové režimy okna číslování skončily s ním (jinak by po návratu
    // do číslování zůstala zapnutá lupa/Výběr indexu a kreslení by nic nedělalo).
    barSelArmed.value = false; barFillArmed.value = false; barInsertArmed.value = false;
    showTopBar();                 // zavření číslování vrací horní lištu
    return;
  }
  jumpMode.value = false; bookmarkMode.value = false; mkPanelOpen.value = false;
  sliderOpen.value = false; zoomPanelOpen.value = false; rotPanelOpen.value = false;
  pagesPanelOpen.value = false; pagesListOpen.value = false; prefsPanelOpen.value = false;
  sharePanelOpen.value = false;
  annotMode.value = true;         // vrstva musí přijímat dotyk
  barnumMode.value = true;
  tool.value = 'barnumber';
  // Každé otevření číslování začíná s VYPNUTÝM vkládáním — aby okno samo
  // nevkládalo čísla do not (Jan, listopad 2026).
  barInsertArmed.value = false;
  // Skok na takt je v tomhle okně, takže index taktů z textové vrstvy PDF musí
  // být načtený (u skenů nic nenajde — platí vložená čísla).
  ensurePdfBars();
  // Lišta pryč — v číslování zakrývala horní takty (Jan, Nov 2026).
  barHidden.value = true;
  try { localStorage.setItem('topbarHidden', '1'); } catch (e) {}
}
const tool = ref('pencil');
const activeItem = ref(null);
// Notové nástroje (dřív kategorie „Značky“) se schovávají pod jedno tlačítko
// s ikonou noty; řádek se rozbalí až po kliknutí.
const NOTA_TOOLS = ['crescendo', 'decrescendo', 'dynamic', 'mark', 'note'];
const notaGroupOpen = ref(false);
const isNotaTool = computed(() => NOTA_TOOLS.includes(tool.value));
function toggleNotaGroup() {
  // Skupina se chová jako NÁSTROJ, ne jako pouhé rozbalovací tlačítko
  // (Jan, Nov 2026: „při kliknutí na nástroj Značky se tlačítko vůbec nevybarví,
  // nástroje se chovají, jak kdybych byl stále na tužce“). Klepnutí proto řádek
  // rozbalí A ZÁROVEŇ vybere Značky; zavřené tlačítko ukončí režim (zpět tužka).
  if (notaGroupOpen.value && isNotaTool.value) { setTool('pencil'); return; }
  setTool(NOTA_TOOLS.includes(tool.value) ? tool.value : 'mark');
}

// Rozšířené anotace
// DVĚ palety:
//  - Tužka (a text/dynamika): syté, tmavší odstíny — mají držet na bílém papíře
//    jako inkoust (Jan: „barvy jsou příliš jemné a splývají").
//  - Zvýrazňovač: světlé, KŘIKLAVÉ barvy — zvýrazňovač má být vidět na první
//    pohled a přes multiply má jen podbarvit noty, ne je přebarvit (Jan).
// Pořadí odstínů je v obou paletách stejné, takže se dá přebarvovat podle indexu.
const PEN_COLORS = ['#111111', '#c0392b', '#e8a300', '#e8622a', '#2e8b57', '#1f6fd0', '#d4a017', '#d81b7a', '#0f3d6e'];
const HL_COLORS  = ['#fff200', '#ff5252', '#7bff3d', '#ff8ad8', '#3dffa0', '#4fd8ff', '#ffb300', '#c77dff', '#00e5ff'];
// Paleta podle nástroje — v panelu se ukáže ta správná
const colors = computed(() => tool.value === 'highlighter' ? HL_COLORS : PEN_COLORS);
// Stará jemná paleta → nové barvy. Klíčem je původní odstín; hodnota je nová
// barva PRO TUŽKU. Zvýrazňovač má vlastní mapu (HL_UPGRADE) a přebarvuje se jí.
const COLOR_UPGRADE = {
  '#1a1a1a': '#111111',
  '#c05a4a': '#c0392b',
  '#e5d7a6': '#e8a300',
  '#f2c4b6': '#e8622a',
  '#bcd3b6': '#2e8b57',
  '#a8c4e0': '#1f6fd0',
  '#e5c9a8': '#d4a017',
  '#d9b6d9': '#d81b7a',
  '#1a2a4a': '#0f3d6e',
};
// Zvýrazňovač: z jakékoli dřívější barvy (stará jemná i nová sytá tužková) na
// křiklavou. Index v paletě drží odstín, takže modrá zůstane modrá.
const HL_UPGRADE = {};
[...Object.keys(COLOR_UPGRADE), ...Object.values(COLOR_UPGRADE)].forEach((old, i) => {
  HL_UPGRADE[old] = HL_COLORS[i % HL_COLORS.length];
});
HL_UPGRADE['#111111'] = HL_COLORS[0];
// Přepíše uloženou barvu na novou. Zvládne i 8znakový zápis s alfou
// (zvýrazňovač dřív ukládal 'RRGGBB80') — u zvýrazňovače se alfa zahodí úplně,
// protože průhlednost nahrazuje multiply.
function upgradeColor(color, isHighlighter) {
  if (!color || typeof color !== 'string') return color;
  const base = color.slice(0, 7).toLowerCase();
  const map = isHighlighter ? HL_UPGRADE : COLOR_UPGRADE;
  return map[base] || base;
}
// Přebarví všechny existující anotace (idempotentní — klidně opakovaně).
// Zvýrazňovač se mapuje svou paletou, ostatní nástroje tužkovou.
function upgradeAnnotationColors() {
  let changed = false;
  for (const it of annotations.value.items) {
    if (!it || typeof it.color !== 'string') continue;
    const next = upgradeColor(it.color, it.tool === 'highlighter');
    if (next !== it.color) { it.color = next; changed = true; }
  }
  return changed;
}
// Zbytky po gumě: kus tahu s JEDINÝM bodem se vykresluje jako puntík (viz
// `pathD`) a v notách vypadá jako „podivný bod“ uprostřed stránky. Kreslení
// vždy uloží aspoň 2 body (pointerdown + pointerup), takže 1-bodový tah může
// vzniknout jen mazáním — při načtení se proto zahodí.
function dropDanglingStrokeDots() {
  const before = annotations.value.items.length;
  annotations.value.items = annotations.value.items.filter(it => {
    if (!isStroke(it)) return true;
    return (it.points || []).length >= 2;
  });
  return before - annotations.value.items.length;
}
// Noty vložené PŘED zrcadlením mají směr nožičky v klíči („ctvrt_d“). Nový zápis
// drží směr v `flipY` a klíč je vždy výchozí („_h“) — bez tohohle srovnání by se
// stará nota s nožičkou dolů po přepnutí zrcadlení otočila na „nahoru“.
// Idempotentní: po prvním průchodu už klíč „_d“ nemá.
function normalizeNoteFlips() {
  let changed = false;
  for (const it of annotations.value.items) {
    if (!it || it.tool !== 'note') continue;
    if (it.flipX == null) { it.flipX = false; changed = true; }
    if (it.flipY == null) { it.flipY = false; changed = true; }
    const k = String(it.text || '').trim().toLowerCase();
    if (/_d$/.test(k) && NOTE_DIR_SWAP[k]) {
      it.text = NOTE_DIR_SWAP[k];
      it.flipY = true;
      changed = true;
    }
  }
  return changed;
}
// Velikost pera: místo pevné řady čísel klasický select 1–50 px (Jan, Nov 2026:
// „vybírání z předem daného výběru čísel je omezující“).
const PEN_SIZE_MAX = 50;
const penSizes = Array.from({ length: PEN_SIZE_MAX }, (_, i) => i + 1);
const annotColor = ref('#111111'); // aktuální barva pera
const annotSize = ref(1);          // aktuální velikost pera (výchozí = nejmenší 1)
// Guma má VLASTNÍ poloměr (v px) — nesdílí ho s tloušťkou pera, aby „Poloměr 22"
// znamenalo opravdu 22 px a neměnilo se podle toho, jak silnou tužku zrovna
// máš. Ukládá se zvlášť, aby volba přežila reload.
const eraserSizes = Array.from({ length: 50 }, (_, i) => i + 1);   // panel: 1–50 px
const ERASER_RADII = [2, 4, 6, 8, 11, 15, 20, 26];                  // koláč: rozumné kroky
const eraserSize = ref(8);
// Rozbalovací seznam velikosti v panelu (vlastní, ne nativní <select>).
const sizeMenuOpen = ref(false);
const sizeValue = computed(() => (tool.value === 'eraser' ? eraserSize.value : annotSize.value));
const sizeList = computed(() => (tool.value === 'eraser' ? eraserSizes : penSizes));
function pickSize(n) {
  if (tool.value === 'eraser') setEraserSize(n);
  else annotSize.value = Math.min(PEN_SIZE_MAX, Math.max(1, Math.round(n)));
  sizeMenuOpen.value = false;
}
watch(tool, () => { sizeMenuOpen.value = false; });
try {
  const es = Number(localStorage.getItem('noty.eraserSize'));
  if (Number.isFinite(es) && es >= 1 && es <= 50) eraserSize.value = Math.round(es);
} catch (e) { /* nevadí */ }
function setEraserSize(n) {
  const v = Math.min(50, Math.max(1, Math.round(Number(n) || 1)));
  eraserSize.value = v;
  try { localStorage.setItem('noty.eraserSize', String(v)); } catch (e) { /* nevadí */ }
}
const annotOpacity = ref(100);     // aktuální opacity tahu v % (100 = plné krytí)
const annotCollapsed = ref(false); // anotační panel sbalený (jen přepínač)
const editingAnnotationId = ref(null); // id anotace (text/dynamika), jejíž text se právě edituje
const annotTextDraft = ref('');     // rozpisy textu při editaci
const editingId = ref(null);        // id vybrané textové/dynamické anotace pro lištu úprav

// --- Barva textu a rámeček — volba se nastavuje přímo v dialogu (Jan, Oct 2026)
// Jan: „Taky bych přidal možnost vybírat barvu textu přímo ve stejném okně, jak
// teď vybíráme velikost a způsob vložení." Volí se pro DALŠÍ vložený text a volba
// se PAMATUJE (localStorage), stejně jako velikost — uživatel si text nastaví
// jednou a další se vkládá rovnou tak.
const textColor = ref('#111111');    // barva, se kterou se vloží další text
const textColorDraft = ref('#111111'); // hodnota v dialogu (uloží se až potvrzením)
const textBorder = ref(false);       // má další text hranatý rámeček?
const textBorderDraft = ref(false);  // hodnota v dialogu (uloží se až potvrzením)
// Velikost (odstup) a styl rámu — Jan: „velikost a styl rámečku by měl být taky
// na výběr“. Drafty se propíšou do „dalšího textu“ až potvrzením dialogu.
const textBorderWidth = ref(6);
const textBorderWidthDraft = ref(6);
const textBorderStyle = ref('solid');
const textBorderStyleDraft = ref('solid');
function loadTextStyle() {
  try {
    const c = localStorage.getItem('noty.textColor');
    if (c) { textColor.value = c; textColorDraft.value = c; }
    const b = localStorage.getItem('noty.textBorder') === '1';
    textBorder.value = b; textBorderDraft.value = b;
    const bw = Number(localStorage.getItem('noty.textBorderWidth'));
    if (TEXT_BORDER_WIDTHS.includes(bw)) { textBorderWidth.value = bw; textBorderWidthDraft.value = bw; }
    const bs = localStorage.getItem('noty.textBorderStyle');
    if (TEXT_STYLE_MAP[bs]) { textBorderStyle.value = bs; textBorderStyleDraft.value = bs; }
  } catch (e) { /* soukromý režim prohlížeče — jede se s výchozí */ }
}
function saveTextStyle() {
  try {
    localStorage.setItem('noty.textColor', textColor.value);
    localStorage.setItem('noty.textBorder', textBorder.value ? '1' : '0');
    localStorage.setItem('noty.textBorderWidth', String(textBorderWidth.value));
    localStorage.setItem('noty.textBorderStyle', textBorderStyle.value);
  } catch (e) { /* viz výše */ }
}
// Náhled v dialogu kreslí STEJNOU geometrií jako rámeček na stránce — jinak by
// uživatel viděl jiný tvar, než jaký se opravdu vloží. Velké velikosti se
// zmenšují transformem, aby neroztlačily dialog (poměr zůstává).
const _previewMetrics = (() => {
  if (typeof document === 'undefined') return null;
  try { return document.createElement('canvas').getContext('2d'); } catch (e) { return null; }
})();
const _previewWidthCache = new Map();
function previewTextWidth(text, size) {
  const key = size + '|' + text;
  if (_previewWidthCache.has(key)) return _previewWidthCache.get(key);
  let w = text.length * size * TEXT_ADV_EM;
  if (_previewMetrics) {
    try {
      _previewMetrics.font = size + 'px system-ui, sans-serif';
      const m = _previewMetrics.measureText(text);
      if (m.width) w = m.width;
    } catch (e) { /* zůstane odhad */ }
  }
  _previewWidthCache.set(key, w);
  return w;
}
const textPreviewStyle = computed(() => {
  const s = textSizeDraft.value;
  const txt = annotTextDraft.value || 'Aa';
  const w = previewTextWidth(txt, s);
  const h = _fontHeight(s);
  const pad = TEXT_BORDER_WIDTHS.includes(textBorderWidthDraft.value) ? textBorderWidthDraft.value : 6;
  const side = Math.max(w, h) + pad * 2;
  const scale = Math.min(1, 48 / Math.max(side, s));
  const st = { fontSize: s + 'px', color: textColorDraft.value, lineHeight: 1 };
  if (scale < 1) st.transform = 'scale(' + scale.toFixed(3) + ')';
  if (textBorderDraft.value) {
    const m = TEXT_STYLE_MAP[textBorderStyleDraft.value] || TEXT_STYLE_MAP.solid;
    st.width = side + 'px';
    st.height = side + 'px';
    st.boxSizing = 'border-box';
    st.display = 'flex';
    st.alignItems = 'center';
    st.justifyContent = 'center';
    st.border = '1.5px ' + (m.dash ? (textBorderStyleDraft.value === 'dotted' ? 'dotted' : 'dashed') : 'solid')
                + ' ' + textColorDraft.value;
  }
  return st;
});

// --- Velikost textu PŘED vložením (Jan, Oct 2026) ------------------------
// Jan: „Uživatel nemá možnost vybrat velikost písma. Může ji upravit až po
// vložení pomocí nástroje ‚ruka‘. Měla by být možnost tento text nastavit ještě
// před vložením. A po vložení by na vložený text měl být rovnou aplikovaný
// nástroj ‚ruka‘, aby mohl hned manipulovat s vloženým prvkem.“
// Volba se PAMATUJE (localStorage) — uživatel si velikost poznámek nastaví jednou
// a další text se vkládá rovnou v ní, ne pořád „naslepo“ z výchozí hodnoty.
const TEXT_SIZE_MIN = 10, TEXT_SIZE_MAX = 120;
const textSize = ref(20);           // velikost, se kterou se vloží další text
const textSizeDraft = ref(20);      // hodnota v dialogu (uloží se až potvrzením)
// Text, který se právě otevřel rukou (existující prvek) — dialog musí ukázat
// JEHO velikost, ne tu připravenou pro nový text (viz editText).
const editingTextSize = ref(null);
function clampTextSize(v) {
  const n = Math.round(Number(v) || 0);
  return Math.min(TEXT_SIZE_MAX, Math.max(TEXT_SIZE_MIN, n || 20));
}
function loadTextSize() {
  try {
    const raw = localStorage.getItem('noty.textSize');
    if (raw != null) { const v = clampTextSize(raw); textSize.value = v; textSizeDraft.value = v; }
  } catch (e) { /* soukromý režim prohlížeče — jede se s výchozí */ }
}
function saveTextSize() {
  try { localStorage.setItem('noty.textSize', String(textSize.value)); } catch (e) { /* viz výše */ }
}
// Krok pro tlačítka ± — JEDNA konstanta pro celou čtečku (Jan, Oct 2026):
// „Velikost textu se tlačítkem + mění pokaždé jinak. Jednou po 3 bodech, někdy
// po 2, někdy po 4… Potřebuji nějaký konzistentní způsob. Třeba po 3 bodech."
// Dřív se krok odvozoval z aktuální velikosti (2 / 5 / 10), takže se s každým
// stiskem měnil — uživatel neměl šanci odhadnout, o kolik text zvětší.
const TEXT_SIZE_STEP = 3;
function bumpTextSize(dir) {
  textSizeDraft.value = clampTextSize(textSizeDraft.value + dir * TEXT_SIZE_STEP);
}

// --- ČÍSLA TAKTŮ (nástroj, Nov 2026) --------------------------------------
// Jan: „Ve spoustě not chybí čísla taktů. Číslování udělej jako nástroj pomocí
// nového tlačítka.“ Záměrně to NENÍ automatický dopočet z osnov: ten funguje
// jen u vektorových PDF a u skenů se nedá ověřit, kdežto ruční nástroj je
// přesný všude a čísel je na stránce jen pár (jedno na začátek systému).
// Číslo se ukládá jako BĚŽNÁ textová anotace s příznakem `barNum` — díky tomu
// se s ním dá hýbat, přepsat i smazat rukou a vypálí se do PDF stejně jako text.
const BAR_SIZE_MIN = 8, BAR_SIZE_MAX = 72, BAR_SIZE_STEP = 2;
const barNext = ref(1);      // číslo, které vloží příští klepnutí
const barSize = ref(16);     // velikost čísla (menší než běžný text — čísla taktů jsou drobná)
// KROK (Jan, Nov 2026): každý systém má jiný počet taktů, a číslovat každý takt
// ručně je otrava. Krok = o kolik se „Další“ zvýší po vložení jednoho čísla,
// takže se číslo dává jen na začátek každého systému (krok 4 → 1, 5, 9, 13…).
const BAR_STEP_MIN = 1, BAR_STEP_MAX = 64;
const barStep = ref(1);
// VÝŠKA ČÍSLA NAD OSNOVOU (Jan, listopad 2026): „většinou je to moc nízko,
// nalepené na osnovu, chtělo by to mít nad tím kontrolu“. Dočíslování sedí
// číslem 2 b nad horní linkou systému (a výš, když tam koliduje text); tenhle
// posun se k tomu PŘIČTE, takže uživatel může čísla zvednout, aniž by musel
// přepisovat detekci. 0 = výchozí chování. Drží se v localStorage.
const BAR_LIFT_MAX = 60, BAR_LIFT_STEP = 2;
const barLift = ref(0);
function clampBarLift(v) {
  const n = Math.round(Number(v) || 0);
  return Math.min(BAR_LIFT_MAX, Math.max(0, n));
}
// SKRYTÁ ČÍSLA (Jan, Nov 2026): u not, kde jsou čísla taktů už VYTISKNUTÁ, by
// se ruční číslo na papíře zdvojilo. Skryté číslo se nekreslí (jen v režimu
// Ruka), ale do indexu pro skok na takt patří stejně jako viditelné.
const barNumsHidden = ref(false);
function toggleBarNumsHidden() {
  barNumsHidden.value = !barNumsHidden.value;
  saveBarStyle();
}
// Náhled obdélníku při označování taktu/systému (ref px vrstvy).
const barDragRect = ref(null);
// Meze tahu, od kterých se počítá „tažení“ (menší = klepnutí s chvěním prstu).
// Od kolika px se tah počítá jako OZNAČENÍ obdélníkem. Jan (Nov 2026) chce
// primárně ťuknutí na roh systému, takže práh je vyšší — chvění prstu při
// ťuknutí nesmí skončit v režimu obdélníku.
const BAR_DRAG_MIN = 24;
// Kde číslo v obdélníku sedí (Jan, Nov 2026: „umisťují se příliš vysoko nad
// osnovu, dal bych je blíž“). Dřív se kreslilo účařím NA horní hranu obdélníku,
// takže když obdélník začínal kus nad systémem, číslo viselo vysoko. Teď platí:
// HORNÍ OKRaj čísla (kapitálková výška) = horní hrana obdélníku, číslo tedy
// sedí v levém horním rohu označené plochy — přesně tam, kam uživatel táhl.
// 0,72 = kapitálková výška číslic u system-ui (naměřeno canvasem).
const BAR_INK_TOP = 0.72;
// Dolazení proti levému hornímu rohu obdélníku (Jan, Nov 2026: „o malý kousíček
// výš a hlavně více doprava — číslo začíná lehce před osnovou, mělo by být
// zarovno s osnovou“). Uživatel táhne obdélník kousek PŘED osnovu, takže číslo
// pak začínalo před ní. Odsazení doprava (podíl velikosti čísla) ho srovná
// s začátkem osnovy; nahoru jen 2 px, víc ne (aby neviselo nad obdélníkem).
const BAR_INK_LEFT = 0.35;
const BAR_UP = 2;
// BODOVÉ vložení (Jan, Nov 2026): „uživatel bodově ťukne na levý horní roh
// systému a číslo se umístí nad něj — horizontálně zarovno s bodem, vertikálně
// několik pixelů nad bod.“ Číslo tedy sedí účařím `BAR_TAP_GAP` px NAD místem
// ťuknutí a začíná přesně na jeho x (text-anchor=start).
// Jan (Nov 2026): „Čísla taktů dáme ještě o trošičku výš vůči vybranému bodu.“
// 6 → 10 px (při velikosti 16 je to ~čtvrtina výšky číslice, víc už by viselo).
const BAR_TAP_GAP = 10;
// Číslo se nesmí dostat mimo VIDITELNOU plochu — jinak se ořízne
// (Jan: „místo 177 je vidět jen 77“). Vrstva má viewBox = cropBox, takže když
// je zapnutý rám (ořez okrajů), platí hranice cropBoxu, ne 0! Anotace položená
// s x < cropBox.x se vykreslí mimo viewBox a ořízne se.
const BAR_MIN_X = 2;
function barClampX(x) {
  const cb = cropBox.value;
  const left = Math.max(BAR_MIN_X, cb.x + 2);
  const right = Math.max(left, cb.x + cb.w - 90);   // ať se vejde i „177“
  return Math.max(left, Math.min(x, right));
}
function barClampY(y, size) {
  const cb = cropBox.value;
  const top = Math.max(1, cb.y + size);             // ať číslo není nad viewBoxem
  const bottom = Math.max(top, cb.y + cb.h - 4);
  return Math.max(top, Math.min(y, bottom));
}
let _barDrag = null;
function clampBarStep(v) {
  const n = Math.round(Number(v) || 0);
  return Math.min(BAR_STEP_MAX, Math.max(BAR_STEP_MIN, n || 1));
}
function clampBarSize(v) {
  const n = Math.round(Number(v) || 0);
  return Math.min(BAR_SIZE_MAX, Math.max(BAR_SIZE_MIN, n || 16));
}
function loadBarStyle() {
  try {
    const s = Number(localStorage.getItem('noty.barSize'));
    if (s) barSize.value = clampBarSize(s);
    // „Další“ číslo je PER SKLADBA (Jan, Nov 2026: „číslo se přenáší mezi
    // skladbami, dám jinou skladbu a zůstane 178 z minula“) — načítá se
    // v loadBarNextForSong(), tady se neřeší.

    const st = Number(localStorage.getItem('noty.barStep'));
    if (st > 0) barStep.value = clampBarStep(st);
    const lf = Number(localStorage.getItem('noty.barLift'));
    if (lf >= 0 && Number.isFinite(lf)) barLift.value = clampBarLift(lf);
    barNumsHidden.value = localStorage.getItem('noty.barHidden') === '1';
  } catch (e) { /* soukromý režim — jede se s výchozími hodnotami */ }
}
function saveBarStyle() {
  try {
    localStorage.setItem('noty.barSize', String(barSize.value));
    localStorage.setItem('noty.barStep', String(barStep.value));
    localStorage.setItem('noty.barLift', String(barLift.value));
    localStorage.setItem('noty.barHidden', barNumsHidden.value ? '1' : '0');
  } catch (e) { /* viz výše */ }
}
function bumpBarSize(dir) {
  barSize.value = clampBarSize(barSize.value + dir * BAR_SIZE_STEP);
  saveBarStyle();
}
function bumpBarLift(dir) {
  barLift.value = clampBarLift(barLift.value + dir * BAR_LIFT_STEP);
  saveBarStyle();
}
// Klíč počítadla je vázaný na skladbu — každá skladba začíná svým číslem
// (a po otevření jiné skladby tam nesmí zůstat číslo z minulé).
function barNextKey(id) { return 'noty.barNext.' + (id || 'x'); }
function loadBarNextForSong() {
  let n = 1;
  let last = 0;
  try {
    const v = Number(localStorage.getItem(barNextKey(song.id)));
    if (v > 0) n = Math.round(v);
    const l = Number(localStorage.getItem(barLastKey(song.id)));
    if (l > 0) last = Math.round(l);
  } catch (e) { /* soukromý režim */ }
  barNext.value = n;
  barLast.value = last;
}
function saveBarNext() {
  try { localStorage.setItem(barNextKey(song.id), String(barNext.value)); } catch (e) { /* viz výše */ }
}
function bumpBarNext(dir) {
  // Krokem se hýbe i „+“/„−“ u dalšího čísla — jinak by u systému po 4 taktech
  // tlačítko skočilo jen o 1 a muselo by se to doťukávat.
  barNext.value = Math.max(1, barNext.value + dir * barStep.value);
  saveBarNext();
}
// POSLEDNÍ VLOŽENÉ ČÍSLO (Jan, Dec 2026): „Když mám krok 2 a je tam takt 45
// (ten co má následovat) a krok změním na 3, tak okamžitě dojde ke změně taktu
// na 46.“ Aby to šlo, musí appka vědět, od kterého čísla se „Další“ odvíjí.
// Drží se per skladba; 0 = od otevření skladby se ještě nečíslovalo (pak se
// „Další“ při změně kroku NEPŘEPOČÍTÁVÁ — ručně zadaný začátek, např. 37,
// musí zůstat 37).
const barLast = ref(0);
function barLastKey(id) { return 'noty.barLast.' + (id || 'x'); }
function saveBarLast() {
  try { localStorage.setItem(barLastKey(song.id), String(barLast.value)); } catch (e) { /* soukromý režim */ }
}
// Jediná cesta, kterou se krok mění — jinak by se na přepočet zapomnělo
// v jednom ze dvou volání (tlačítka „+“/„−“ a ruční přepis pole).
function applyBarStep(v) {
  const next = clampBarStep(v);
  const old = barStep.value;
  if (next === old) return;
  barStep.value = next;
  // Přepočet „Dalšího“: poslední vložené číslo + NOVÝ krok. Podmínka
  // `barNext === barLast + old` pozná, že „Další“ je skutečně dopočítané
  // z posledního vložení a ne ručně přepsané / posunuté tlačítkem.
  const last = barLast.value;
  if (last > 0 && barNext.value === last + old) {
    barNext.value = Math.max(1, last + next);
    saveBarNext();
  }
  saveBarStyle();
}
function bumpBarStep(dir) {
  applyBarStep(barStep.value + dir);
}
function setBarStep(v) {
  applyBarStep(v);
}
// „Další číslo“ jde i přepsat ručně (skladba začíná na stránce taktem 37).
// Ruční přepis = nový začátek, takže se zahodí stopa posledního vloženého
// čísla: změna kroku pak „Další“ nepřepočítává (jinak by se 37 pootočilo).
// Přepis STEJNÉ hodnoty (synchronizace polí z DOM před vložením) stopu nemaže.
function setBarNext(v) {
  const n = Math.round(Number(v) || 0);
  const val = Math.max(1, n || 1);
  if (val !== barNext.value) { barLast.value = 0; saveBarLast(); }
  barNext.value = val;
  saveBarNext();
}
// ⚠️ POLE SE APLIKUJÍ AŽ NA `change` (= blur) A TEN U ŤUKNUTÍ NA PLÁTNO DORAZÍ
// POZDĚJI NEŽ VLOŽENÍ. Jan (Nov 2026): „Když změním krok číslování, tak se změny
// projeví vždy až na druhé vložení. Když změním z 6 na 8, tak číslo po změně se
// posune stále jen o 6, a až to další o 8.“ Přesně toto: pointerdown na plátně
// vloží číslo dřív, než prohlížeč stihne vyhodit `change` z opuštěného pole, takže
// se použil STARÝ krok. Řešení není další vazba na událost, ale přečtení polí
// z DOM PŘED vložením — funguje pro ťuknutí i pro tažení obdélníku.
function syncBarFieldsFromDom() {
  const p = document.querySelector('.barnum-panel');
  if (!p) return;
  const ins = p.querySelectorAll('.bn-input');
  if (ins[0] && ins[0].value !== '') setBarNext(ins[0].value);
  if (ins[1] && ins[1].value !== '') setBarStep(ins[1].value);
}
// SMAZÁNÍ ČÍSLOVÁNÍ JEN NA TÉTO STRÁNCE (Jan, listopad 2026: „ještě bychom
// mohli přidat tlačítko Smazat číslování pro tuto stránku“). Stejná dvouklepnutá
// pojistka jako u celé skladby; maže jen `barNum` anotace aktuální stránky,
// ostatní poznámky i čísla na jiných stránkách zůstávají. Počítadlo „Další“ se
// nemění (uživatel může chtít pokračovat od jiného čísla).
const barClearPageArmed = ref(false);
let barClearPageTimer = null;
function disarmBarClearPage() {
  barClearPageArmed.value = false;
  if (barClearPageTimer) { clearTimeout(barClearPageTimer); barClearPageTimer = null; }
}
function clearPageBarNums() {
  const page = currentPage.value;
  const onPage = annotations.value.items.filter(it => it.barNum && it.page === page);
  if (!barClearPageArmed.value) {
    barClearPageArmed.value = true;
    if (barClearPageTimer) clearTimeout(barClearPageTimer);
    barClearPageTimer = setTimeout(disarmBarClearPage, 4000);
    showToast(onPage.length
      ? `Klepni znovu — smaže ${onPage.length} čísel taktů na stránce ${page + 1}`
      : `Na stránce ${page + 1} nejsou vložená čísla taktů`);
    return;
  }
  disarmBarClearPage();
  if (!onPage.length) { showToast('Nebylo co smazat'); return; }
  pushHistory();
  annotations.value.items = annotations.value.items.filter(it => !(it.barNum && it.page === page));
  saveAnnotations();
  nextTick(() => measureTexts());
  showToast(`Smazáno ${onPage.length} čísel taktů na stránce ${page + 1}`);
}
// SMAZÁNÍ ČÍSLOVÁNÍ V CELÉM SOUBLU (Jan, Nov 2026). Maže jen anotace s `barNum`
// na VŠECH stránkách skladby — ostatní poznámky zůstávají. Dvě klepnutí (první
// „nabije“, druhé do 4 s maže), stejný vzor jako tovární reset zobrazení;
// nativní confirm() v PWA nechceme. Počítadlo „Další“ se NEMĚNÍ — uživatel může
// chtít přečíslovat od jiného taktu, než od jedničky.
const barClearArmed = ref(false);
let barClearTimer = null;
function disarmBarClear() {
  barClearArmed.value = false;
  if (barClearTimer) { clearTimeout(barClearTimer); barClearTimer = null; }
}
function clearAllBarNums() {
  if (!barClearArmed.value) {
    barClearArmed.value = true;
    if (barClearTimer) clearTimeout(barClearTimer);
    barClearTimer = setTimeout(disarmBarClear, 4000);
    const n = annotations.value.items.filter(it => it.barNum).length;
    showToast(n ? `Klepni znovu — smaže ${n} čísel taktů` : 'V této skladbě nejsou vložená čísla taktů');
    return;
  }
  disarmBarClear();
  const before = annotations.value.items.length;
  pushHistory();
  annotations.value.items = annotations.value.items.filter(it => !it.barNum);
  const removed = before - annotations.value.items.length;
  saveAnnotations();
  nextTick(() => measureTexts());
  showToast(removed ? `Smazáno ${removed} čísel taktů v celé skladbě` : 'Nebylo co smazat');
}
// ZPĚT přímo v panelu čísel (Jan: „ať kvůli každé chybě nemusí zapínat anotační
// okno a pak se vracet“). Je to stejné undo jako v anotacích, ale navíc vrátí
// počítadlo na nejnižší odebrané číslo — jinak by po mýlce zůstalo poskozené
// a uživatel by musel „Další“ přepisovat ručně.
function undoBarNum() {
  if (!canUndo.value) { showToast('Není co vrátit'); return; }
  const before = annotations.value.items.filter(x => x && x.barNum);
  undoAnnot();
  const afterIds = new Set(annotations.value.items.map(x => x.id));
  const removed = before.filter(x => !afterIds.has(x.id));
  if (removed.length) {
    const nums = removed.map(x => parseInt(String(x.text || ''), 10)).filter(n => Number.isFinite(n) && n > 0);
    if (nums.length) {
      barNext.value = Math.min(...nums);
      // Po vrácení není jasné, co bylo „poslední vložené“ — stopa se zahodí,
      // aby změna kroku „Další“ nepřepočítala z nesmyslného základu.
      barLast.value = 0;
      saveBarLast();
      saveBarNext();
    }
  }
  nextTick(() => measureTexts());
  showToast(removed.length
    ? `Zpět — odebráno ${removed.length} čísel, další je ${barNext.value}`
    : 'Zpět');
}
// LUPA na VYTIŠTĚNÁ čísla (Jan, Nov 2026): „Nešla by přidat funkce (tlačítko lupy
// v okně pro číslování taktů), že bych klikl do oblasti, kde se vyskytuje
// vytištěné číslo v originálním PDF a appka by v té oblasti (± 50px) sama našla
// číslo taktu a nastavila by mu neviditelný index pro skákání na takty?“
// Ano — jde to u PDF s TEXTOVOU vrstvou (noty z notačních programů). Sken bez
// textové vrstvy číslo nemá, tam appka řekne, ať ho vloží nástrojem 1.
// Radius je v bodech PDF (stejná soustava jako vrstva); 50 px na displeji při
// běžném zoomu ~ odpovídá 50 bodům, proto konstanta 50.
const BAR_PICK_RADIUS = 50;
const _pageNumsCache = new Map();       // 'songId:page' → čísla z textové vrstvy
// ⚠️ SOUSTAVA VRSTVY NENÍ PDF BODY. `cropBox` (a tedy viewBox anotační vrstvy)
// je v referenčních px, které jsou u reálných not VĚTŠÍ než body PDF (naměřeno
// u Mozarta: stránka 595 bodů → viewBox 760, měřítko 1,277). `toLayerCoords()`
// i anotace proto mluví v referenčních px, kdežto textová vrstva PDF a
// `renderPageRegion()` v bodech PDF. Bez převodu hledá lupa číslo o pár mm
// vedle a u skenu vyřízne úplně jiné místo — přesně to hlásil Jan
// („u žádného čísla se nepodařilo přečíst“).
const _layerScaleCache = new Map();
async function layerScale(page) {
  // Měřítko = referenční px CELÉ stránky / bod PDF. NESMÍ se počítat
  // z cropBox.w! Ta je u zapnutého RÁMU menší (výřez), takže měřítko vyšlo
  // 655,5/595,2 = 1,101 místo skutečných 760/595,2 = 1,277 — a každé klepnutí
  // se přepočetlo o desítky bodů vedle (naměřeno: klepnutí na číslo 9 na
  // 67,1/515,2 → „pdf 78,597“, lupa nenašla žádnou číslici a Dočíslování
  // hlásilo 0 čar). Bez rámu je cropBox.w = refW, proto se chyba neprojevila.
  const key = song.id + ':s:' + page + ':' + Math.round(refW.value || 0);
  if (_layerScaleCache.has(key)) return _layerScaleCache.get(key);
  let w = 0;
  try { w = (await getPageWidthHeight(song, page + 1)).width; } catch (e) { w = 0; }
  const s = w > 0 && refW.value > 0 ? refW.value / w : 1;
  _layerScaleCache.set(key, s);
  return s;
}
async function pageTextNumbers(pageNo) {
  const key = song.id + ':' + pageNo;
  if (_pageNumsCache.has(key)) return _pageNumsCache.get(key);
  const arr = await readPageTextNumbers(song, pageNo + 1);
  _pageNumsCache.set(key, arr);
  return arr;
}
function toggleBarPick() {
  if (tool.value === 'barpick') {
    setTool('barnumber');
    showToast('Lupa vypnuta — zase vkládáš čísla taktů');
    return;
  }
  // Lupa, Výběr indexu a obě Dočíslování jsou VZÁJEMNĚ VÝLUČNÉ — jinak zůstane
  // svítit víc tlačítek a dotyk dělá něco jiného, než uživatel čeká.
  barSelArmed.value = false; barFillArmed.value = false;
  setTool('barpick');
  showToast('Lupa: klepni na vytištěné číslo taktu — udělá z něj skrytý index');
}
// Poslední diagnostika OCR — hláška o neúspěchu ji ukáže uživateli, aby se
// „nepodařilo přečíst“ dalořešit z jednoho klepnutí (jinak se ladí naslepo).
let _lastBarOcr = null;
// Diagnostika POSLEDNÍHO KLEPNUTÍ, vypsaná přímo v panelu čísel. Hláška (toast)
// na tabletu uteče a dlouhý text se v ní láme — z panelu se dá udělat screenshot.
const barPickDiag = ref('');
// Nejednoznačné čtení lupy: dvě různá čísla z jednoho klepnutí (Jan: „v 90 %
// případů je jedno z těch dvou správné“). Tlačítka v panelu nechají uživatele
// vybrat — index se vloží na místo původního klepnutí.
const barPickChoice = ref(null);   // { nums:['15','153'], page, x, y }
let _lastBarChoice = null;         // poslední nabídka z OCR (pro pickPrintedBarNumber)
let _lastBarMap = '';              // kterým přepočtem klepnutí se nakonec četlo
let _lastBarOcc = null;   // odkud klepnutí přišlo (prst/pero) a v jakých souřadnicích
function _barPickDbg(info) {
  // Diagnostická stopa (jako __navdbg u dotyků) — bez ní je „lupa nic nenašla“
  try {
    const a = (window.__barPickDbg = window.__barPickDbg || []);
    a.push(info); if (a.length > 30) a.shift();
  } catch (e) { /* nevadí */ }
}
// Vloží skrytý index pro skok (barNum + hidden) — jedno místo pro textovou
// vrstvu i pro OCR, aby se obě cesty chovaly stejně (přepis duplicity, historie).
function addBarIndexRaw(page, n, x, y) {
  const pos = { x: Math.round(x), y: Math.round(y) };
  const items = annotations.value.items;
  const dup = items.find(it => it && it.barNum && it.page === page
    && Math.abs(Number(it.x) - pos.x) < 40 && Math.abs(Number(it.y) - pos.y) < 40);
  if (dup) {
    dup.text = String(n);
    delete dup.hidden;
  } else {
    items.push({
      id: crypto.randomUUID(), page,
      tool: 'text', barNum: true,
      text: String(n),
      size: clampBarSize(barSize.value),
      color: textColor.value,
      opacity: annotOpacity.value / 100,
      border: false,
      x: pos.x, y: pos.y,
    });
  }
}
function addBarIndex(page, n, x, y, src) {
  const pos = { x: Math.round(x), y: Math.round(y) };
  const items = annotations.value.items;
  const dup = items.find(it => it && it.barNum && it.page === page
    && Math.abs(Number(it.x) - pos.x) < 40 && Math.abs(Number(it.y) - pos.y) < 40);
  pushHistory();
  addBarIndexRaw(page, n, x, y);
  saveAnnotations();
  nextTick(() => measureTexts());
  _barPickDbg({ added: n, src, x: pos.x, y: pos.y });
  showToast(`${src === 'ocr' ? 'Z obrázku přečteno' : 'Nalezeno'} ${n} — skrytý index pro skok ${dup ? 'přepsán' : 'přidán'}`);
}
// OCR ze SKENU: vyřízne okolí klepnutí z PDF plátna ve vysokém rozlišení, najde
// v něm SHLUK ČÍSLIC (souvislé komponenty výšky písmen) a teprve ten nechá
// přečíst lokálním tesseractem (jen číslice). Vrací číslo taktu nebo null.
//
// PROČ SEGMENTACE (Jan, Nov 2026: „místo 9 to přečetlo 19“):
// dřív se OCR pustilo na široký výřez 48×22 bodu kolem klepnutí. Jenže nalevo
// od čísla taktu stojí svorka systému a začátek osnov — tesseract si z těch
// svislic udělá „1“ a z devítky bylo 19 (naměřeno i „4“ s jistotou 58).
// Komponenty výšky 3–12 bodu a šířky do 12 bodu jsou číslice; svislé taktové
// čáry a vodorovné linky osnov tím vypadnou. Naměřeno na reálném skenu
// (Mozart, 6 čísel): s oknem kolem nalezeného shluku 9/75, 15/96, 18/90,
// 42/93, 47/95, 52/96 — všechna správně.
const OCR_REGION_W = 100;   // body PDF — okolí klepnutí, kde se číslice hledají
const OCR_REGION_H = 70;
const OCR_PPT = 12;         // PIXELY canvasu na PDF bod (nezávisle na dpr)
// Poslední vykreslení stránky: který výřez v BODECH PDF je na plátně vidět.
// Je to NEZÁVISLÝ zdroj pravdy pro přepočet klepnutí → PDF body (SVG matice
// se na některých zařízeních chová jinak než na desktopu a s ořezem pak lupа
// hledá o desítky bodů vedle — Jan: „s ořezem to čísla stále nebere“).
let _pageRender = null;   // { page, cropPt }
// Kandidátní přepočty klepnutí na body PDF, od nejvěrohodnějšího. Lupa je
// VYZKOUŠÍ NA OBRAZE (najde v okolí číslice?) a použije ten, který trefí —
// místo aby slepě věřila jednomu vzorci. Tři vzorce, tři možné poruchy:
//   1) `vrstva`  = (p − cropBox)/s … správně na desktopu i v headless Chromu,
//   2) `plátno`  = poloha klepnutí vůči vykreslené bitmapě (SVG se nepoužívá),
//   3) `bez posunu` = p/s … kdyby p už bylo relativní k výřezu (dvojí odečet).
function _barMapCandidates(p, s) {
  const cb = cropBox.value;
  const out = [];
  const add = (px, py, id) => {
    if (!Number.isFinite(px) || !Number.isFinite(py)) return;
    if (px < -5 || py < -5) return;
    if (out.some(c => Math.abs(c.px - px) < 1.5 && Math.abs(c.py - py) < 1.5)) return;
    out.push({ px, py, id });
  };
  add((p.x) / s, (p.y) / s, 'stránka');
  const cvEl = canvasEl.value;
  const scr = _lastBarOcc && _lastBarOcc.screen;
  if (cvEl && scr && _pageRender && _pageRender.page === currentPage.value && !rot.value) {
    const r = cvEl.getBoundingClientRect();
    if (r.width > 0 && r.height > 0) {
      const cp = _pageRender.cropPt;
      add(cp.x + (scr[0] - r.left) * cp.w / r.width,
          cp.y + (scr[1] - r.top) * cp.h / r.height, 'plátno');
    }
  }
  // (formule s odečteným cropBoxem se UKÁZALA CHYBNÁ — hledala o ořez vedle;
  //  proto tu žádná třetí varianta není, jen dvě nezávislé správné cesty)
  _barPickDbg({ mapCandidates: out.map(c => [c.id, Math.round(c.px), Math.round(c.py)]) });
  return out;
}
async function ocrBarNumberAt(page, p) {
  const t0 = performance.now();
  const s = await layerScale(page);      // referenční px vrstvy / bod PDF
  // ⚠️ VRSTVA JE POSUNUTÁ O cropBox! `toLayerCoords()` vrací souřadnice
  // v prostoru CELÉ stránky (viewBox = cropBox), takže se do PDF bodů převádí
  // `(p - cropBox) / s`. Který přepočet je správný, ale rozhoduje OBRAZ —
  // viz `_barMapCandidates`.
  const cb = cropBox.value;
  let px = p.x / s, py = p.y / s;                       // primární odhad (vrstva = stránka)
  let pw = 595, ph = 842;
  try {
    const d = await getPageWidthHeight(song, page + 1);
    if (d && d.width > 0) { pw = d.width; ph = d.height; }
  } catch (e) { /* bereme A4 */ }
  const rw = Math.min(OCR_REGION_W, pw), rh = Math.min(OCR_REGION_H, ph);
  const dpr = window.devicePixelRatio || 1;
  const outW = rw * OCR_PPT / dpr;       // renderPageRegion násobí dpr sám
  const outH = rh * OCR_PPT / dpr;

  // Vykresli a najdi číslice pro daný bod PDF. Vrací i prázdný výsledek, aby
  // se dal použít pro diagnostiku, když selžou všechny přepočty.
  const regAt = async (cx, cy) => {
    const crop = {
      x: Math.min(Math.max(0, cx - rw / 2), Math.max(0, pw - rw)),
      y: Math.min(Math.max(0, cy - rh / 2), Math.max(0, ph - rh)),
      w: rw, h: rh,
    };
    const t0 = performance.now();
    const cv = document.createElement('canvas');
    await renderPageRegion(song, page + 1, cv, crop, outW, outH);
    const tRender = performance.now() - t0;
    const pxPerPt = cv.width / crop.w;
    const tapPx = { x: (cx - crop.x) * pxPerPt, y: (cy - crop.y) * pxPerPt };
    const t1 = performance.now();
    const f = findDigitClusters(cv, pxPerPt, tapPx);
    return { cv, crop, pxPerPt, tapPx, found: f, tRender, tFind: performance.now() - t1,
             px: cx, py: cy };
  };

  const cands = _barMapCandidates(p, s);
  let reg = null, mapId = cands[0].id;
  for (const c of cands) {
    const r = await regAt(c.px, c.py);
    if (!reg) reg = r;                       // primární výsledek pro diagnostiku
    if (r.found.clusters.length) {
      reg = r; mapId = c.id;
      if (c.id !== cands[0].id) _barPickDbg({ mapFellBack: c.id });
      break;
    }
  }
  px = reg.px; py = reg.py;
  const { cv, crop, pxPerPt, tapPx } = reg;
  const tRender = reg.tRender, tFind = reg.tFind;
  let found = reg.found;
  // Prázdné plátno = pdf.js ještě nedokreslil (na tabletu se to stává, když se
  // klepne hned po otevření stránky). Jedno znovuvykreslení za 150 ms to spraví;
  // bez něj by lupa hlásila „nepodařilo se přečíst“ na každý pokus.
  if (!found.clusters.length) {
    await new Promise(r => setTimeout(r, 150));
    const cv2 = document.createElement('canvas');
    await renderPageRegion(song, page + 1, cv2, crop, outW, outH);
    const f2 = findDigitClusters(cv2, cv2.width / crop.w, tapPx);
    _barPickDbg({ retried: true, clusters: f2.clusters.length });
    if (f2.clusters.length) {
      found = f2;
      cv.width = cv2.width; cv.height = cv2.height;
      cv.getContext('2d').drawImage(cv2, 0, 0);
    }
  }
  const clusters = found.clusters;
  _lastBarMap = mapId;

  // Když nejsou číslice ani po obnově plátna, zkus VOLNĚJŠÍ filtr výšky: skeny
  // mívají čísla taktu i 14–20 bodu vysoká (a naopak drobnější než 3 body),
  // striktní rozsah 3–12 bodů je zahodí a lupa hlásí „shluk 0“ na každý pokus.
  let foundFinal = found;
  let relaxed = false;
  if (!found.clusters.length && found.stats && found.stats.comps > 0) {
    const f3 = findDigitClusters(cv, pxPerPt, tapPx, { minHpt: 1.5, maxHpt: 24, maxWpt: 24 });
    _barPickDbg({ relaxed: f3.clusters.length, stats: f3.stats });
    if (f3.clusters.length) { foundFinal = f3; relaxed = true; }
  }
  const useClusters = foundFinal.clusters;

  // Zkusí přečíst okno kolem daného shluku (nebo kolem klepnutí). Vrací
  // {digits, conf} — levné: překresluje se jen JEDNOU, tady se jen ořezává.
  const attempt = async (cl) => {
    const dh = cl ? Math.max(4, Math.min(16, cl.h)) : 7;   // výška číslic (body)
    const winW = Math.max(26, Math.min(40, 3.8 * dh));
    const winH = Math.max(14, Math.min(26, 2.3 * dh));
    const cx = cl ? (cl.x0 + cl.x1) / 2 : tapPx.x;
    const cy = cl ? (cl.y0 + cl.y1) / 2 : tapPx.y;
    const cut = cropCanvas(cv, {
      x: cx - (winW * pxPerPt) / 2, y: cy - (winH * pxPerPt) / 2,
      w: winW * pxPerPt, h: winH * pxPerPt,
    }, 0);
    // Práh z CELÉ oblasti, ne z výřezu — viz komentář v `binarizeCanvas()`.
    const bin = binarizeCanvas(cut, 0, foundFinal.thr);
    // Ohraničení inkoustu + okraj a NORMALIZOVANÁ VÝŠKA: bez toho tesseract
    // „9“ četl jako „4“ (naměřeno; se 96px výškou je 5/5 správně, Ø jistota 92).
    let ink = inkBox(bin);
    if (!ink || ink.w > 2.5 * ink.h) ink = { x: 0, y: 0, w: bin.width, h: bin.height };
    const prepared = normalizeForOcr(bin, ink, 0.6, 96);
    if (window.__barPickDump) {
      try {
        _barPickDbg({ crop: cut.toDataURL('image/png'), prep: prepared.toDataURL('image/png'),
                      thr: found.thr, win: [winW, winH], dh, d: cl ? cl.d : -1,
                      ink: [ink.w, ink.h] });
      } catch (e) { /* nevadí */ }
    }
    let res = await ocrDigitsFromCanvas(prepared);
    let digits = String(res.digits || '');
    let conf = Math.round(res.confidence);
    // VŠECHNA čtení z tohoto okna — z nich se staví nabídka „vyber správné
    // číslo“, když se pipeline nedokáže rozhodnout sama.
    const readings = [];
    const pushR = (d, c) => {
      d = String(d || '');
      if (/^\d{1,4}$/.test(d) && Number(c) >= 1) readings.push({ d, c: Math.round(Number(c)) });
    };
    pushR(digits, conf);
    // DVOJÍ ČTENÍ při nejistotě: tesseract v režimu „jeden řádek“ umí zaměnit
    // 5/3 (naměřeno: „75“ → „73“ s jistotou 83). Druhé čtení v režimu „slovo“
    // (psm 8) je na dvojice číslic jinde; když se obě SHODUJÍ, je výsledek
    // bezpečný. Když se rozcházejí, číslo se NEVKLÁDÁ — špatné číslo pošle
    // hudebníka na jinou stránku, to je horší než žádné.
    let alt = null;
    let agree = false;
    if (digits.length >= 2 && conf < 90) {
      // ČTENÍ PO JEDNOTLIVÝCH ČÍSLICÍCH (psm 10 na každou zvlášť). Tohle je
      // rozhodující pro dvojice: v režimu „jeden řádek“ tesseract zaměňuje 5/3
      // (naměřeno „75“ → psm 7 „73“/83, psm 8 „75“/48), kdežto pětka a sedmička
      // samostatně se čtou bezpečně.
      const per = await ocrDigitsPerCell(prepared, digits.length);
      pushR(per.digits, per.confidence);
      if (per.digits.length >= 2) {
        const pc = Math.round(per.confidence);
        if (per.digits === digits) {
          conf = Math.max(conf, pc); agree = true;
        } else if (pc >= 70 && per.digits.length === digits.length) {
          // Jednotlivé číslice jsou spolehlivější než celek (naměřeno „75“:
          // celek „73“, po číslicích „75“) — věř jim, když mají jistotu.
          digits = per.digits; conf = pc; agree = true;
        } else {
          const r2 = await ocrDigitsFromCanvas(prepared, 8);
          const d2 = String(r2.digits || '');
          pushR(d2, r2.confidence);
          if (d2 === per.digits) { digits = per.digits; conf = Math.max(pc, Math.round(r2.confidence)); agree = true; }
          else alt = { digits: per.digits, conf: pc };
        }
      } else {
        const r2 = await ocrDigitsFromCanvas(prepared, 8);
        const d2 = String(r2.digits || '');
        pushR(d2, r2.confidence);
        if (d2 && d2 === digits) { conf = Math.max(conf, Math.round(r2.confidence)); agree = true; }
        else if (d2) alt = { digits: d2, conf: Math.round(r2.confidence) };
      }
    }
    return { digits, conf, n: cl ? cl.n : 0, dh, alt, agree, readings };
  };

  // Nejbližší shluk nemusí být ten správný (když se prst netrefí, může jako
  // „číslice“ vyjít i něco jiného v okolí). Proto zkus až tři nejbližší shluky
  // a nakonec okno přesně kolem klepnutí; bere se nejlepší jistota.
  const tries = (relaxed ? useClusters : useClusters.filter(c => c.d < 28 * pxPerPt)).slice(0, 3);
  let best = null, tried = [];
  const allReads = [];
  for (const cl of tries.concat([null])) {
    const r = await attempt(cl);
    tried.push({ digits: r.digits, conf: r.conf, n: r.n, d: cl ? Math.round(cl.d) : -1,
                 alt: r.alt ? r.alt.digits : null });
    for (const x of (r.readings || [])) allReads.push(x);
    // Práh 55: naměřené správné čtení má 67–96; odpad typu „2“ s jistotou 43
    // vznikl na prázdném/posunutém výřezu a nesmí se vložit. Výjimka: dvě
    // nezávislá čtení (psm 7 + 8/10) se SHODUJÍ → správně je i 53 (naměřeno
    // u „24“ z reálného skenu, které se dřív zbytečně odmítalo).
    const thresh = r.agree ? 48 : 55;
    const ok = !r.alt && /^\d{1,4}$/.test(r.digits) && r.conf >= thresh
      // počet přečtených číslic vs. počet komponent: rozpor o víc než jednu
      // znamená, že OCR spolklo taktovou čáru (dřívější „19“ místo „9“)
      && !(r.n && Math.abs(r.digits.length - r.n) > 1 && r.conf < 80);
    if (ok && (!best || r.conf > best.conf)) best = { ...r, cl: cl ? cl.n : 0 };
    if (best && best.conf >= 70) break;
  }
  // NEJEDNOZNAČNÉ: žádné čtení neprošlo prahem, ale padla dvě (a víc) různá
  // čísla s rozumnou jistotou. Uživatel dostane tlačítka a vybere — dřív se
  // jen odmítlo a klepalo se znovu naslepo.
  let choice = null;
  if (!best) {
    const uniq = new Map();
    for (const r of allReads) {
      if (!/^\d{1,4}$/.test(r.d) || r.c < 40) continue;
      const prev = uniq.get(r.d);
      if (!prev || prev.c < r.c) uniq.set(r.d, { d: r.d, c: r.c });
    }
    const list = [...uniq.values()].sort((a, b) => b.c - a.c);
    if (list.length >= 2 && list[0].c >= 45) choice = list.slice(0, 2).map(x => x.d);
  }
  _barPickDbg({
    ocr: { digits: best ? best.digits : '', confidence: best ? best.conf : 0,
           cluster: best ? best.cl : 0, tried, stats: foundFinal.stats,
           choice, reads: allReads, map: mapId,
           pdf: [Math.round(px), Math.round(py)],
           render: Math.round(tRender), find: Math.round(tFind),
           total: Math.round(performance.now() - t0) },
  });
  _lastBarOcr = { digits: best ? best.digits : '', conf: best ? best.conf : 0,
                  cluster: best ? best.cl : 0, tried, stats: foundFinal.stats,
                  pdf: [Math.round(px), Math.round(py)], occ: _lastBarOcc };
  const _sq = foundFinal.stats || {};
  barPickDiag.value = (best ? 'přečteno ' + best.digits + ' (' + best.conf + ' %)'
    : (choice ? 'nejednoznačné ' + choice.join(' / ') : 'NEPŘEČTENO')) + ' · ' + (_lastBarOcc ? _lastBarOcc.pointerType : '?')
    + (mapId ? ' · ' + mapId : '')
    + ' · p ' + (_lastBarOcc ? _lastBarOcc.layer[0] + ',' + _lastBarOcc.layer[1] : '?')
    + ' → pdf ' + Math.round(px) + ',' + Math.round(py)
    + (_lastBarOcc && _lastBarOcc.screen ? ' · obraz ' + _lastBarOcc.screen[0] + ',' + _lastBarOcc.screen[1] : '')
    + (_lastBarOcc && _lastBarOcc.vb ? ' · vb ' + _lastBarOcc.vb[0] + ',' + _lastBarOcc.vb[1]
        + '/' + _lastBarOcc.vb[2] + '×' + _lastBarOcc.vb[3] : '')
    + ' · shluk ' + (best ? best.cl : 0) + ', komp ' + (_sq.comps == null ? '?' : _sq.comps)
    + ', ink ' + (_sq.inkPct == null ? '?' : _sq.inkPct) + ' %, max ' + (_sq.maxHpt == null ? '?' : _sq.maxHpt) + ' b';
  _lastBarChoice = choice;
  return best ? parseInt(best.digits, 10) : null;
}
// Náhled dočíslování nesmí zůstat viset po přepnutí stránky (patří k jedné).
watch(currentPage, () => { barFillPreview.value = null; });

// --- DOČÍSLOVÁNÍ SYSTÉMU (taktové čáry, listopad 2026) ---------------------
// Uživatel dá číslo na začátek systému a appka doplní zbytek taktů podle
// TAKTOVÝCH ČAR. Počet doplněných taktů se ověřuje proti „Kroku“ (kolik taktů
// má systém) — když to nesedí, nic se nevloží a appka to řekne. Špatné číslo
// pošle hudebníka na jinou stránku, to je horší než žádné.
const barFillArmed = ref(false);
// NÁHLED dočíslování: co appka našla, se NEUKLÁDÁ hned. Uživatel vidí čárkovaně,
// kam čísla padnou, a potvrdí „Vložit" (nebo „Zrušit"). Dřív se čísla ukládala
// rovnou — a když detekce čar sedla o pár mm vedle, hudebník to zjistil až na
// koncertě. Špatné číslo je horší než žádné.
const barFillPreview = ref(null);
// Dočíslování CELÉ STRÁNKY: projde všechny systémy na stránce a očísluje je
// popořadě. První systém bere číslo z indexu (vytištěné číslo lupou), další
// navazují plynule, i když jejich první takt číslo nemá.
// Tlačítko „Dočíslovat celou stránku“ spouští náhled ROVNOU pro zobrazenou
// stránku — uživatel nemusí klepat do not. `barFillPageBusy` jen brání
// dvojímu spuštění, když se klepne znovu během procházení stránky.
const barFillPageBusy = ref(false);
// VÝBĚR EXISTUJÍCÍHO INDEXU přímo z okna číslování (Jan, listopad 2026:
// „pro smazání musím vždy přepnout do Anotačního režimu“). Klepnutím na číslo
// se vybere stejně jako rukou a objeví se lišta se Smazat/Přepsat.
const barSelArmed = ref(false);
// VKLÁDÁNÍ ČÍSEL (Jan, listopad 2026): okno čísel otevřené ≠ vkládání. Dřív
// každý dotyk do not vložil číslo, i když uživatel jen chtěl listovat nebo
// omylem ťukl — „uživatel omylem vkládá indexy do not, aniž by o tom věděl“.
// Teď vkládá jen zapnutý přepínač „Vkládat“ a po otevření číslování je VYPNUTÝ.
const barInsertArmed = ref(false);
function toggleBarInsert() {
  barInsertArmed.value = !barInsertArmed.value;
  if (barInsertArmed.value) {
    // Vkládání, Výběr indexu, Dočíslování a Lupa se vzájemně vylučují — jinak
    // svítí víc tlačítek a dotyk dělá něco jiného, než uživatel čeká.
    barSelArmed.value = false; barFillArmed.value = false;
    if (tool.value === 'barpick') tool.value = 'barnumber';
    showToast('Vkládání zapnuto — klepni do not, číslo se vloží', 4000);
  } else {
    _barDrag = null; barDragRect.value = null;   // nedokončené tažení nesmí viset
    showToast('Vkládání vypnuto — dotyk do not nic nevloží');
  }
}
function toggleBarSelect() {
  barSelArmed.value = !barSelArmed.value;
  if (barSelArmed.value) {
    barFillArmed.value = false;
    // Výběr indexu není lupa: přepni nástroj, ať lupa (a její svítící tlačítko)
    // nezůstane zapnutá — v obsluze dotyku má přednost a číslo by se přečetlo
    // znovu místo vybrání.
    if (tool.value === 'barpick') tool.value = 'barnumber';
    showToast('Klepni na číslo taktu — vyberu ho (lišta se Smazat)', 5000);
  } else {
    showToast('Výběr indexu vypnut');
  }
}
// Dočíslování celé stránky startuje tlačítko — klepnutí do not už není potřeba
// (dřív se režim „nabíjel“ a čekal na ťuknutí; Jan, listopad 2026: „po kliknutí
// na tlačítko se rovnou vytvoří návrh číslování pro aktuální stránku“).
async function runBarFillPage() {
  if (barFillPageBusy.value) return;
  syncBarFieldsFromDom();
  barFillArmed.value = false;
  barSelArmed.value = false;
  if (tool.value === 'barpick') tool.value = 'barnumber';
  barFillPageBusy.value = true;
  showToast('Procházím stránku…', 0);
  try {
    await fillPageAt();
  } finally {
    barFillPageBusy.value = false;
  }
}
function armBarFill() {
  if (barFillArmed.value) { barFillArmed.value = false; showToast('Dočíslování zrušeno'); return; }
  syncBarFieldsFromDom();
  barSelArmed.value = false;
  if (tool.value === 'barpick') tool.value = 'barnumber';
  barFillArmed.value = true;
  showToast('Klepni kamkoli do systému — doplním čísla podle taktových čar', 5000);
}
async function fillSystemAt(p) {
  // Chyba (příliš velké plátno, getImageData, render) MUSÍ být vidět — dřív ji
  // volající polykal přes `.catch(() => {})` a uživatel neviděl vůbec nic.
  try {
    await _fillSystemAt(p);
  } catch (e) {
    const msg = e && e.message ? e.message : String(e);
    barPickDiag.value = 'Dočíslování SELHALO: ' + msg;
    showToast('Dočíslování selhalo: ' + msg, 9000);
  }
}
async function _fillSystemAt(p) {
  const page = currentPage.value;
  const s = await layerScale(page);
  const px = p.x / s, py = p.y / s;                     // bod PDF (vrstva = stránka)
  // Vytištěná čísla taktů (indexy) na TÉTO stránce v bodech PDF: detekce podle
  // nich pozná první taktovou čáru systému (číslo stojí přesně nad ní), takže
  // se úvodní čára neplete se závorkou sazby.
  const numIdx = (annotations.value.items || [])
    .filter(it => it && it.barNum && it.page === page && it.x != null && it.y != null)
    .map(it => ({ x: it.x / s, y: it.y / s }));
  let pw = 595, ph = 842;
  try {
    const d = await getPageWidthHeight(song, page + 1);
    if (d && d.width > 0) { pw = d.width; ph = d.height; }
  } catch (e) { /* A4 */ }
  // ⚠️ SYSTÉM SE HLEDÁ NA CELÉ STRÁNCE, stejně jako u dočíslování stránky.
  // Dřív se vyřezával pás kolem klepnutí a osnovy se v něm seskupovaly ZNOVU —
  // pás má jiné statistiky mezer, takže se šestiosnový systém rozpadl na
  // 4 + 2 nebo přišel o horní osnovu (naměřeno: klepnutí do prostředního
  // systému Mozartovy str. 5 vrátilo 6 osnov z 7 a čísla se posunula o takt).
  // Jedno místo pravdy = `detectPageSystems`; tady se jen vybere systém,
  // do kterého se kleplo, a očísluje se stejnou logikou jako klepnutí.
  const step = Math.max(1, Math.min(64, Number(barStep.value) || 1));
  const PPT = 5;
  // Detekce MUSÍ být na zařízení nezávislá — plátno se proto kreslí vždy s dpr 1
  // (jinak tablet s dpr 2 vykreslí stránku jinak a vyjdou jiné počty taktů;
  // naměřeno Mozart str. 9: 5 taktů na dpr 2 vs 4 takty na dpr 1).
  const dpr = 1;
  let outW = pw * PPT, outH = ph * PPT;
  const MAX_PX = 12e6;
  const areaPx = outW * outH;
  if (areaPx > MAX_PX) { const k = Math.sqrt(MAX_PX / areaPx); outW *= k; outH *= k; }
  const cv = document.createElement('canvas');
  await renderPageRegion(song, page + 1, cv, { x: 0, y: 0, w: pw, h: ph }, outW, outH, { dpr: 1 });
  const pxPerPt = cv.width / pw;
  const dpg = detectPageSystems(cv, pxPerPt, { krok: step, numXs: numIdx });
  // Vybraný systém = ten, který obsahuje klepnutí; jinak nejbližší.
  let det = null;
  for (const d of dpg.systems || []) {
    if (py >= d.sysTop - 2 && py <= d.sysBot + 2) { det = d; break; }
  }
  if (!det && dpg.systems && dpg.systems.length) {
    det = dpg.systems.slice().sort((a, b) =>
      Math.min(Math.abs(py - a.sysTop), Math.abs(py - a.sysBot))
      - Math.min(Math.abs(py - b.sysTop), Math.abs(py - b.sysBot)))[0];
  }
  if (!det) det = { ok: false, reason: dpg.reason || 'nenašel jsem systémy', lines: [], bars: 0 };
  const bars = det.bars;
  _barPickDbg({ fill: { page, pdf: [Math.round(px), Math.round(py)],
                         lines: det.lines.map(v => Math.round(v * 10) / 10),
                         bars, step, staves: det.staves, top: det.top,
                         ok: det.ok, reason: det.reason, diag: det.diag,
                         cands: det.cands, dbg: det.dbg,
                         w: cv.width, h: cv.height } });
  if (!det.ok) {
    const msg = 'Nedočísleno: ' + (det.reason || 'taktové čáry nesedí na Krok')
      + (det.staves ? ' · osnov ' + det.staves : '')
      + (det.lines.length ? ' · našel ' + det.lines.map(v => Math.round(v)).join('/') : '')
      + ' · Krok ' + step
      + (det.diag ? ' · ' + JSON.stringify(det.diag) : '');
    // Důvod patří i do panelu — hláška na tabletu uteče.
    barPickDiag.value = 'Dočíslování · ' + msg + ' · pdf ' + Math.round(px) + ',' + Math.round(py);
    // Krok tady NENÍ rada — čísla se počítají z čar. Rada je klepnout do osnovy.
    showToast(msg + ' — klepni přesně do osnovy systému (na noty, ne mezi systémy)', 9000);
    return;
  }
  // ČÍSLO 1. TAKTU SYSTÉMU SE BERE Z TOHO SYSTÉMU (Jan, listopad 2026).
  // Vytištěné číslo začátku systému uživatel vytahem lupou uloží jako
  // neviditelný index (`barNum` + `hidden`) — a z něj se dopočítá zbytek.
  // Pole „Další“/„Krok“ do výpočtu NEVSTUPUJÍ: „Další“ je jen záložní hodnota,
  // když v systému žádné číslo není, a „Krok“ je jen kontrola.
  const spPt = Number.isFinite(det.spacePt) ? det.spacePt : 4;
  // Číslo 1. taktu je VYTIŠTĚNÉ nad HORNÍ linkou systému (2–4 mezery). Hledá se
  // proto jen v pásu nad horní linkou — ne v celém systému: mezi doplněnými
  // čísly uvnitř systému i indexem systému sousedního se jinak vybíralo špatné
  // číslo (Jan, listopad 2026: „na levou polovinu to střílí 32 nebo 62“).
  // ⚠️ Pás musí být shovívavější: na vybledlém skenu (Mozart str. 3) sedí
  // vytištěné číslo i 8 mezer nad osnovou a `sysTop` se navíc může posunout
  // o pár bodů — s pásem −6…+1 mezery se index nenašel a appka sáhla po poli
  // „Další“, i když index existoval (Jan: „používá čísla z pole Další, jak
  // kdyby systém neměl index“). Šíře pásu je proto −10…+2 mezery, ale jen
  // do POLOVINY mezery k sousednímu systému, aby se nepřitáhl jeho index.
  const halfUp = (() => {
    const prevSys = (dpg.systems || [])
      .filter(o => o.sysBot <= det.sysTop + 1)
      .sort((a, b) => b.sysBot - a.sysBot)[0];
    return prevSys ? (det.sysTop - prevSys.sysBot) / 2 : Infinity;
  })();
  const bandTop = Math.max(det.sysTop - 10 * spPt, det.sysTop - halfUp);
  const bandBot = det.sysTop + 2 * spPt;
  const inSys = (annotations.value.items || [])
    .filter(it => it && it.barNum && it.page === page && it.y != null)
    .map(it => ({ it, yPdf: it.y / s }))
    .filter(o => o.yPdf >= bandTop && o.yPdf <= bandBot)
    .sort((a, b) => a.it.x - b.it.x);
  let first = null, firstSrc = 'index';
  if (inSys.length) {
    const n = parseInt(String(inSys[0].it.text).trim(), 10);
    if (Number.isFinite(n) && n > 0) first = n;
  }
  if (first == null) {
    // Žádný index nad systémem: navazuj na POSLEDNÍ ZNÁMÝ INDEX PŘED tímto
    // systémem (Jan, listopad 2026: „ne podle pole Další, ale podle
    // posledního indexu předchozí stránky“). Bere se i index z DŘÍVĚJŠÍHO
    // SYSTÉMU TÉŽE STRÁNKY — při dočíslování shora dolů je to nejbližší
    // předchozí takt. Pole „Další“ je až poslední záloha.
    const prevN = (() => {
      const list = (annotations.value.items || [])
        .filter(it => it && it.barNum && it.y != null && it.page <= page
          && (it.page < page || it.y / s < det.sysTop - 1))
        .map(it => ({ n: parseInt(String(it.text).trim(), 10), p: it.page, y: it.y / s }))
        .filter(o => Number.isFinite(o.n) && o.n > 0)
        .sort((a, b) => (a.p - b.p) || (a.y - b.y));
      return list.length ? list[list.length - 1].n : null;
    })();
    if (prevN != null) { first = prevN + 1; firstSrc = 'prevPage'; }
    else { first = Math.max(1, Number(barNext.value) || 1); firstSrc = 'next'; }
  }
  // PRVNÍ TAKT SYSTÉMU: čísluje se, když systém NEMÁ vlastní vytištěný index.
  // Tedy i při navázání na poslední index (prevPage) — Jan, listopad 2026:
  // „když první takt v systému nemá index, chovej se jako u stránkování celé
  // stránky, najdi poslední index, navazuj na něj a pokračuj hned prvním
  // taktem“. Dřív se `prevPage` choval jako „index existuje“ a první takt
  // zůstal neočíslovaný.
  const withFirstBar = firstSrc !== 'index';
  const startNum = withFirstBar ? first : first + 1;
  // Číslo patří NAD horní linku CELÉHO SYSTÉMU (ne nad osnovu, do které se
  // kleplo — u sboru + klavíru to bylo doprostřed systému). Uživatelská
  // „Výška“ (barLift) číslo ještě zvedne nad text písně/dynamiku.
  const y = Math.max(1, det.top - 2 - barLift.value);
  // x pro číslo 1. taktu = levá hrana systému (úvodní čára, jinak okraj osnov).
  const firstX = Number.isFinite(det.openingPt) ? det.openingPt
    : (Number.isFinite(det.staffLeftPt) ? det.staffLeftPt + 2 * spPt : det.lines[0] - 40);
  const numXs = withFirstBar ? [firstX].concat(det.lines) : det.lines;
  // NÁHLED: čísla se ještě neukládají — uživatel je uvidí a potvrdí.
  // „Krok“ je jen kontrola: appka takty spočítá sama z čar. Když se to s Krokem
  // rozchází, řekneme to — ale čísla se řídí NALEZENÝMI čarami.
  const krokBars = Number.isFinite(det.krokBars) ? det.krokBars : null;
  const mismatch = krokBars != null && krokBars !== bars + (withFirstBar ? 1 : 0);
  const seen = Array.isArray(det.cands) ? det.cands.length : bars;
  const count = numXs.length;
  barFillPreview.value = {
    page, first, firstSrc, start: startNum, seen, bars: count, mismatch, krokBars,
    items: numXs.map((x, i) => ({
      text: String(startNum + i), x: (x + 1.5) * s, y: y * s,
      y1: y * s - 10, y2: (det.sysBot || y) * s + 4,
    })),
  };
  _barPickDbg({ preview: { bars: count, first, firstSrc, start: startNum, krokBars,
                           sys: [det.sysTop, det.sysBot], staves: det.staves,
                           band: [0, Math.round(cv.height / pxPerPt)],
                           idx: inSys.length, firstX: Math.round(firstX),
                           idxPages: (annotations.value.items || [])
                             .filter(it => it && it.barNum).map(it => it.page),
                           y: Math.round(y) } });
  showToast((firstSrc === 'next'
      ? 'V systému není číslo 1. taktu — čísluji i první takt od pole Další (' + first + '). '
      : firstSrc === 'prevPage'
        ? 'V systému není číslo 1. taktu — navazuji na poslední index (' + (first - 1)
          + ') a čísluji i první takt. '
        : '')
    + (mismatch
      ? 'Našel jsem ' + bars + ' vnitřních čar, Krok ' + (krokBars + 1) + ' nesedí — řídím se čarami. '
      : 'Systém ' + (bars + (withFirstBar ? 1 : 0)) + ' taktů: ')
    + 'doplním ' + count + ' čísel (' + startNum + '–' + (startNum + count - 1)
    + ') — klepni na Vložit, nebo to zruš', 9000);
}
// DOČÍSLOVÁNÍ CELÉ STRÁNKY: projde všechny systémy shora dolů. První systém
// bere číslo z indexu (vytištěné číslo lupou), každý další navazuje na
// poslední přidělené číslo — i když jeho první takt číslo nemá (pak se čísluje
// i on). Jeden náhled, jeden zápis do DB.
async function fillPageAt(p) {
  try {
    await _fillPageAt(p);
  } catch (e) {
    const msg = e && e.message ? e.message : String(e);
    showToast('Dočíslování stránky selhalo: ' + msg, 9000);
  }
}
async function _fillPageAt() {
  const page = currentPage.value;
  const s = await layerScale(page);
  let pw = 595, ph = 842;
  try {
    const d = await getPageWidthHeight(song, page + 1);
    if (d && d.width > 0) { pw = d.width; ph = d.height; }
  } catch (e) { /* A4 */ }
  const step = Math.max(1, Math.min(64, Number(barStep.value) || 1));
  // Vytištěná čísla (indexy) na stránce v bodech PDF — detekce podle nich
  // pozná první taktovou čáru každého systému.
  const numIdx = (annotations.value.items || [])
    .filter(it => it && it.barNum && it.page === page && it.x != null && it.y != null)
    .map(it => ({ x: it.x / s, y: it.y / s }));
  // JEDNO vykreslení celé stránky (bez dpr, viz poznámka u pásu výš). Osnovy
  // i hranice systémů se hledají JEDNOU pro celou stránku — dřív se stránka
  // proskenovávala po 14 bodech a každé kolo si osnovy seskupilo jinak, takže
  // se jeden systém očísloval dvakrát (čísla se opakovala) nebo se dva slily.
  const PPT = 5;
  // Detekce MUSÍ být na zařízení nezávislá — plátno se proto kreslí vždy s dpr 1
  // (jinak tablet s dpr 2 vykreslí stránku jinak a vyjdou jiné počty taktů;
  // naměřeno Mozart str. 9: 5 taktů na dpr 2 vs 4 takty na dpr 1).
  const dpr = 1;
  let outW = pw * PPT, outH = ph * PPT;
  const MAX_PX = 12e6;
  const areaPx = outW * outH;
  if (areaPx > MAX_PX) { const k = Math.sqrt(MAX_PX / areaPx); outW *= k; outH *= k; }
  const cv = document.createElement('canvas');
  await renderPageRegion(song, page + 1, cv, { x: 0, y: 0, w: pw, h: ph }, outW, outH, { dpr: 1 });
  const pxPerPt = cv.width / pw;
  const ctxPage = cv.getContext('2d', { willReadFrequently: true });
  // Kolik inkoustu je ve výřezu (zlomek plochy) — slouží jen k hledání volného
  // místa pro číslo taktu nad osnovou.
  const inkIn = (xPt, yPt, wPt, hPt) => {
    const x0 = Math.max(0, Math.round(xPt * pxPerPt));
    const y0 = Math.max(0, Math.round(yPt * pxPerPt));
    const ww = Math.min(cv.width - x0, Math.max(2, Math.round(wPt * pxPerPt)));
    const hh = Math.min(cv.height - y0, Math.max(2, Math.round(hPt * pxPerPt)));
    if (ww <= 0 || hh <= 0) return 1;
    const dd = ctxPage.getImageData(x0, y0, ww, hh).data;
    let ink = 0;
    for (let i = 0; i < dd.length; i += 4) {
      if ((dd[i] * 299 + dd[i + 1] * 587 + dd[i + 2] * 114) / 1000 < 170) ink++;
    }
    return ink / (ww * hh);
  };
  // Nejmenší zdvih čísel celého systému, aby pás nad osnovou (kde je vytištěná
  // dynamika nebo „Tutti“) zůstal volný. 0 = číslo sedí hned nad osnovou.
  // `base` = uživatelská Výška (barLift) — bere se jako MINIMUM, takže posun
  // polem je vždy přesně o tolik bodů; automatika přidá jen to, co na text
  // ještě nestačí. (Dřív se počítala od nuly a při Výška 20 se automatika
  // vypnula, takže se číslo zvedlo o 29 b místo 20 — matoucí.)
  const systemLift = (xs, top, base = 0) => {
    if (!xs.length) return base;
    const dens = (x, lift) => inkIn(x + 1.5, top - lift - 12, 15, 11);
    let need = base;
    for (const x of xs) {
      if (dens(x, base) < 0.08) continue;
      for (let l = base + 2; l <= base + 8; l += 2) {
        if (dens(x, l) < 0.03) { need = Math.max(need, l); break; }
      }
    }
    while (need > base && xs.some((x) => dens(x, need) > 0.07)) need -= 2;
    return need;
  };
  const dpg = detectPageSystems(cv, pxPerPt, { krok: step, numXs: numIdx });
  _barPickDbg({ pageFillScan: {
    staves: dpg.staves, reason: dpg.reason,
    sys: (dpg.systems || []).map(d => ({
      ok: d.ok, span: d.spanOk, top: Math.round(d.sysTop), bot: Math.round(d.sysBot),
      bars: d.bars, staves: d.stavesFound, exp: d.stavesExpected,
      lines: d.lines.map(v => Math.round(v)),
      open: d.opening == null ? null : Math.round(d.opening),
      close: d.closing == null ? null : Math.round(d.closing),
    })),
  }});
  if (!dpg.systems || !dpg.systems.length) {
    showToast('Na téhle stránce jsem nenašel systémy s taktovými čarami'
      + (dpg.reason ? ' (' + dpg.reason + ')' : ''), 8000);
    return;
  }
  // Systémům, které se nepodařilo změřit celé (výřez uřízl osnovu, detekce
  // nesedí), se NESMÍ věřit: jedno špatné číslo posune všechna další na stránce.
  const systems = [];
  const bad = [];
  for (const d of dpg.systems.slice().sort((a, b) => a.sysTop - b.sysTop)) {
    const prev = systems[systems.length - 1];
    if (prev && d.sysTop < prev.sysBot - 2) { bad.push('překryv u ' + Math.round(d.sysTop)); continue; }
    if (!d.ok) { bad.push('y ' + Math.round(d.sysTop) + ': ' + (d.reason || 'bez čar')); continue; }
    if (!d.spanOk) { bad.push('y ' + Math.round(d.sysTop) + ': uříznutý systém'); continue; }
    systems.push(d);
  }
  if (bad.length) {
    barPickDiag.value = 'Dočíslování stránky: ' + bad.join(' · ');
    showToast('Stránku nečísluji — ' + bad.length + ' systém(ů) se nepodařilo změřit ('
      + bad[0] + '). Dočísluj je po jednom tlačítkem Dočíslovat systém.', 10000);
    return;
  }
  // Indexy (vytištěná čísla) na stránce — hledají se v pásu nad horní linkou.
  const idx = (annotations.value.items || [])
    .filter(it => it && it.barNum && it.page === page && it.y != null)
    .map(it => ({ n: parseInt(String(it.text).trim(), 10), x: it.x, yPdf: it.y / s }))
    .filter(o => Number.isFinite(o.n) && o.n > 0)
    .sort((a, b) => a.yPdf - b.yPdf);
  const items = [];
  // Čísla z textové vrstvy PDF — z nich se pozná vícetaktová pomlka (velké
  // tučné číslo nad prázdným taktem, viz src/multiRest.js). Skeny textovou
  // vrstvu nemají → seznam je prázdný a počítá se jako dřív.
  let printedAll = [];
  try { printedAll = await readPageTextNumbers(song, page + 1); } catch (e) { printedAll = []; }
  // Odkud navazuje číslování: poslední známý index PŘED stránkou (ne pole
  // „Další“) — Jan, listopad 2026: „první systém začalo číslovat podle pole
  // Další a ne podle posledního indexu předchozí stránky“.
  const prevPageIdx = lastBarIndexBefore(page);
  let prevLast = prevPageIdx != null ? prevPageIdx : null;
  let withFirst = 0, fromIndex = 0, resync = 0, mismatch = 0;
  const rests = [];      // [{ bar: <číslo taktu pomlky>, count }] pro hlášku
  for (const d of systems) {
    const sp = Number.isFinite(d.spacePt) ? d.spacePt : 4;
    const bandTop = d.sysTop - 6 * sp, bandBot = d.sysTop + 1 * sp;
    const hit = idx.filter(o => o.yPdf >= bandTop && o.yPdf <= bandBot)
      .sort((a, b) => a.x - b.x);
    let first = null;
    if (hit.length) first = hit[0].n;
    // Vytištěné číslo systému je NEZÁVISLÁ pravda: když se s ním dopočítané číslo
    // rozchází, znamená to, že předchozí systém měl jiný počet taktů — číslování
    // se podle vytištěného čísla srovná (jinak by chyba šla celou stránkou dál).
    if (first != null && prevLast != null && first !== prevLast + 1) resync++;
    const firstX = Number.isFinite(d.openingPt) ? d.openingPt
      : (Number.isFinite(d.staffLeftPt) ? d.staffLeftPt + 2 * sp : d.lines[0] - 40);
    // Taktové SLOUPCE systému (mezi první čarou a koncem sazby) a kolik taktů
    // každý zabírá: vícetaktová pomlka jich zabírá N, ne jeden.
    const closeX = Number.isFinite(d.closingPt) ? d.closingPt
      : (Number.isFinite(d.staffRightPt) ? d.staffRightPt : d.lines[d.lines.length - 1] + 100);
    const bx = [firstX].concat(d.lines, [closeX]);
    const bars = [];
    for (let i = 0; i + 1 < bx.length; i++) bars.push({ x0: bx[i], x1: bx[i + 1] });
    const span = bars.map(() => 1);
    for (const r of detectMultiRests(cv, pxPerPt, { top: d.sysTop, bot: d.sysBot }, bars,
                                     { sp, printed: printedAll })) {
      if (span[r.i] != null) span[r.i] = r.count;
    }
    let cur;
    if (first != null) {
      fromIndex++;
      cur = first;
    } else {
      withFirst++;
      cur = prevLast != null ? prevLast + 1 : Math.max(1, Number(barNext.value) || 1);
    }
    // Číslo každého sloupce + skok za pomlkou (29 s číslem 6 → další 35).
    const barNums = [];
    for (let i = 0; i < bars.length; i++) {
      barNums.push(cur);
      if (span[i] > 1) rests.push({ bar: cur, count: span[i] });
      cur += span[i];
    }
    prevLast = cur - 1;
    let nums, xs;
    if (first != null) {
      nums = barNums.slice(1);        // první takt má vytištěné číslo
      xs = d.lines;
    } else {
      nums = barNums;
      xs = [firstX].concat(d.lines);
    }
    // Počet taktů systému = vnitřní čáry + 1 (první takt existuje vždy, ať má
    // vytištěné číslo nebo ne). „Krok“ je jen kontrola, do výpočtu nevstupuje.
    const krokBars = Number.isFinite(d.krokBars) ? d.krokBars : null;
    if (krokBars != null && krokBars !== d.lines.length) mismatch++;
    // ⚠️ Číslo NESMÍ spadnout do VYTIŠTĚNÉHO textu nad osnovou (dynamika,
    // „Tutti“, tempové pokyny). Naměřeno str. 2/2. systém: číslo 6 leželo přes
    // „Tutti“ a nebylo čitelné. Hledá se nejmenší zdvih (po 2 bodech, max 16),
    // při kterém je pás, kam číslo sedne, prázdný; zdvih platí pro CELÝ systém,
    // aby čísla zůstala v jedné řadě.
    // Když uživatel nastavil Výšku (> 0), platí PŘESNĚ ona — je to jeho volba
    // a číslo se nesmí samo posunout jinam, když nad osnovou stojí text.
    // Automatika (kolize s dynamikou / „Tutti“) se uplatní jen při Výška 0.
    const lift = barLift.value > 0 ? barLift.value : systemLift(xs, d.top, 0);
    const y = Math.max(1, d.top - 2 - lift);
    nums.forEach((n, i) => {
      items.push({ text: String(n), x: (xs[i] + 1.5) * s, y: y * s,
                   y1: y * s - 10, y2: (d.sysBot || y) * s + 4 });
    });
  }
  if (!items.length) { showToast('Nenašel jsem, co očíslovat', 8000); return; }
  barFillPreview.value = {
    page, pageMode: true, items,
    start: Number(items[0].text), systems: systems.length,
    fromIndex, withFirst, resync, mismatch, bars: items.length,
    first: Number(items[0].text), firstSrc: 'page',
  };
  _barPickDbg({ pageFill: { systems: systems.length, fromIndex, withFirst,
                            resync, mismatch, count: items.length,
                            first: Number(items[0].text),
                            last: Number(items[items.length - 1].text),
                            rests,
                            sys: systems.map(d => [Math.round(d.sysTop), Math.round(d.sysBot),
                                                    d.stavesFound, d.bars, d.lines.length]) } });
  const warn = [];
  if (resync) warn.push(resync + '× srovnáno podle vytištěného čísla');
  if (mismatch) warn.push(mismatch + '× Krok nesedí (platí čáry)');
  if (rests.length) warn.push(rests.map(r => 'pomlka ' + r.bar + '×' + r.count).join(', '));
  showToast('Stránka ' + page + ': ' + systems.length + ' systémů → ' + items.length
    + ' čísel (' + items[0].text + '–' + items[items.length - 1].text + ')'
    + (warn.length ? ' · ' + warn.join(', ') : '')
    + ' — Vložit, nebo Zrušit', 9000);
}
// Potvrzení náhledu dočíslování: teprve tady se čísla uloží.
function commitBarFill() {
  const pv = barFillPreview.value;
  if (!pv) return;
  barFillPreview.value = null;
  // HROMADNĚ: jeden pushHistory + jeden zápis do DB (Jan: hlídat zátěž DB).
  pushHistory();
  for (const it of pv.items) {
    addBarIndexRaw(pv.page, Number(it.text), it.x, it.y);
  }
  saveAnnotations();
  nextTick(() => measureTexts());
  // „Další“ = první číslo, které ještě není použité.
  const last = pv.start + pv.items.length - 1;
  barLast.value = last;
  saveBarLast();
  barNext.value = Math.min(9999, last + 1);
  saveBarNext();
  showToast('Vloženo ' + pv.items.length + ' čísel (' + pv.start + '–' + last
    + ') — další systém začíná ' + barNext.value);
}
function cancelBarFill() {
  if (!barFillPreview.value) return;
  barFillPreview.value = null;
  showToast('Dočíslování zrušeno');
}
const barPickBusy = ref(false);
// Uživatel vybral z nabídky dvou čísel (15 vs 153) — index se vloží na místo
// původního klepnutí, protože přesně tam vytištěné číslo je.
function chooseBarPick(n) {
  const c = barPickChoice.value;
  if (!c) return;
  barPickChoice.value = null;
  addBarIndex(c.page, Number(n), c.x, c.y, 'ocr');
}
async function pickPrintedBarNumber(p, pointerType, ev) {
  const page = currentPage.value;
  barPickChoice.value = null;      // nové klepnutí ruší starou nabídku
  _lastBarChoice = null;
  const _svb = layerSvgEl.value ? layerSvgEl.value.getAttribute('viewBox') : null;
  const _srect = layerSvgEl.value ? layerSvgEl.value.getBoundingClientRect() : null;
  _lastBarOcc = { pointerType: pointerType || '?', path: _lastCoordPath,
                  layer: [Math.round(p.x), Math.round(p.y)],
                  screen: ev ? [Math.round(ev.clientX), Math.round(ev.clientY)] : null,
                  vb: _svb ? _svb.split(/\s+/).map(Number).slice(0, 4) : null,
                  rect: _srect ? [Math.round(_srect.left), Math.round(_srect.top),
                                  Math.round(_srect.width), Math.round(_srect.height)] : null };
  // 1) PŘESNÁ cesta: textová vrstva PDF (noty z notačních programů).
  let nums = [];
  try { nums = await pageTextNumbers(page); } catch (e) { nums = []; _barPickDbg({ err: String(e && e.message || e) }); }
  _barPickDbg({ page, px: Math.round(p.x), py: Math.round(p.y), count: nums.length,
    sample: nums.slice(0, 6).map(c => ({ n: c.n, x: Math.round(c.x), y: Math.round(c.yTop) })) });
  const s = await layerScale(page);      // referenční px vrstvy / bod PDF
  // Vrstva je v souřadnicích CELÉ stránky (pdf × s), cropBox je jen počátek
  // viewBoxu — do přepočtu proto NEPATŘÍ (odečtení posunulo hledání o ořez).
  let best = null;
  for (const c of nums) {
    const cx = (c.x + c.w / 2) * s;
    const cy = (c.yTop - c.h * 0.35) * s;
    const d = Math.hypot(cx - p.x, cy - p.y);
    if (d <= BAR_PICK_RADIUS && (!best || d < best.d)) best = { ...c, d };
  }
  if (best) { addBarIndex(page, best.n, best.x * s, best.yTop * s, 'text'); return; }

  // 2) SKEN: žádná textová vrstva → čti číslo z OBRÁZKU stránky.
  if (barPickBusy.value) return;
  barPickBusy.value = true;
  showToast('Čtu číslo z obrázku…', 0);   // drží, dokud nepřijde výsledek
  try {
    const n = await ocrBarNumberAt(page, p);
    if (n == null) {
      _barPickDbg({ miss: true, px: Math.round(p.x), py: Math.round(p.y) });
      const d = _lastBarOcr;
      const st2 = d && d.stats ? d.stats : null;
      // Dvě různá čísla = uživatel vybere tlačítkem (v 90 % je jedno správné).
      // Dřív se jen odmítlo a klepalo se znovu naslepo.
      if (_lastBarChoice && _lastBarChoice.length >= 2) {
        barPickChoice.value = { nums: _lastBarChoice.slice(), page, x: p.x, y: p.y };
        showToast('Číslo je nejednoznačné — vyber v panelu: '
          + _lastBarChoice.join(' nebo '), 6000);
        return;
      }
      const occ = d && d.occ ? d.occ : null;
      showToast('Nepřečteno · ' + (occ ? occ.pointerType : '?')
        + (occ && occ.path ? ' (' + occ.path + ')' : '')
        + (occ ? ' · p ' + occ.layer[0] + ',' + occ.layer[1] : '')
        + (d && d.pdf ? ' → pdf ' + d.pdf[0] + ',' + d.pdf[1] : '')
        + ' · jistota ' + (d ? d.conf : '?') + ', shluk ' + (d ? d.cluster : '?')
        + (st2 ? ' · komp ' + st2.comps + ', ink ' + st2.inkPct + ' %, max ' + st2.maxHpt + ' b' : ''),
        8000);
      return;
    }
    addBarIndex(page, n, p.x, p.y, 'ocr');
  } catch (e) {
    showToast('Čtení z obrázku selhalo: ' + (e && e.message ? e.message : e));
  } finally {
    barPickBusy.value = false;
  }
}
// Obdélník ze dvou bodů (v souřadnicích vrstvy) — používají ho tažení i náhled.
function barDragBox(a, b) {
  return {
    x: Math.min(a.x, b.x), y: Math.min(a.y, b.y),
    width: Math.abs(b.x - a.x), height: Math.abs(b.y - a.y),
  };
}
// Vloží číslo taktu na dané místo (účaří = y, začátek textu = x) a posune počítadlo.
function placeBarNumber(x, y) {
  pushHistory();
  // Stopa pro přepočet „Dalšího“ při změně kroku (viz applyBarStep).
  barLast.value = barNext.value;
  saveBarLast();
  annotations.value.items.push({
    id: crypto.randomUUID(), page: currentPage.value,
    tool: 'text', barNum: true,
    text: String(barNext.value),
    size: clampBarSize(barSize.value),
    color: textColor.value,
    opacity: annotOpacity.value / 100,
    border: false,
    x, y,
  });
  barNext.value = Math.max(1, barNext.value + barStep.value);
  saveBarNext();
  saveAnnotations();
  // Skutečná šířka čísla pro rámeček výběru (stejné měření jako u textu).
  nextTick(() => measureTexts());
}
loadBarStyle();

// --- VKLÁDÁNÍ NOT: velikost noty (Jan, Oct 2026) --------------------------
// Nota se musí trefit do velikosti osnovy V NOTÁCH — to je jiné číslo než
// velikost textové poznámky (osnova = 1 em, poznámka ~20 px), proto má vlastní
// pamatovanou hodnotu. Stejný krok i meze jako u textu (TEXT_SIZE_STEP), aby se
// „+“ chovalo všude stejně.
// Krok u NOT je 1 px, ne 3 (Jan, Oct 2026): „Velikost not bych ideálně měnil po 1px.
// Teď to skáče po 3px.“ Nota se musí trefit do velikosti osnovy V NOTÁCH, a tam je
// každý pixel znát — u textu zůstává krok 3 (tam je to jedno a ubývá to zbytečně
// pomalu). Proto vlastní konstanta, ne TEXT_SIZE_STEP.
const NOTE_SIZE_STEP = 1;
const noteSize = ref(30);        // velikost, se kterou se vloží další nota
const noteSizeDraft = ref(30);   // hodnota v dialogu (uloží se až potvrzením)
function clampNoteSize(v) { return clampTextSize(v); }
function loadNoteSize() {
  try {
    const raw = localStorage.getItem('noty.noteSize');
    if (raw != null) { const v = clampNoteSize(raw); noteSize.value = v; noteSizeDraft.value = v; }
  } catch (e) { /* soukromý režim prohlížeče — jede se s výchozí */ }
}
function saveNoteSize() {
  try { localStorage.setItem('noty.noteSize', String(noteSize.value)); } catch (e) { /* viz výše */ }
}
function bumpNoteSize(dir) {
  noteSizeDraft.value = clampNoteSize(noteSizeDraft.value + dir * NOTE_SIZE_STEP);
}

// --- Zrcadlení noty (Jan, Oct 2026): „možnost noty zrcadlově otočit, horizontálně
// --- i vertikálně“ ---------------------------------------------------------------
// Zrcadlí se KOLEM BODU UKOTVENÍ (střed hlavičky na účaří), takže hlavička zůstane
// přesně tam, kam uživatel klepl — mění se jen to, na kterou stranu jde nožička.
// Vertikální zrcadlení NENÍ totéž co „nožička dolů“ z nabídky: tam se nožička i
// přesune na druhou stranu hlavičky, zrcadlení ji nechá na stejné straně.
// Volba se ZÁMĚRNĚ NEPAMATUJE (na rozdíl od velikosti): zrcadlení je vlastnost jedné
// noty, ne skladby, takže další nota začíná nezrcadlená.
const noteFlipX = ref(false);
const noteFlipY = ref(false);
// Tečka (tečkovaný rytmus) je VLASTNOST NOTY, stejně jako zrcadlení — volba se
// proto nepamatuje pro další vložení (jinak by uživatel jednou tečkovanou notou
// „nakazil“ všechny další). Do dat se ukládá jako `dot: true`.
const noteDotDraft = ref(false);
// Transformace pro SVG <text>: měřítko kolem ukotvení (translate → scale → zpět).
// Bez zrcadlení vrací undefined, aby se atribut vůbec nevypsal.
// Svisle se u not s nožičkou překlápí VÝMĚNOU GLYFU (viz NOTE_DIR_SWAP), takže
// měřítko svisle se použije jen tam, kde protějšek neexistuje (celá nota, pomlky).
function noteMirrorY(it) {
  if (!it || it.tool !== 'note' || !it.flipY) return false;
  return !NOTE_DIR_SWAP[String(it.text || '').trim().toLowerCase()];
}
function noteFlipTransform(it) {
  if (!it || it.tool !== 'note' || it.x == null || it.y == null) return undefined;
  const my = noteMirrorY(it);
  if (!it.flipX && !my) return undefined;
  const sx = it.flipX ? -1 : 1, sy = my ? -1 : 1;
  return `translate(${it.x} ${it.y}) scale(${sx} ${sy}) translate(${-it.x} ${-it.y})`;
}
// Přepnutí zrcadlení v dialogu (před vložením). Propíše se i do rozpracované noty,
// aby náhled na stránce ukazoval totéž co mini náhled v dialogu.
function toggleFlip(axis) {
  if (axis === 'x') noteFlipX.value = !noteFlipX.value;
  else noteFlipY.value = !noteFlipY.value;
  const it = activeItem.value;
  if (it && it.tool === 'note' && editingAnnotationId.value === it.id) {
    it.flipX = noteFlipX.value;
    it.flipY = noteFlipY.value;
  }
}
// Přepnutí tečky v dialogu (před vložením). Propíše se i do rozpracované noty,
// aby náhled na stránce ukazoval totéž co náhled v dialogu.
function toggleNoteDotDraft() {
  noteDotDraft.value = !noteDotDraft.value;
  const it = activeItem.value;
  if (it && it.tool === 'note' && editingAnnotationId.value === it.id) {
    it.dot = noteDotDraft.value;
  }
}
// Přepnutí tečky u UŽ VLOŽENÉ noty (pás úprav nástroje Ruka).
function toggleNoteDot(it) {
  if (!it || it.tool !== 'note') return;
  it.dot = !it.dot;
  noteDotDraft.value = !!it.dot;
  saveAnnotations();
}
// Přepnutí zrcadlení u UŽ VLOŽENÉ noty (pás úprav nástroje Ruka).
function toggleNoteFlip(it, axis) {
  if (!it || it.tool !== 'note') return;
  if (axis === 'x') it.flipX = !it.flipX;
  else it.flipY = !it.flipY;
  noteFlipX.value = !!it.flipX;
  noteFlipY.value = !!it.flipY;
  saveAnnotations();
}

// --- Pomocné linky u noty (ovládání v okně noty i v pásu úprav) -----------
// Volba se NEPAMATUJE pro další notu (stejně jako zrcadlení a tečka): linky
// patří jedné notě podle toho, kam ji uživatel v notách položil.
const noteLedgersDraft = ref(0);
const noteLedgerSideDraft = ref('down');   // 'down' = linky jdou dolů, 'up' = nahoru
const noteLedgerGapDraft = ref(false);     // nota leží v mezeře (první linka o půl mezery dál)
function applyLedgerDraft(it) {
  if (!it || it.tool !== 'note') return;
  it.ledgers = noteLedgersDraft.value;
  it.ledgerSide = noteLedgerSideDraft.value;
  it.ledgerGap = noteLedgerGapDraft.value;
}
// Propíše volbu do rozpracované noty, aby náhled na stránce ukazoval totéž
// co okno (náhled nesmí lhát).
function syncLedgerDraft() {
  const it = activeItem.value;
  if (it && it.tool === 'note' && editingAnnotationId.value === it.id) applyLedgerDraft(it);
}
function bumpLedgers(dir) {
  noteLedgersDraft.value = Math.max(0, Math.min(NOTE_LEDGER_MAX, noteLedgersDraft.value + dir));
  syncLedgerDraft();
}
function setLedgerSide(side) {
  noteLedgerSideDraft.value = side === 'up' ? 'up' : 'down';
  syncLedgerDraft();
}
function toggleLedgerGap() {
  noteLedgerGapDraft.value = !noteLedgerGapDraft.value;
  syncLedgerDraft();
}
// Otevření okna u UŽ VLOŽENÉ noty musí ukázat JEJÍ linky, ne připravené číslo.
function loadLedgerDraft(it) {
  noteLedgersDraft.value = Math.max(0, Math.min(NOTE_LEDGER_MAX, Number(it && it.ledgers) || 0));
  noteLedgerSideDraft.value = it && it.ledgerSide === 'up' ? 'up' : 'down';
  noteLedgerGapDraft.value = !!(it && it.ledgerGap);
}
// Pás úprav (nástroj Ruka) — mění UŽ VLOŽENOU notu.
function setLedgersOf(it, n) {
  if (!it || it.tool !== 'note') return;
  it.ledgers = Math.max(0, Math.min(NOTE_LEDGER_MAX, n));
  noteLedgersDraft.value = it.ledgers;
  saveAnnotations();
}
function setLedgerSideOf(it, side) {
  if (!it || it.tool !== 'note') return;
  it.ledgerSide = side === 'up' ? 'up' : 'down';
  noteLedgerSideDraft.value = it.ledgerSide;
  saveAnnotations();
}
function toggleLedgerGapOf(it) {
  if (!it || it.tool !== 'note') return;
  it.ledgerGap = !it.ledgerGap;
  noteLedgerGapDraft.value = !!it.ledgerGap;
  saveAnnotations();
}

// NÁHLED NOTY PŘESNĚ TAK, JAK SE VLOŽÍ (Jan, Nov 2026: „aby viděl, co bude
// vkládat, ještě než to reálně vloží“). Dřív to byl jen glyf — teď je v náhledu
// i tečka tečkovaného rytmu a pomocné linky, zrcadlení i barva.
// Kreslí se jako SVG ve STEJNÉ geometrii jako v notách (`noteLedgers`,
// `noteDot`, `noteStroke`, `noteFlipTransform`).
// ⚠️ MĚŘÍTKO JE PEVNÉ PRO VŠECHNY HODNOTY (Jan, Nov 2026: „celá nota je
// v náhledu o hodně větší než ostatní, měla by být proporčně stejně“). Dřív se
// viewBox počítal z OTISKU konkrétní noty a náhled se natáhl na pevnou výšku —
// celá nota (nízký otisk) proto měla hlavičku 3× větší než nota s nožičkou.
// Teď platí 1 em noty = NOTE_PREVIEW_EM_PX px a viewBox se jen ROZŠIŘUJE, když
// nota potřebuje víc místa (pomocné linky, zrcadlení). Velikost noty se přitom
// nemění — roste jen plátno, do kterého je nakreslená.
const NOTE_PREVIEW_EM_PX = 120;   // ~1,2 em vysoké plátno ≈ 145 px
const NOTE_PREVIEW_MIN_EM = { x0: -0.42, y0: -0.95, x1: 0.72, y1: 0.25 };
const notePreview = computed(() => {
  const s = noteSizeDraft.value;
  const key = String(annotTextDraft.value || '').trim() || 'ctvrt_h';
  const it = {
    tool: 'note', text: key, x: 0, y: 0, size: s, color: annotColor.value,
    flipX: noteFlipX.value, flipY: noteFlipY.value,
    dot: noteDotDraft.value,
    ledgers: noteLedgersDraft.value,
    ledgerSide: noteLedgerSideDraft.value,
    ledgerGap: noteLedgerGapDraft.value,
  };
  const ink = noteInkBox(it) || { x: -s / 2, y: -s / 2, w: s, h: s };
  // Společné minimum plátna (v px) + otisk konkrétní noty s malým dýcháním.
  // Plátno se NIKDY nezmenšuje pod minimum (aby měřítko drželo stejné) a otisk
  // se v něm VŽDY vycentruje — jinak nota sedí nízko, protože minimum počítá
  // s místem pro nožičku nahoru.
  const pad = Math.max(1, s * 0.05);
  const vbW = Math.max(NOTE_PREVIEW_MIN_EM.x1 * s - NOTE_PREVIEW_MIN_EM.x0 * s, ink.w + 2 * pad);
  const vbH = Math.max(NOTE_PREVIEW_MIN_EM.y1 * s - NOTE_PREVIEW_MIN_EM.y0 * s, ink.h + 2 * pad);
  const cx = ink.x + ink.w / 2;
  const cy = ink.y + ink.h / 2;
  const x0 = cx - vbW / 2;
  const y0 = cy - vbH / 2;
  return {
    it,
    vb: `${x0.toFixed(2)} ${y0.toFixed(2)} ${vbW.toFixed(2)} ${vbH.toFixed(2)}`,
    // Rámeček náhledu dostane skutečnou velikost v px → měřítko (px na em) je
    // stejné pro každou notu, jen plátno je podle potřeby větší.
    w: Math.round((vbW / s) * NOTE_PREVIEW_EM_PX),
    h: Math.round((vbH / s) * NOTE_PREVIEW_EM_PX),
    glyph: noteGlyphFor(key, noteFlipY.value).text,
    transform: noteFlipTransform(it),
    stroke: noteStroke(it),
    lines: noteLedgers(it),
    dot: noteDot(it),
  };
});

// --- Dynamika: psaný text -> SMuFL kód (font NotyDyn, blok U+E520-U+E549) ---
// Uživatel píše "mf", "sfz", "fp" atd. — v notačním fontu je každá dynamika
// JEDEN glyf na vlastním kódu, nikoli ASCII písmena. Bez tohoto překladu by
// se zobrazila prázdná/nesmyslná místa (ASCII písmena v tom fontu nejsou).
// Všechny kódy a jejich šířky ověřené z fontu (advance width v em).
const DYN_GLYPHS = {
  pppppp: 0xE527, ppppp: 0xE528, pppp: 0xE529, ppp: 0xE52A,
  pp: 0xE52B, p: 0xE520, mp: 0xE52C, mf: 0xE52D, pf: 0xE52E,
  ffffff: 0xE533, fffff: 0xE532, ffff: 0xE531, fff: 0xE530,
  ff: 0xE52F, f: 0xE522,
  fp: 0xE534, fz: 0xE535, sfz: 0xE536, sf: 0xE524,
  sfp: 0xE537, sfpp: 0xE538, sz: 0xE539, szp: 0xE53A,
  sffz: 0xE53B, rf: 0xE523, rfz: 0xE53C, rfz2: 0xE53D,
  z: 0xE525, n: 0xE526,
};
// Normalizace: bez diakritiky/mezer, malá písmena (uživatel může psát "mf ", "MF")
function dynKey(raw) {
  return String(raw || '').trim().toLowerCase().replace(/\s+/g, '');
}
// Přeloží napsaný text na SMuFL znak(y). Když výraz v mapě není, vrátí text
// beze změny (radši nic než rozbité znaky) — a vrátí i příznak, že chybí.
function dynGlyph(raw) {
  const k = dynKey(raw);
  const cp = DYN_GLYPHS[k];
  if (cp) return { text: String.fromCodePoint(cp), known: true };
  return { text: String(raw || ''), known: false };
}
// Šířka dynamiky v em (z metrik fontu) — pro přesný rámeček výběru.
// Když výraz neznáme, odhadneme (0,42 em na znak) — jen pro rámeček, ne pro text.
const DYN_ADV = {
  pppppp: 2.1240, ppppp: 1.7760, pppp: 1.4170, ppp: 1.0720, pp: 0.7270, p: 0.3650,
  mp: 0.8260, mf: 0.7970, pf: 0.7700,
  ffffff: 1.5500, fffff: 1.3100, ffff: 1.0700, fff: 0.8310, ff: 0.6090, f: 0.3640,
  fp: 0.6190, fz: 0.4970, sfz: 0.6040, sf: 0.2290, sfp: 0.8460, sfpp: 1.1980,
  sz: 0.7320, szp: 1.0750, sffz: 0.9640, rf: 0.2770, rfz: 0.6250, rfz2: 0.7440,
  z: 0.2440, n: 0.3080,
};
function dynAdvEm(raw) {
  const k = dynKey(raw);
  if (DYN_ADV[k] != null) return DYN_ADV[k];
  return 0.42 * Math.max(1, String(raw || '').length);
}
// Text k vykreslení: dynamika/značka = SMuFL znak (font NotyDyn), ostatní = jak je
function annotDisplayText(it) {
  if (!it) return '';
  if (it.tool === 'dynamic') return dynGlyph(it.text).text;
  if (it.tool === 'mark') return markGlyph(it.text).text;
  if (it.tool === 'note') return noteGlyphFor(it.text, it.flipY).text;
  return it.text || '';
}
// Je to dynamika/značka/nota, kterou font neumí? (zvýrazníme v náhledu, ať uživatel ví)
function dynUnknown(it) {
  if (!it || !it.text) return false;
  if (it.tool === 'dynamic') return !dynGlyph(it.text).known;
  if (it.tool === 'mark') return !markGlyph(it.text).known;
  if (it.tool === 'note') return !noteGlyphFor(it.text, it.flipY).known;
  return false;
}

// --- Značky pro výšky not: posuvky, ozdoby a artikulace ---
// Stejný princip jako dynamika: každá značka je JEDEN glyf v notačním fontu
// NotyDyn (SMuFL), ne ASCII znak. Uživatel klepne na dlaždici v novém nástroji
// „Značky" a značka se položí na noty; rukou se přesune, guma ji smaže.
// Kódy i šířky jsou ověřené z fontu (advance width v em).
const MARK_GROUPS = [
  {
    label: 'Posuvky',
    items: [
      { key: 'bb',    label: 'dvojité béčko',   cp: 0xE264 },
      { key: 'b',     label: 'béčko',           cp: 0xE260 },
      { key: 'odr',   label: 'odrážka',         cp: 0xE261 },
      { key: 'k',     label: 'křížek',          cp: 0xE262 },
      { key: 'kk',    label: 'dvojitý křížek',  cp: 0xE263 },
    ],
  },
  {
    label: 'Ozdoby',
    items: [
      { key: 'trylek', label: 'trylek',           cp: 0xE566 },
      { key: 'obal',   label: 'obal',             cp: 0xE567 },
      { key: 'obalo',  label: 'obrácený obal',    cp: 0xE568 },
      { key: 'trylks', label: 'kratší trylek',    cp: 0xE56C },
      { key: 'mord',   label: 'mordent',          cp: 0xE56D },
    ],
  },
  {
    label: 'Drobnosti',
    items: [
      { key: 'ferm',  label: 'fermata (koruna)', cp: 0xE4C0 },
      { key: 'cez',   label: 'cezura',           cp: 0xE4D1 },
      { key: 'dech',  label: 'dech',             cp: 0xE4CE },
      { key: 'akc',   label: 'akcent',           cp: 0xE4A0 },
      { key: 'stacc', label: 'staccato',         cp: 0xE4A2 },
      { key: 'ten',   label: 'tenuto',           cp: 0xE4A4 },
    ],
  },
];
// Šířky glyfů (advance width v em) — pro přesný rámeček výběru i hit-test.
// Musí odpovídat fontu; když se sem dostane špatné číslo, rámeček a klikatelná
// plocha se rozejdou (přesně ta vada, kterou u dynamiky řeší DYN_ADV).
const MARK_ADV = {
  bb: 0.413, b: 0.226, odr: 0.168, k: 0.249, kk: 0.250,
  trylek: 0.521, obal: 0.460, obalo: 0.457, trylks: 0.730, mord: 0.729,
  ferm: 0.605, cez: 0.385, dech: 0.153, akc: 0.339, stacc: 0.084, ten: 0.338,
};
const MARK_LOOKUP = (() => {
  const m = new Map();
  for (const g of MARK_GROUPS) for (const it of g.items) m.set(it.key, it);
  return m;
})();
// Povolené klíče značek — pro validaci uložených anotací (viz markGlyph).
const MARK_KEYS = new Set(MARK_LOOKUP.keys());
function markGlyph(raw) {
  const k = String(raw || '').trim().toLowerCase();
  if (!MARK_KEYS.has(k)) return { text: '', known: false };
  return { text: String.fromCodePoint(MARK_LOOKUP.get(k).cp), known: true };
}
function markAdvEm(raw) {
  const k = String(raw || '').trim().toLowerCase();
  return MARK_ADV[k] != null ? MARK_ADV[k] : 0.5;
}
function markLabel(raw) {
  const it = MARK_LOOKUP.get(String(raw || '').trim().toLowerCase());
  return it ? it.label : '';
}
// Je to notační text? (dynamika i značky se vykreslují fontem NotyDyn)
function isNotationText(it) {
  return !!it && (it.tool === 'dynamic' || it.tool === 'mark' || it.tool === 'note');
}
// Rodiny anotací, které se umisťují klepnutím a nesou `x`/`y` (dialogy, přesun
// rukou, sledování prstu). JEDNO místo pro všechny sourozenecké kontroly —
// nová rodina se přidá sem a nepropadne na pěti místech zvlášť (přesně ta vada,
// kdy „někde to funguje a někde ne“).
const TEXT_ANNOT_TOOLS = new Set(['text', 'dynamic', 'mark', 'note', 'barnumber']);
// Bere i nástroj (řetězec) i hotový prvek — volá se obojím: `isTextAnnot(tool.value)`.
function isTextAnnot(x) {
  return TEXT_ANNOT_TOOLS.has(typeof x === 'string' ? x : (x && x.tool));
}
// Klepnutí na dlaždici značky: vyplní klíč a rovnou potvrdí.
// Stejná past jako u dynamiky — dialog se otevírá až po ZVEDNUTÍ pera, a tentýž
// dotyk se vzápětí vyřídí jako kompatibilitní `click`; dlaždice proto reaguje na
// POLOŽENÍ (pointerdown), na které zbloudilá událost nedosáhne.
function pickMark(k) {
  annotTextDraft.value = k;
  confirmTextAnnot();
}

// --- Vkládání not: notové hodnoty a pomlky (SMuFL, blok „Individual notes") ---
// Stejný princip jako Značky: dlaždice položí JEDEN glyf z fontu NotyDyn na osnovu.
// Kódy, šířky (adv) i obrysové meze (box = x0, x1, y0, y1 v em; kladné y = nahoru
// jako v fontu) jsou VYČTENÉ Z FONTU (fontTools), ne odhadem — stejné číslo platí
// pro rámeček výběru I pro plochu, na kterou se dá klepnout. Nota je posazená na
// účaří (střed hlavičky = účaří), takže hlavička sedne na místo klepnutí.
const NOTE_GROUPS = [
  {
    // V nabídce je JEDNA dlaždice na hodnotu (směr nožičky se přepíná zrcadlením
    // svisle) — Jan: „po výběru délky noty jsou tam zbytečně i ty zrcadlené
    // varianty. Stačí možnost to otočit.“ Varianty „_d“ proto zůstávají v datech
    // (kvůli UŽ ULOŽENÝM notám a kvůli výměně glyfu při svislém zrcadlení), ale
    // dlaždici nedostanou (`hide`).
    // `dotAt` = poloha tečky pro TEČKOVANÝ rytmus v em: [dx, dy] od ukotvení
    // (dx vpravo od středu, dy NAD účařím). Font NotyDyn tečku jako glyf nemá
    // (změřeno: v cmap nejsou U+E1E7 ani jiné tečky), takže se kreslí kruhem
    // vedle noty. dx u not vychází z PRAVÉHO OKRAJE HLAVIČKY (ne z celého glyfu) —
    // u osminové noty sahá box až za praporek, tečka ale patří hned za hlavičku.
    label: 'Noty',
    items: [
      { key: 'cela',     label: 'celá nota',              cp: 0xE1D2, adv: 0.4590, box: [0.0000, 0.4590, -0.1370, 0.1360], dotAt: [0.4300, 0.0000] },
      { key: 'pulova_h', label: 'půlová nota',            cp: 0xE1D3, adv: 0.3410, box: [0.0000, 0.3410, -0.1450, 0.8750], dotAt: [0.3700, 0.0000] },
      { key: 'ctvrt_h',  label: 'čtvrťová nota',          cp: 0xE1D5, adv: 0.3320, box: [0.0000, 0.3320, -0.1410, 0.8750], dotAt: [0.3700, 0.0000] },
      { key: 'osm_h',    label: 'osminová nota',          cp: 0xE1D7, adv: 0.5660, box: [0.0000, 0.5660, -0.1380, 0.8730], dotAt: [0.3700, 0.0000] },
      { key: 'sestn_h',  label: 'šestnáctinová nota',     cp: 0xE1D9, adv: 0.5810, box: [0.0000, 0.5810, -0.1380, 0.8730], dotAt: [0.3700, 0.0000] },
      { key: 'pulova_d', label: 'půlová nota (dolů)',     cp: 0xE1D4, adv: 0.3410, box: [0.0000, 0.3410, -0.8750, 0.1450], hide: true, dotAt: [0.3700, 0.0000] },
      { key: 'ctvrt_d',  label: 'čtvrťová nota (dolů)',   cp: 0xE1D6, adv: 0.3320, box: [0.0000, 0.3320, -0.8750, 0.1410], hide: true, dotAt: [0.3700, 0.0000] },
      { key: 'osm_d',    label: 'osminová nota (dolů)',   cp: 0xE1D8, adv: 0.3320, box: [0.0000, 0.3320, -0.8820, 0.1410], hide: true, dotAt: [0.3700, 0.0000] },
      { key: 'sestn_d',  label: 'šestnáctinová nota (dolů)', cp: 0xE1DA, adv: 0.3320, box: [0.0000, 0.3320, -0.8830, 0.1410], hide: true, dotAt: [0.3700, 0.0000] },
    ],
  },
  {
    // U pomlk sedí tečka v MEZEŘE NAD pomlkou (jako v notovém písmě), proto
    // dy = horní okraj otisku + půl notové mezery (0,125 em).
    label: 'Pomlky',
    items: [
      { key: 'poml_cela',  label: 'pomlka celá',          cp: 0xE4E3, adv: 0.2830, box: [0.0000, 0.2820, -0.1350, 0.0090], dotAt: [0.3400, 0.1340] },
      { key: 'poml_pul',   label: 'pomlka půlová',        cp: 0xE4E4, adv: 0.2830, box: [0.0000, 0.2820, -0.0020, 0.1420], dotAt: [0.3400, 0.2670] },
      { key: 'poml_ctvrt', label: 'pomlka čtvrťová',      cp: 0xE4E5, adv: 0.2700, box: [0.0010, 0.2700, -0.3750, 0.3730], dotAt: [0.3350, 0.4980] },
      { key: 'poml_osm',   label: 'pomlka osminová',      cp: 0xE4E6, adv: 0.2500, box: [0.0000, 0.2470, -0.2510, 0.1740], dotAt: [0.3250, 0.2990] },
      { key: 'poml_sestn', label: 'pomlka šestnáctinová', cp: 0xE4E7, adv: 0.3200, box: [0.0000, 0.3200, -0.5000, 0.1790], dotAt: [0.3600, 0.3040] },
    ],
  },
];
const NOTE_LOOKUP = (() => {
  const m = new Map();
  for (const g of NOTE_GROUPS) for (const it of g.items) m.set(it.key, it);
  return m;
})();
const NOTE_KEYS = new Set(NOTE_LOOKUP.keys());
// Výměna směru nožičky. Klíč nese VÝCHOZÍ směr („_h“), směr DOLŮ drží `flipY`.
// ⚠️ Svislé zrcadlení u not s nožičkou NENÍ překlopení obrázku, ale VÝMĚNA GLYFU:
// v Bravuře má „nožička dolů“ (noteQuarterDown) nožičku na druhé straně hlavičky
// než zrcadlový obraz noty s nožičkou nahoru (v fontu je to vidět: u „_d“ je
// nožička vlevo, u překlopeného „_h“ by zůstala vpravo). Noty v notách vypadají
// tak, jak je kreslí `_d`, proto se svislé zrcadlení dělá výměnou glyfu.
const NOTE_DIR_SWAP = {
  pulova_h: 'pulova_d', pulova_d: 'pulova_h',
  ctvrt_h: 'ctvrt_d',   ctvrt_d: 'ctvrt_h',
  osm_h: 'osm_d',       osm_d: 'osm_h',
  sestn_h: 'sestn_d',   sestn_d: 'sestn_h',
};
// Klíč, kterým se nota SKUTEČNĚ kreslí (zrcadlení svisle vymění směr nožičky).
function noteEffKey(raw, flipY) {
  const k = String(raw == null ? '' : raw).trim().toLowerCase();
  return (flipY && NOTE_DIR_SWAP[k]) ? NOTE_DIR_SWAP[k] : k;
}
function noteGlyphFor(raw, flipY) {
  const it = NOTE_LOOKUP.get(noteEffKey(raw, flipY));
  if (!it) return { text: '', known: false };
  return { text: String.fromCodePoint(it.cp), known: true };
}
function noteGlyph(raw) { return noteGlyphFor(raw, false); }
// Je to POMLKA? Pomlky nemají pomocné linky (Jan, Nov 2026: „pomlky nemusí mít
// možnost linek“) — linky patří notám, které leží mimo osnovu. Klíč pomlky
// začíná „poml“, takže se to pozná i po výměně směru nožičky.
function isRestKey(raw) {
  return /^poml/i.test(String(raw == null ? '' : raw).trim());
}
function noteLabel(raw, dot) {
  const it = NOTE_LOOKUP.get(String(raw || '').trim().toLowerCase());
  if (!it) return '';
  return dot ? `${it.label} s tečkou` : it.label;
}
// --- Tečkovaný rytmus -------------------------------------------------------
// Notační font tečku neobsahuje (změřeno: cmap nemá U+E1E7 ani jinou tečku),
// takže se tečka kreslí jako KRUH ve stejné barvě a se stejným ztlustňujícím
// tahem jako nota — výsledek vypadá jako součást glyfu. Poloha je v datech
// (`dotAt`), takže dlaždice, náhled, kreslení, výběr i vypálení do PDF počítají
// z jednoho čísla.
// Průměr tečky je v notách ~0,4 notové mezery (0,1 em), tedy POLOMĚR 0,05 em.
// Dřív tu bylo 0,1 em (průměr 0,8 mezery), takže tečka byla skoro tak velká jako
// hlavička noty (Jan, Nov 2026: „šla by tečka u not trochu zmenšit?“).
// Font NotyDyn tečku nemá, je to kruh — proto se ladí tady.
const NOTE_DOT_R_EM = 0.06;
function noteDotRaw(it) {
  if (!it || it.tool !== 'note' || !it.dot) return null;
  const n = NOTE_LOOKUP.get(noteEffKey(it.text, it.flipY));
  if (!n || !n.dotAt || it.x == null || it.y == null) return null;
  const s = it.size || noteSize.value;
  return { cx: it.x + n.dotAt[0] * s, cy: it.y - n.dotAt[1] * s, r: NOTE_DOT_R_EM * s };
}
// Tečka jako v SVG: zrcadlí se stejně jako nota, aby u překlopené noty
// (vodorovně i svisle) zůstala na správné straně.
function noteDot(it) {
  const d = noteDotRaw(it);
  if (!d) return null;
  if (it.flipX) d.cx = 2 * it.x - d.cx;
  if (noteMirrorY(it)) d.cy = 2 * it.y - d.cy;
  return d;
}

// --- Pomocné (příčné) linky u vložené noty --------------------------------
// Nota se vkládá VOLNĚ do not, takže aplikace neví, kde je osnova — a tím ani
// to, kolik pomocných linek nota potřebuje. Uživatel to proto řekne v okně
// noty: kolik linek (0–5), na kterou stranu od hlavičky leží osnova (Nahoru /
// Dolů) a jestli nota leží V MEZEŘE (pak je první linka o půl mezery dál).
// Jan, Nov 2026: „k notě přidat linku — když je nota nad osnovou nebo pod
// osnovou a jsou potřeba pomocné linky“.
// Rozměry jsou v em velikosti noty (1 em = celá osnova, tedy 4 notové mezery),
// takže drží při každé velikosti.
const NOTE_LEDGER_MAX = 5;
const NOTE_LEDGER_STEP_EM = 0.25;   // jedna notová mezera (řádek osnovy → řádek)
const NOTE_LEDGER_HALF_EM = 0.30;   // přesah linky do stran od hlavičky
function noteLedgers(it) {
  if (!it || it.tool !== 'note' || it.x == null || it.y == null) return [];
  // Pomlka nemá nožičku ani výšku — pomocné linky u ní nemají smysl.
  if (isRestKey(it.text)) return [];
  const n = Math.max(0, Math.min(NOTE_LEDGER_MAX, Math.round(Number(it.ledgers) || 0)));
  if (!n) return [];
  const s = it.size || noteSize.value;
  const step = NOTE_LEDGER_STEP_EM * s;
  const half = NOTE_LEDGER_HALF_EM * s;
  const sign = it.ledgerSide === 'up' ? -1 : 1;   // strana, na které leží osnova
  const gap = it.ledgerGap ? 0.5 : 0;             // nota v mezeře → první linka o půl mezery
  const out = [];
  for (let k = 0; k < n; k++) {
    const y = it.y + sign * (gap + k) * step;
    out.push({ x1: it.x - half, y1: y, x2: it.x + half, y2: y });
  }
  return out;
}
// Rámeček výběru i hit-test pro notu: SKUTEČNÉ obrysové meze glyfu z fontu.
// Kreslí se s text-anchor="middle", takže počátek glyfu leží o půl šířky VLEVO
// od `it.x`; svisle je účaří v `it.y` a kladné y fontu jde na obrazovce NAHORU.
// Kdyby se sem dostalo jiné číslo než do rámečku, rámeček a klikatelná plocha se
// rozejdou — u noty je to vidět víc než u značek, protože nožička je vysoká.
function noteInkBox(it) {
  // Bere SKUTEČNĚ kreslený glyf (po výměně směru nožičky) — jeho obrys i šířku.
  const n = NOTE_LOOKUP.get(noteEffKey(it.text, it.flipY));
  if (!n || it.x == null || it.y == null) return null;
  const s = it.size || noteSize.value;
  const [bx0, bx1, by0, by1] = n.box;
  let x0 = it.x + (bx0 - n.adv / 2) * s;
  let x1 = it.x + (bx1 - n.adv / 2) * s;
  let y0 = it.y - by1 * s;
  let y1 = it.y - by0 * s;
  // Stejné zrcadlení, jaké kreslí noteFlipTransform — jinak by rámeček výběru
  // i hit-test zůstaly na NEzrcadlené straně a nota by se „dala vybrat jen jinde“.
  if (it.flipX) { const a = 2 * it.x - x1; x1 = 2 * it.x - x0; x0 = a; }
  if (noteMirrorY(it)) { const a = 2 * it.y - y1; y1 = 2 * it.y - y0; y0 = a; }
  // Tečka tečkovaného rytmu leží VEDLE noty — musí být uvnitř rámečku výběru
  // i klikatelné plochy, jinak by se dala „vybrat jen za notu“.
  const d = noteDot(it);
  if (d) {
    if (d.cx - d.r < x0) x0 = d.cx - d.r;
    if (d.cx + d.r > x1) x1 = d.cx + d.r;
    if (d.cy - d.r < y0) y0 = d.cy - d.r;
    if (d.cy + d.r > y1) y1 = d.cy + d.r;
  }
  // Pomocné linky leží vždy souměrně kolem hlavičky — musí být v rámečku výběru
  // i v klikatelné ploše, jinak by se nota dala „vybrat jen za hlavičku“.
  for (const l of noteLedgers(it)) {
    if (l.x1 < x0) x0 = l.x1;
    if (l.x2 > x1) x1 = l.x2;
    if (l.y1 < y0) y0 = l.y1;
    if (l.y1 > y1) y1 = l.y1;
  }
  return { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
}
// Dlaždice noty se musí vycentrovat na CELÝ OTISK noty, ne na účaří (Jan: „obrázky
// not [jsou] zarovnané na střed podle bříška. Měly by být zarovnané na střed celé.
// Nožičky jsou teď mimo tlačítka.“). CSS (flex) vycentruje ÚČAŘÍ — font NotyDyn má
// souměrné ascent/descent (2,012 em obojí), takže účaří padne přesně do středu
// dlaždice. Otisk noty ale visí NAD účařím: u noty s nožičkou o (y0+y1)/2 em, což je
// při 26 px skoro 10 px. Tímtéž posunem se dorovná (stejný princip jako kalibrace
// ikony nástroje v CSS — tam vyšlo 8,5 px při 24 px, což je 0,367 em × 24 px).
const NOTE_TILE_PX = 26;   // musí odpovídat font-size v .dyn-btn
function noteTileNudge(key, flipY) {
  const n = NOTE_LOOKUP.get(noteEffKey(key, flipY));
  if (!n) return 0;
  // Střed otisku je `cy` em NAD účařím → na obrazovce je o `cy × px` VÝŠ, takže ho
  // musíme posunout DOLŮ (kladné translateY = dolů). Opačné znaménko notu vystrčí
  // z dlaždice ještě víc (nožička ven) — proto se to měří.
  const cy = (n.box[2] + n.box[3]) / 2;
  return Number((cy * NOTE_TILE_PX).toFixed(2));
}
// Tloušťka nožičky noty. Font kreslí nožičku 0,030 em (0,12 notové mezery, doporučení
// SMuFL) — při velikosti 30 je to jen 0,9 px, takže na obrazovce šedne a působí tence
// (Jan: „Nešla by nožička noty udělat o trochu tlustší?“). Tloušťku jednoho tahu UVNITŘ
// glyfu měnit nelze, proto se celý obrys obtáhne (stroke + `paint-order: stroke`) —
// nožička se tím ztluští relativně nejvíc, hlavička jen o ~8 %. Hodnota je v em, takže
// drží i při jiné velikosti noty. Změřeno `scripts/diag-note-stem-thickness.py`.
const NOTE_STEM_GAIN = 0.025;
function noteStroke(it) {
  return it.tool === 'note' ? Number((it.size * NOTE_STEM_GAIN).toFixed(2)) : 0;
}
// Klepnutí na dlaždici noty jen VYPLNÍ klíč — nota se NEvkládá hned. Uživatel
// tak vidí v náhledu velikost, tečku, zrcadlení i pomocné linky a potvrdí to
// tlačítkem „Uložit“ (Jan, Nov 2026: „aby viděl, co bude vkládat, ještě než to
// reálně vloží“). Po potvrzení se nástroj sám přepne na ruku a nota se označí,
// takže se s ní dá hned hýbat (Jan: „po vložení noty by se nota automaticky
// měla označit“).
// Dlaždice reaguje na POLOŽENÍ (pointerdown), ne na `click` — viz pickMark.
function pickNote(k) {
  // Dlaždice notu NEVKLÁDÁ hned — jen ji vloží do náhledu, aby uživatel viděl
  // velikost, tečku i pomocné linky JEŠTĚ PŘED vložením a potvrdil tlačítkem
  // „Uložit“ (Jan, Nov 2026).
  annotTextDraft.value = k;
}

// Nabídka dynamik v dialogu — pořadí odpovídá běžnému notačnímu úzu (od slabé k silné).
// glyph = hotový znak z fontu, takže uživatel vidí přesně to, co dostane.
const DYN_PICK = [
  'ppp', 'pp', 'p', 'mp', 'mf', 'f', 'ff', 'fff',
  'fp', 'sf', 'sfz', 'fz', 'rf', 'rfz', 'sffz', 'sfp', 'n',
].map(k => ({ key: k, glyph: dynGlyph(k).text }));
// Klepnutí na dlaždici: vyplní text a rovnou potvrdí (méně klikání na tabletu).
// POZOR: dlaždice reaguje na POLOŽENÍ prstu/pera (pointerdown), ne na `click`.
// Dialog dynamiky se otevírá až po ZVEDNUTÍ pera, kterým uživatel dynamiku umístil.
// Tentýž dotyk ale prohlížeč vyřídí i jako kompatibilitní `click` — ten spadne
// DO právě otevřeného dialogu, vybere dlaždici ležící pod místem položení pera
// a okno hned zavře. Uživatel to vidí jako „okno se neotevře a rovnou se vloží
// dynamika, pokaždé jiná". Na `pointerdown` tahle zbloudilá událost nedosáhne,
// protože vzniká až po něm.
function pickDyn(k) {
  annotTextDraft.value = k;
  confirmTextAnnot();
}
// Je dialog „ozbrojený"? Tj. položil uživatel prst/pero UVNITŘ dialogu?
// Dialog se otevírá až po zvednutí pera, a tentýž dotyk se vzápětí vyřídí jako
// kompatibilitní `click` — ten spadne do už otevřeného dialogu a může vybrat
// dlaždici pod místem položení pera (jiná dynamika) nebo stisknout Zrušit
// (okno jako by se vůbec neotevřelo). Takové klepnutí nemá v dialogu co dělat:
// přijmeme jen klepnutí, jemuž předcházelo položení prstu uvnitř dialogu.
const dialogArmed = ref(false);
watch(editingAnnotationId, (id) => { dialogArmed.value = false; });
function onDialogClickCapture(e) {
  if (dialogArmed.value) { dialogArmed.value = false; return; }
  e.preventDefault();
  e.stopPropagation();
}

// --- Stejná past u LIŠTY ÚPRAV (Jan, Oct 2026) ---------------------------
// Jan: „Když vyberu nástroj ‚ruka‘ a vyberu prvek, který je přímo na pozici
// tlačítka ‚smazat‘ u okna pro editaci prvku, tak se rovnou smaže. Jak kdyby se
// označení nástrojem ruka rovnou počítalo i jako pokyn po smazání.“
//
// Příčina je táž jako u dialogu dynamiky: výběr prvku vzniká už v `pointerdown`
// (`onLayerDown` → `editingId = hit.id`), takže lišta úprav se vykreslí POD PRSTEM
// a tentýž dotyk prohlížeč vzápětí vyřídí jako kompatibilitní `click` — ten
// dopadne na to, co je teď na tom místě, tedy na tlačítko lišty (🗑, ✏️, ±, ✓).
//
// Proto lišta přijme jen klepnutí, jemuž předcházelo POLOŽENÍ uvnitř sebe.
// Platí pro CELOU lištu, ne jen pro koš — pod prstem může být kterékoli tlačítko.
const editBarArmed = ref(false);
watch(editingId, () => { editBarArmed.value = false; });

// --- UMÍSTĚNÍ PÁSU ÚPRAV U OZNAČENÉHO PRVKU -------------------------------
// Lišta dřív visela vždy nahoře uprostřed displeje — u prvku dole v notách byla
// daleko od prstu a uživatel tápal, čeho se lišta týká. Teď se objeví HNED
// U PRVKU: pod ním, a když se tam nevejde, nad ním; nikdy prvek nepřekryje a
// nikdy nevyčnívá z displeje (Jan, Nov 2026).
const editBarEl = ref(null);
const editBarPos = ref(null);    // {left, top} ve viewportu; null = výchozí (střed nahoře)
const EDIT_BAR_GAP = 10;         // mezera mezi prvkem a lištou
const EDIT_BAR_MARGIN = 8;       // okraj displeje, za který lišta nesmí
const editBarStyle = computed(() => (editBarPos.value
  ? { left: editBarPos.value.left + 'px', top: editBarPos.value.top + 'px', transform: 'none' }
  : {}));
function editBarTarget() {
  const it = editingAnnot.value
    || (editingId.value ? annotations.value.items.find(x => x.id === editingId.value) : null);
  return it || null;
}
function _rectsOverlap(a, b) {
  return a.left < b.right - 0.5 && a.right > b.left + 0.5
      && a.top < b.bottom - 0.5 && a.bottom > b.top + 0.5;
}
function placeEditBar() {
  const bar = editBarEl.value;
  if (!bar) return;
  const it = editBarTarget();
  const id = it && it.id;
  const g = id ? document.querySelector('.annot-layer g[data-id="' + CSS.escape(String(id)) + '"]') : null;
  if (!g) { editBarPos.value = null; return; }   // prvek není vykreslený → výchozí místo
  const r = g.getBoundingClientRect();
  const bw = bar.offsetWidth, bh = bar.offsetHeight;
  if (!bw || !bh) return;
  const vw = window.innerWidth, vh = window.innerHeight;
  const topBarEl = document.querySelector('.top-bar');
  const topLimit = Math.max(EDIT_BAR_MARGIN,
    topBarEl ? topBarEl.getBoundingClientRect().bottom + 4 : EDIT_BAR_MARGIN);
  const bottomLimit = vh - EDIT_BAR_MARGIN;
  const clampLeft = (l) => Math.max(EDIT_BAR_MARGIN, Math.min(l, vw - bw - EDIT_BAR_MARGIN));
  const centerX = () => clampLeft(r.left + r.width / 2 - bw / 2);
  const cand = [];
  // 1) pod prvkem, 2) nad prvkem, 3) vlevo/vpravo od prvku (krajní případy)
  const down = r.bottom + EDIT_BAR_GAP;
  if (down + bh <= bottomLimit) cand.push({ left: centerX(), top: Math.max(topLimit, down) });
  const up = r.top - bh - EDIT_BAR_GAP;
  if (up >= topLimit) cand.push({ left: centerX(), top: up });
  const rightSide = { left: Math.min(r.right + EDIT_BAR_GAP, vw - bw - EDIT_BAR_MARGIN),
                      top: Math.max(topLimit, Math.min(r.top, bottomLimit - bh)) };
  if (rightSide.left >= EDIT_BAR_MARGIN) cand.push(rightSide);
  const leftSide = { left: Math.max(EDIT_BAR_MARGIN, r.left - EDIT_BAR_GAP - bw),
                     top: Math.max(topLimit, Math.min(r.top, bottomLimit - bh)) };
  if (leftSide.left + bw <= vw - EDIT_BAR_MARGIN) cand.push(leftSide);
  // Vyber první místo, které prvek NEPŘEKRYJE; když žádné, to s nejmenším krytím.
  const elRect = { left: r.left, right: r.right, top: r.top, bottom: r.bottom };
  let best = null, bestArea = Infinity;
  for (const c of cand) {
    const box = { left: c.left, right: c.left + bw, top: c.top, bottom: c.top + bh };
    const ov = _rectsOverlap(box, elRect)
      ? Math.max(0, Math.min(box.right, elRect.right) - Math.max(box.left, elRect.left))
        * Math.max(0, Math.min(box.bottom, elRect.bottom) - Math.max(box.top, elRect.top))
      : 0;
    if (ov === 0) { best = c; bestArea = 0; break; }
    if (ov < bestArea) { bestArea = ov; best = c; }
  }
  if (!best) return;   // prvek je mimo displej (posun/zoom) — lišta zůstane nahoře
  // Poslední pojistka: lišta musí být CELÁ na displeji.
  editBarPos.value = {
    left: clampLeft(best.left),
    top: Math.max(topLimit, Math.min(best.top, bottomLimit - bh)),
  };
}
// Přemísti lištu, kdykoli se změní výběr, stránka, zoom, posun i velikost lišty
// (u noty je lišta vyšší než u textu — proto ResizeObserver, ne jen watcher).
// ⚠️ Watchery se registrují až v `onMounted`: `editingAnnot`, `cssW` i `cssH`
// jsou deklarované NÍŽ v souboru, takže na začátku setupu by spadly na TDZ.
let _editBarRO = null;
onMounted(() => {
  watch([editingId, editingAnnot, zoom, rot, panX, panY, currentPage, cssW, cssH],
    () => nextTick(placeEditBar));
  // Lišta musí prvek následovat i při TAŽENÍ a změně velikosti (mění se jen
  // souřadnice prvku, ne výběr) — jinak by při přesunu ujela z dohledu.
  watch(() => {
    const it = editBarTarget();
    return it ? [it.x, it.y, it.x1, it.y1, it.x2, it.y2, it.x3, it.y3,
                 it.width, it.height, it.size] : null;
  }, () => nextTick(placeEditBar));
  watch(editBarEl, (el) => {
    if (_editBarRO) { _editBarRO.disconnect(); _editBarRO = null; }
    if (el && typeof ResizeObserver !== 'undefined') {
      _editBarRO = new ResizeObserver(() => placeEditBar());
      _editBarRO.observe(el);
      nextTick(placeEditBar);
    }
  });
  window.addEventListener('resize', () => nextTick(placeEditBar));
});
function onEditBarClickCapture(e) {
  if (editBarArmed.value) { editBarArmed.value = false; return; }
  e.preventDefault();
  e.stopPropagation();
}

// Náhled zvýrazňovače při sběru bodů — stejná geometrie jako výsledek, takže
// uživatel hned vidí, že pás je vodorovně se čtečkou (i na otočené stránce).
// U obdélníku (dva body + výška) se pás ukáže už po PRVNÍM bodě, aby byla vidět
// zvolená výška — jinak by uživatel tapal naslepo.
const hlPreviewD = computed(() => {
  if (tool.value !== 'highlighter' || hlMode.value === 'free') return '';
  const pts = hlPoints.value;
  if (!pts.length) return '';
  let corners = null;
  if (hlMode.value === 'rect') {
    const a = pts[0];
    const b = pts[1] || {
      x: a.x + 120, y: a.y,
      cx: (a.cx != null ? a.cx : a.x) + 120, cy: a.cy != null ? a.cy : a.y,
    };
    corners = hlRectCorners([a, b], hlRectHeight.value);
  } else if (hlMode.value === 'drag') {
    // Tažení: náhled je přesně ten obdélník, který prst právě vybírá.
    if (pts.length < 2) return '';
    corners = hlDragCorners(pts[0], pts[1]);
  } else {
    if (pts.length < 2) return '';
    const fake = pts.length >= 3
      ? pts
      : [...pts, { x: pts[0].x + 60, y: pts[0].y, cx: (pts[0].cx != null ? pts[0].cx : pts[0].x) + 60, cy: pts[0].cy != null ? pts[0].cy : pts[0].y }];
    corners = hlCorners(fake);
  }
  if (!corners) return '';
  return 'M' + corners.map(q => `${q.x},${q.y}`).join('L') + 'Z';
});

const editingAnnot = computed(() =>
  editingId.value ? annotations.value.items.find(x => x.id === editingId.value) || null : null
);
// Ohraničující rámeček vybraného prvku (režim Upravit/ruka) — pro vizuální označení
const selectedBox = computed(() => {
  const it = editingAnnot.value;
  if (!it) return null;
  let x1 = Infinity, y1 = Infinity, x2 = -Infinity, y2 = -Infinity;
  if (isTextAnnot(it)) {
    // Nota: rámeček ze SKUTEČNÝCH obrysových mezí glyfu (noteInkBox) — stejné
    // číslo jako hit-test v itemBox, jinak se „dá vybrat jen někde“.
    const nb = it.tool === 'note' ? noteInkBox(it) : null;
    if (nb) {
      x1 = nb.x; y1 = nb.y; x2 = nb.x + nb.w; y2 = nb.y + nb.h;
    } else if (it.tool === 'text' && it.x != null && it.y != null) {
      // Text I ZNAČKA: přesně tentýž rám jako výběr i kreslení (textBorderBox) —
      // značka je na bod vycentrovaná, takže levé ukotvení posouvalo rám mimo ni.
      const r = textBorderBox(it);
      x1 = r.x; y1 = r.y; x2 = r.x + r.w; y2 = r.y + r.h;
    } else if (it.x != null && it.y != null) {
      const s = it.size || 20;
      // Dynamika/značka = glyf z fontu (šířka z metrik, ne odhad), text = odhad podle znaků
      let w;
      if (it.tool === 'dynamic') w = dynAdvEm(it.text) * s;
      else if (it.tool === 'mark') w = markAdvEm(it.text) * s;
      else w = it.text ? it.text.length * s * 0.6 : s;
      // Glyfy dynamiky i značek se kreslí `text-anchor: middle` — rám musí být
      // vycentrovaný na `it.x`, ne od něj doprava.
      x1 = it.x - w / 2; y1 = it.y - s;
      x2 = it.x + w / 2; y2 = it.y;
    }
  } else if (isStroke(it)) {
    for (const p of (it.points || [])) {
      if (p.x < x1) x1 = p.x; if (p.y < y1) y1 = p.y;
      if (p.x > x2) x2 = p.x; if (p.y > y2) y2 = p.y;
    }
  } else if (it.tool === 'crescendo' || it.tool === 'decrescendo') {
    const xs = [it.x1, it.x2, it.x3], ys = [it.y1, it.y2, it.y3];
    x1 = Math.min(...xs); x2 = Math.max(...xs);
    y1 = Math.min(...ys); y2 = Math.max(...ys);
  } else if (it.tool === 'highlighter') {
    if (it.poly && it.poly.length) {
      for (const q of it.poly) {
        if (q.x < x1) x1 = q.x; if (q.y < y1) y1 = q.y;
        if (q.x > x2) x2 = q.x; if (q.y > y2) y2 = q.y;
      }
    } else {
      x1 = Math.min(it.x1, it.x2); x2 = Math.max(it.x1, it.x2);
      y1 = Math.min(it.y1, it.y2); y2 = Math.max(it.y1, it.y2);
    }
  }
  if (x2 < x1 || y2 < y1) return null;
  const pad = 8;
  return { x: x1 - pad, y: y1 - pad, w: (x2 - x1) + pad * 2, h: (y2 - y1) + pad * 2 };
});
// --- Úchytky zvýrazňovače (režim Upravit) --------------------------------
// Vybraný zvýrazňovač se nekreslí jako obecný bounding box, ale jako SVŮJ
// čtyřúhelník — po otočení stránky je totiž nakloněný a osový rám by lhal
// o tom, kde pás skutečně je.
const hlSelQuad = computed(() => {
  const it = editingAnnot.value;
  return it && it.tool === 'highlighter' ? hlQuad(it) : null;
});
const hlSelPath = computed(() => {
  const q = hlSelQuad.value;
  return q ? 'M' + q.map(p => `${p.x},${p.y}`).join('L') + 'Z' : '';
});
// Kolik obrazových px je jeden px vrstvy (zoom × fit × měřítko výřezu).
// Úchytky se díky tomu drží stejně velké při každém přiblížení.
const layerPx = computed(() => {
  const s = (cssW.value / (cropBox.value.w || 1)) * (zoom.value * liveFit.value);
  return s > 0 && isFinite(s) ? s : 1;
});
const hlHandleSize = computed(() => 13 / layerPx.value);   // hrana čtverce úchytky
const hlMinSide = computed(() => 10 / layerPx.value);      // nejmenší šířka/výška pásu
const HL_GRIP_OFFSET = 20;   // px NA OBRAZOVCE, jak daleko je úchytka vně pásu
const HL_ROT_OFFSET = 46;    // px NA OBRAZOVCE, jak daleko je otočné kolečko
const hlHandles = computed(() => {
  const it = editingAnnot.value;
  if (!it || it.tool !== 'highlighter') return [];
  const off = HL_GRIP_OFFSET / layerPx.value;
  return hlEdgePoints(it).map(h => ({
    key: h.key, edge: h.key,
    sx: h.x, sy: h.y,                        // odkud vede stopka (střed strany)
    x: h.x + h.nx * off, y: h.y + h.ny * off,
  }));
});
const hlRotHandle = computed(() => {
  const it = editingAnnot.value;
  if (!it || it.tool !== 'highlighter') return null;
  const top = hlEdgePoints(it).find(h => h.key === 'top');
  if (!top) return null;
  const rotOff = HL_ROT_OFFSET / layerPx.value;
  const gripOff = HL_GRIP_OFFSET / layerPx.value;
  return {
    sx: top.x + top.nx * gripOff, sy: top.y + top.ny * gripOff,
    x: top.x + top.nx * rotOff, y: top.y + top.ny * rotOff,
  };
});
// Střed pásu (pro otočení kolem vlastního středu)
function hlQuadCenter(it) {
  const q = hlQuad(it);
  if (!q) return null;
  return { x: q.reduce((s, p) => s + p.x, 0) / 4, y: q.reduce((s, p) => s + p.y, 0) / 4 };
}
// Chytil uživatel úchytku? (hledá se NEJBLIŽŠÍ, aby si úzký pás a kolečko
// nekonkurovaly; rádius je 20 px obrazovky = pohodlné pro prst i pero)
function hlHandleAt(p) {
  const it = editingAnnot.value;
  if (!it || it.tool !== 'highlighter') return null;
  const r = 20 / layerPx.value;
  let best = null, bestD = Infinity;
  const rot = hlRotHandle.value;
  if (rot) {
    const d = Math.hypot(p.x - rot.x, p.y - rot.y);
    if (d <= r) { best = { mode: 'rotate' }; bestD = d; }
  }
  for (const h of hlHandles.value) {
    const d = Math.hypot(p.x - h.x, p.y - h.y);
    if (d <= r && d < bestD) { best = { mode: 'edge', edge: h.edge }; bestD = d; }
  }
  return best;
}

const editingTypeLabel = computed(() => {
  const it = editingAnnot.value;
  const t = it ? it.tool : '';
  if (t === 'highlighter') return 'Zvýraznění';
  if (t === 'dynamic') return 'Dynamika';
  if (t === 'mark') return 'Značka';
  if (t === 'note') return 'Nota';
  if (it && it.barNum) return 'Číslo taktu';
  // Značka z okna Značek je uložená jako text (`mk`) — v pásu se musí jmenovat
  // „Značka“, ne „Text“.
  if (it && it.mk) return 'Značka';
  return t ? 'Text' : '';
});
const wedgePoints = ref([]); // body zobáčku (crescendo/decrescendo), až 3 × {x,y}
const hlPoints = ref([]);    // body zvýrazňovače ({x,y} vrstva + {cx,cy} obrazovka)
let _hlDrag = null;          // rozpracované tažení obdélníku zvýrazňovače
// --- Způsob zvýrazňovače ---------------------------------------------------
// 'three' = původní tři body (levý spodní, levý horní, pravý) — celé osnovy.
// 'rect'  = dva body (levý a pravý okraj) + číselná Výška — na text.
// 'free'  = volné kreslení tahem jako tužka (jen silnější a s multiply).
// Volba se pamatuje mezi otevřeními panelu; přepnutí způsobu zahodí
// nasbírané body, aby zbytek starého obdélníku nepletl nový.
const HL_MODE_LIST = [
  { key: 'drag',  label: 'Tažením', title: 'Táhni obdélník po notách — zvýraznění bude přesně ta plocha' },
  { key: 'rect',  label: 'Obdélník', title: 'Dva body (levý a pravý okraj) a nastavená výška — na text' },
  { key: 'free',  label: 'Volně', title: 'Kreslení volnou rukou jako tužkou' },
];
// Starý tříbodový režim ('three') nahradilo TAŽENÍ obdélníku (Jan, Dec 2026:
// „Pokud to jde, tak to aplikujeme i místo Tří bodů u zvýrazňovače“).
// Uloženou volbu migrujeme, ať uživateli po aktualizaci nezůstane mrtvý režim.
const hlMode = ref(localStorage.getItem('noty.hlMode') || 'drag');
if (hlMode.value === 'three') hlMode.value = 'drag';
if (!HL_MODE_LIST.some(m => m.key === hlMode.value)) hlMode.value = 'drag';
const hlRectHeight = ref(Number(localStorage.getItem('noty.hlRectHeight')) || 30);
// Výšky nabízené v koláči (volba se dá pořád zadat i číslem v panelu).
const HL_PIE_HEIGHTS = [10, 16, 22, 30, 40, 55, 75];
watch(hlMode, (v) => {
  try { localStorage.setItem('noty.hlMode', v); } catch (e) {}
  hlPoints.value = [];
});
function setHlMode(m) {
  if (hlMode.value === m) { hlPoints.value = []; return; }
  hlMode.value = m;
}
function saveHlRectHeight() {
  try { localStorage.setItem('noty.hlRectHeight', String(hlRectHeight.value || 0)); } catch (e) {}
}
// Které prvky Stylu daný nástroj opravdu používá. Zbytek se v panelu vůbec
// nevykreslí (Jan, Nov 2026: „vždy by toho mělo být vidět minimum“).
// Zvýrazňovač tloušťku potřebuje jen při volném kreslení — obdélníky ji jen
// ukládají, ale na obrazovce nic nemění.
const styleParts = computed(() => {
  const t = tool.value;
  if (t === 'pencil') return { any: true, color: true, size: true, opacity: true, sizeLabel: 'Tloušťka' };
  if (t === 'highlighter') {
    const free = hlMode.value === 'free';
    return { any: true, color: true, size: free, opacity: false, sizeLabel: 'Tloušťka' };
  }
  if (t === 'eraser') return { any: true, color: false, size: true, opacity: false, sizeLabel: 'Poloměr gumy' };
  // Text nemá v panelu NIC — barvu, velikost i rámeček si uživatel volí ve
  // vlastním okně, které se otevře po vložení (Jan, Nov 2026). Paleta v panelu
  // by byla druhá, matoucí cesta ke stejné věci.
  if (t === 'text') return { any: false, color: false, size: false, opacity: false, sizeLabel: 'Tloušťka' };
  return { any: false, color: false, size: false, opacity: false, sizeLabel: 'Tloušťka' };
});
const wedgeHintText = computed(() => {
  if (tool.value === 'crescendo') {
    return wedgePoints.value.length === 0 ? '1. Špička (klepni)' :
           wedgePoints.value.length === 1 ? '2. Konec ramena (klepni)' :
           '3. Druhý konec ramena (klepni)';
  }
  if (tool.value === 'decrescendo') {
    return wedgePoints.value.length === 0 ? '1. Konec ramena (klepni)' :
           wedgePoints.value.length === 1 ? '2. Druhý konec ramena (klepni)' :
           '3. Špička (klepni)';
  }
  if (tool.value === 'highlighter') {
    if (hlMode.value === 'free') return '';   // volné kreslení žádné body nesbírá
    if (hlMode.value === 'rect') {
      return hlPoints.value.length === 0
        ? '1. Levý okraj (klepni)'
        : '2. Pravý okraj (klepni) — výška ' + Math.round(hlRectHeight.value) + ' px';
    }
    return 'Táhni obdélník po notách — zvýrazní se přesně ta plocha';
  }
  return '';
});
const history = ref([]);           // undo stack (kopie předchozích stavů items)
const redoStack = ref([]);         // redo stack
const canUndo = computed(() => history.value.length > 0);
const canRedo = computed(() => redoStack.value.length > 0);
const hasAnnotations = computed(() => annotations.value.items.length > 0);
const hasPageItems = computed(() => annotations.value.items.some(x => x.page === currentPage.value));
// Změřená výška horní lišty → CSS proměnná --topbar-h. Panely a modaly se pod ni
// kotví, takže i když se lišta zalomí jinam (delší název, větší písmo systému),
// nic se nepřekryje. ResizeObserver to drží v aktuální hodnotě.
const topBarH = ref(96);
let barObs = null;
// Horní lišta se dá schovat (Jan: „schovat horní lištu a zobrazit ji až po
// tapu na střední oblast stránky“) — pak noty využijí i horní pruh. Volba se
// pamatuje; v anotaci se lišta vždy ukáže, aby se z ní dalo vystoupit.
const barHidden = ref(localStorage.getItem('topbarHidden') !== '0');
// Rezervovaná výška nad stránkou: celá lišta, nebo jen malý odstup od notche
// (safe-area řeší horní lišta, když je vidět).
const barPad = computed(() => (barHidden.value ? 10 : (topBarH.value || 0)));
// Stavová lišta OS: v čtečce musí být BÍLÁ, protože bílé plátno pod notami
// pokračuje až do horního okraje displeje (Jan: „podklad pod notami by měl být
// vždy zcela bílý, jak kdyby to bylo nekonečné plátno“). Tmavá stavová lišta
// nad bílým plátnem dělala nahoře černý proužek. V knihovně (tmavý seznam)
// zůstává lišta tmavá, proto se barva přepíná při vstupu a odchodu z čtečky —
// Chrome ji bere z <meta name="theme-color">.
const TC_CTECKA = '#ffffff';
const TC_KNIHOVNA = '#1c1917';
function nastavBarvuListy(barva) {
  let m = document.head.querySelector('meta[name="theme-color"]');
  if (!m) {
    m = document.createElement('meta');
    m.setAttribute('name', 'theme-color');
    document.head.appendChild(m);
  }
  m.setAttribute('content', barva);
}

// Panel zvětšení (z tlačítka s procenty v liště) — z lišty zmizela 4 samostatná
// tlačítka zoomu, která zabírala skoro polovinu šířky a nutila zbytek na 35 px.
// Od Sep 2026 je to nabídka ZVĚTŠENÍ A POSUNU: rotace má vlastní tlačítko
// i vlastní panel, protože jedno gesto nemůže dělat obojí najednou.
const zoomPanelOpen = ref(false);
const prefsPanelOpen = ref(false);   // menu Zobrazení (stránka / skladba / rám)
// Panel ULOŽENÍ (export s poznámkami) — vlastní nabídka tlačítka diskety v liště.
// Vzájemně se vylučuje se všemi ostatními panely jako každý jiný panel.
const sharePanelOpen = ref(false);
function toggleSharePanel() {
  sharePanelOpen.value = !sharePanelOpen.value;
  if (sharePanelOpen.value) {
    annotMode.value = false; jumpMode.value = false; bookmarkMode.value = false;
    sliderOpen.value = false; zoomPanelOpen.value = false; rotPanelOpen.value = false;
    pagesPanelOpen.value = false; pagesListOpen.value = false; prefsPanelOpen.value = false;
    endEdit();
  }
}
function togglePrefsPanel() {
  prefsPanelOpen.value = !prefsPanelOpen.value;
  if (prefsPanelOpen.value) {
    annotMode.value = false; jumpMode.value = false; bookmarkMode.value = false;
    sliderOpen.value = false; zoomPanelOpen.value = false; rotPanelOpen.value = false;
    pagesPanelOpen.value = false; pagesListOpen.value = false; sharePanelOpen.value = false; endEdit();
  } else {
    disarmReset();   // zavření panelu ruší „nabité“ tovární tlačítko
  }
}
function toggleZoomPanel() {
  zoomPanelOpen.value = !zoomPanelOpen.value;
  if (zoomPanelOpen.value) { annotMode.value = false; jumpMode.value = false; bookmarkMode.value = false; sliderOpen.value = false; rotPanelOpen.value = false; pagesPanelOpen.value = false; pagesListOpen.value = false; prefsPanelOpen.value = false; sharePanelOpen.value = false; endEdit(); }
}
// Panel ODEBRÁNÍ STRÁNEK — samostatná nabídka, vzájemně se vylučuje s ostatními
// (jako všechny ostatní panely; Jan: „když kliknu na něco jiného, anotační mód
// se automaticky vypne“).
function togglePagesPanel() {
  pagesPanelOpen.value = !pagesPanelOpen.value;
  if (pagesPanelOpen.value) {
    annotMode.value = false; jumpMode.value = false; bookmarkMode.value = false;
    sliderOpen.value = false; zoomPanelOpen.value = false; rotPanelOpen.value = false;
    sharePanelOpen.value = false;
    endEdit();
  } else {
    pagesListOpen.value = false;
  }
}
// Panel ROTACE — samostatná nabídka. Otevřením se zoom zavře a naopak; gesto
// se pak věnuje jen tomu, co má uživatel otevřené (Jan: „Při otevření nabídky
// rotace se budem gestem pouze rotovat. Při otevření nabídky zoomu se bude
// dělat zoom a změna pozice.“).
const rotPanelOpen = ref(false);
function toggleRotPanel() {
  rotPanelOpen.value = !rotPanelOpen.value;
  if (rotPanelOpen.value) {
    annotMode.value = false; jumpMode.value = false; bookmarkMode.value = false;
    sliderOpen.value = false; zoomPanelOpen.value = false; endEdit();
    pagesPanelOpen.value = false; pagesListOpen.value = false;
    prefsPanelOpen.value = false;
    sharePanelOpen.value = false;
    cancelRotTween(true);        // ať úhel nevisí mezi polohami
  }
}
// GESTO SÁM ZAPNE SVŮJ REŽIM (Jan, Sep 2026): „když použiji gesto třemi prsty,
// tak se automaticky zapne rotační mód. Když použiji gesto dvěma prsty, tak se
// automaticky zapne zoom/pozice režim.“
// Volá se PŘI ZAČÁTKU gesta (touchstart s daným počtem prstů), takže uživatel
// vidí mřížku/panel ještě během otáčení a nemusí nic zapínat předem.
// Vzájemné vylučování ostatních panelů drží toggleRotPanel/toggleZoomPanel,
// takže se tu nekopíruje; už otevřený panel se jen nezavírá (žádné blikání).
function autoOpenRotMode() {
  if (!rotPanelOpen.value) toggleRotPanel();
}
function autoOpenZoomMode() {
  if (!zoomPanelOpen.value) toggleZoomPanel();
}

const cssW = ref(800);
const cssH = ref(1100);

// --- AUTOMATICKÝ RÁM (ořez okrajů + vycentrování) -------------------------
// `refW/refH` = CELÁ stránka v referenčních CSS px (fit na šířku jako dřív).
// V téhle soustavě jsou uložené anotace, takže se kvůli ořezu nic nepřemapovává.
// `cropBox` = výřez v téže soustavě; `cssW/cssH` = jak je výřez velký NA DISPLEJI.
// Anotační SVG má viewBox = cropBox, takže anotace zůstanou přesně na notách.
const refW = ref(800);
const refH = ref(1100);
const cropBox = ref({ x: 0, y: 0, w: 800, h: 1100 });
// Plán vertikálního roztahování AKTUÁLNÍ stránky (viz `pageStretch.js`).
// `null` = stránka se neroztahuje (plná stránka, nebo není co vyplnit).
const stretchPlan = ref(null);
// O kolik jednotek vrstvy je výřez vyšší, než `cropBox.h` — anotační vrstva
// musí být o tolik delší, jinak by se poznámky v roztažených místech ztratily.
const stretchExtraU = computed(() => {
  const p = stretchPlan.value;
  return p ? Math.max(0, p.totalH - cropBox.value.h) : 0;
});
const viewBoxStr = computed(() =>
  `${cropBox.value.x} ${cropBox.value.y} ${cropBox.value.w} ${cropBox.value.h + stretchExtraU.value}`);
// Posun anotace v roztaženém místě: prvek se kreslí o `dyFor(y)` níž, aby
// zůstal na svém systému. Uvnitř jednoho prvku jde o ČISTÝ POSUN (nota i její
// tečka/účko se hýbou spolu), proto stačí translate na kořenový <g>.
function itemRefY(it) {
  if (!it) return null;
  if (it.y != null) return Number(it.y);
  const ys = [it.y1, it.y2, it.y3].filter((v) => v != null).map(Number);
  if (ys.length) return (Math.min(...ys) + Math.max(...ys)) / 2;
  const pts = it.points || it.poly || (it.pts && it.pts.length ? it.pts : null);
  if (pts && pts.length) {
    const py = pts.map((p) => Number(p.y)).filter((v) => Number.isFinite(v));
    if (py.length) return (Math.min(...py) + Math.max(...py)) / 2;
  }
  return null;
}
function warpTransform(it) {
  const p = stretchPlan.value;
  if (!p) return undefined;
  const y = itemRefY(it);
  if (y == null || !Number.isFinite(y)) return undefined;
  const dy = p.dyFor(y);
  return Math.abs(dy) > 0.05 ? `translate(0 ${dy.toFixed(2)})` : undefined;
}
// Posun v CSS px pro HTML overlay položený nad notami (tlačítka skoků, čísla
// taktů). Vstupy jsou v souřadnicích vrstvy, výstup je ČÍSLO v px (nikdy
// string!) — volající k němu přičítá další px a teprve pak lepí 'px'.
// ⚠️ Dřív vracelo string '0px'/'N px', takže `stretchDyPx(y) + 370` dalo
// „0px370“ = neplatná hodnota a `top` se tiše zahodil. Tlačítko skoku i cíl
// pak seděly vodorovně správně, ale svisle vždy na horní hraně stránky
// (Jan, 13. 12. 2026: „tlačítko se vytváří na úplně jiné pozici“).
function stretchDyPx(yLayer) {
  const p = stretchPlan.value;
  if (!p) return 0;
  const s = cssW.value / (cropBox.value.w || 1);
  return p.dyFor(yLayer) * s;
}
// Nejsvětlejší barva v jednom řádku renderu = barva papíru. Mezery mezi systémy
// jsou podle detekce BEZ inkoustu, takže se trefí i u nažloutlého skenu
// (bílý pruh mezi dvěma krémovými systémy by byl vidět jako šev).
function paperColorAt(off, yDev) {
  try {
    const c2 = off.getContext('2d');
    const y = Math.max(0, Math.min(off.height - 1, Math.round(yDev)));
    const d = c2.getImageData(0, y, off.width, 1).data;
    let best = null, bestL = -1;
    for (let i = 0; i < d.length; i += 4) {
      if (!d[i + 3]) continue;
      const l = 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2];
      if (l > bestL) { bestL = l; best = [d[i], d[i + 1], d[i + 2]]; }
    }
    return best ? `rgb(${best[0]},${best[1]},${best[2]})` : '#fff';
  } catch (e) { return '#fff'; }
}
// Rám (ořez okrajů) je GLOBÁLNÍ volba celé skladby (Jan: „ořez by měl být
// globální, ne jen pro danou stránku“), ukládá se na skladbu jako `frame`.
// Priorita zobrazení je: preference STRÁNKY → preference CELÉ SKLADBY → rám.
// Díky tomu si stránka může ořez sama vypnout (uložené zobrazení má `frame: 0`),
// ale dokud žádná preference není, platí globální přepínač rámu.
const songFrame = ref(false);
// RUČNÍ ROZTAŽENÍ (0 = původní rám, 1 = plná výplň displeje). Automatika
// roztahuje na 1; uživatel může přitáhnout, když je mezer moc. Ukládá se na
// skladbu jako `stretch` (přežije zavření appky i přepnutí skladby).
const stretchFactor = ref(1);
const STRETCH_STEP = 0.25;
function setStretchFactor(v) {
  const f = Math.max(0, Math.min(1, Math.round(v / STRETCH_STEP) * STRETCH_STEP));
  if (Math.abs(f - stretchFactor.value) < 0.001) return;
  stretchFactor.value = f;
  persistStretch();
  renderCurrent();
}
function stretchLess() { setStretchFactor(stretchFactor.value - STRETCH_STEP); }
function stretchMore() { setStretchFactor(stretchFactor.value + STRETCH_STEP); }
async function persistStretch() {
  try {
    const s = await dbGetSong(song.id);
    if (!s) return;
    s.stretch = stretchFactor.value;
    await dbSaveSong(s);
  } catch (e) { /* uložení preference nesmí rozbít čtení */ }
}
const cropCache = new Map();   // `${songId}:${pageIdx}` -> {x,y,w,h} v poměrech 0..1
const pageFramed = ref(false); // je AKTUÁLNÍ stránka právě oříznutá?
function clearCropCache() { cropCache.clear(); }

// Přepnutí rámu pro CELOU skladbu. Uloží se globálně a překreslí se všechny
// stránky (cache klíčuje rám, takže se staré bitmapy zahodí).
async function toggleGlobalFrame() {
  const enable = !songFrame.value;
  songFrame.value = enable;
  // Uložit na skladbu (přežije zavření appky i přepnutí skladby).
  const s = await dbGetSong(song.id);
  if (s) { s.frame = enable ? 1 : 0; await dbSaveSong(s); }
  // Když existuje globální preference zobrazení, drží se s přepínačem ve shodě —
  // jinak by tlačítko nic nedělalo (global preference má před rámem přednost).
  if (songView.value) {
    songView.value = { ...songView.value, songId: song.id, frame: enable ? 1 : 0 };
    await dbSaveSongView(songView.value);
  }
  // Uložené zobrazení AKTUÁLNÍ stránky má přednost; aby přepínač vždy něco
  // udělal, sundá se z něj jen příznak rámu (zoom/posun/rotace zůstávají).
  const pv = pageViews.get(currentPage.value);
  if (pv && pv.frame != null) {
    const rest = { ...pv };
    delete rest.frame;
    pageViews.set(currentPage.value, rest);
    await dbSavePageView(rest);
  }
  // Rám ani přepnutí nesmí zahodit uživatelovo měřítko/posun — ořez jen
  // centruje obsah, zvětšení si každý řídí sám (a ukládá se spolu s rámem).
  resetPageCache();
  await renderCurrent();
  showToast(enable ? 'Rám: celá skladba oříznuta' : 'Rám: celá skladba');
}

// Jaký rám si přeje uložená preference? Starší uložená zobrazení příznak
// nemají — byla vytvořena na celé stránce, takže = bez rámu.
function preferredFrame(page) {
  const pv = pageViews.get(page);
  if (pv && (pv.zoom != null || pv.rot != null || pv.panX != null || pv.panY != null || pv.frame != null)) {
    return !!pv.frame;
  }
  const v = songView.value;
  if (v && (v.zoom != null || v.rot != null || v.panX != null || v.panY != null || v.frame != null)) {
    return !!v.frame;
  }
  return songFrame.value;
}

// Detekce obsahu běží nad malým náhledem stránky (rychlost ~30 ms) a výsledek
// se drží v paměti pro každou stránku. Selhání = celá stránka (nic neořezat).
const ANALYZE_W = 560;
const NO_CROP = { x: 0, y: 0, w: 1, h: 1 };
async function getPageCrop(pageIdx) {
  const info = await getPageInfo(pageIdx);
  return info.frac;
}
// Totéž, ale i s prázdnými mezerami mezi systémy (`staff.gaps`) — z nich se
// počítá vertikální roztahování stránky (viz `pageStretch.js`).
async function getPageInfo(pageIdx) {
  // Analýza má smysl jen pro stránky, které si rám přejí (uložený příznak).
  if (!preferredFrame(pageIdx)) return { frac: NO_CROP, gaps: [] };
  const key = `${song.id}:${pageIdx}`;
  if (cropCache.has(key)) return cropCache.get(key);
  const job = (async () => {
    try {
      const dim = await getPageWidthHeight(song, pageIdx + 1);
      const w = ANALYZE_W;
      const h = Math.max(40, Math.round((dim.height / dim.width) * w));
      // Vlastní canvas pro každou analýzu — přednačítání sousedů běží
      // souběžně s aktuální stránkou a sdílený canvas by se míchal.
      const cv = document.createElement('canvas');
      cv.width = w;
      cv.height = h;
      await renderPage(song, pageIdx + 1, cv, h);
      // renderPage kreslí v dpr rozlišení → pro analýzu zmenšit na w×h
      const small = document.createElement('canvas');
      small.width = w;
      small.height = h;
      const sctx = small.getContext('2d', { willReadFrequently: true });
      sctx.drawImage(cv, 0, 0, w, h);
      const data = sctx.getImageData(0, 0, w, h).data;
      const res = analyzeContent(data, w, h);
      window.__crops = window.__crops || {};
      window.__crops[key] = { crop: res.crop, staff: res.staff, ink: res.ink };
      if (!res.ok) return { frac: NO_CROP, gaps: [] };
      return { frac: res.crop, gaps: (res.staff && res.staff.gaps) || [] };
    } catch (e) {
      console.warn('[auto-ram] detekce selhala', e);
      return { frac: NO_CROP, gaps: [] };
    }
  })();
  cropCache.set(key, job);
  return job;
}
const annotations = ref({ items: [] });
// Razítko soustavy, ve které byly anotace ULOŽENÉ (z DB při načtení). Viz
// `rebaseAnnotationRef()` — bez něj se po změně šířky čtecí plochy rozejdou
// poznámky a noty.
let annotRefOnLoad = null;
let jumpsRebased = false;
const pagesPanelOpen = ref(false); // nabídka odebírání stránek
const pagesListOpen = ref(false);  // seznam odebraných stránek uvnitř té nabídky
// --- ODEBRANÉ STRÁNKY (vratné) ---------------------------------------------
// `currentPage` je dál INDEX DO PDF (0-based, přes všechny původní stránky) —
// proto se nic nemusí přečíslovávat v anotacích, záložkách ani skocích.
// Do světa se ale číslo stránky hlásí v POŘADÍ ZOBRAZENÝCH stránek, aby číslování
// sedělo na to, co uživatel vidí („1 / 6" místo „1 / 7" s dírou).
const hiddenPages = ref([]);        // [0-based indexy do PŮVODNÍHO PDF], vzestupně
const rawPageCount = ref(0);        // počet stránek v PDF (včetně odebraných)
// Viditelné stránky v pořadí (čísluje se 1..N přes ně) — zdroj pravdy pro UI.
const visiblePages = computed(() => {
  const out = [];
  for (let i = 0; i < rawPageCount.value; i++) {
    if (!hiddenPages.value.includes(i)) out.push(i);
  }
  return out;
});
// Pozice aktuální stránky mezi zobrazenými (pro počítadlo). Když je aktuální
// stránka odebraná (nemělo by nastat), vrať 0.
const visibleIndex = computed(() => {
  const i = visiblePages.value.indexOf(currentPage.value);
  return i < 0 ? 0 : i;
});
// Zobrazené číslo stránky pro daný index do PDF — s odebranými se počítá
// v pořadí viditelných stránek.
function dispPage(idx) {
  if (idx == null) return '';
  const i = visiblePages.value.indexOf(idx);
  return i < 0 ? idx + 1 : i + 1;
}
// Výčet odebraných stránek pro dialog („3, 5, 8").
const hiddenLabel = computed(() =>
  hiddenPages.value.map(p => dispPage(p)).join(', ')
);
// --- POSUN ČÍSLOVÁNÍ (jiné vydání) ----------------------------------------
// Jan: noty často začínají až 7. stranou nebo jsou proti jinému vydání
// posunuté o pár stránek. `pagesOffset` = číslo, které se PŘIČTE k pořadí
// zobrazené stránky, takže 1. stránka PDF se hlásí jako 1 + offset.
// Je to VÝHRADNĚ číslování — PDF, pořadí stránek, anotace, skoky ani záložky
// se nemění (ty pracují dál s indexy do PDF). Ukládá se na skladbu, takže
// s ní putuje do zálohy a platí i po zavření appky.
const pagesOffset = ref(0);
// --- SKOKY V ČÍSLOVÁNÍ (chybějící stránky sólistů) --------------------------
// Jan: „Často se stává, že máme noty, kde jsou vynechány stránky sólistů. Jsou
// tam tedy skoky v číslech. … Přidali možnost na libovolných stránkách změnit
// počítadlo, od dané stránky by se posunulo.“
// `numberJumps` = seznam skoků [{ page, delta }], kde `page` je INDEX DO PDF
// (jako u záložek a skoků — při odebírání stránek se nic nepřepočítává) a
// `delta` se PŘIČTE od této stránky dál (kumulativně přes všechny skoky).
// `pagesOffset` výše zůstává jako posun CELÉ skladby („první stránka má číslo“),
// skoky se přičítají k němu.
const numberJumps = ref([]);   // [{ page: <0-based index do PDF>, delta: <int> }]
// Pořadí ZOBRAZENÉ stránky (1-based) pro index do PDF; odebraná stránka → null.
function slotOfPdf(idx) {
  const i = visiblePages.value.indexOf(idx);
  return i < 0 ? null : i + 1;
}
// Skok je ukotvený na stránce PDF; když je ta stránka odebraná, platí od první
// ZOBRAZENÉ stránky za ní (jinak by se číslo ztratilo a skok by nikdy nezačal).
function jumpSlot(j) {
  if (!j || j.page == null) return null;
  const s = slotOfPdf(j.page);
  if (s != null) return s;
  for (let p = j.page; p < rawPageCount.value; p++) {
    const t = slotOfPdf(p);
    if (t != null) return t;
  }
  return null;
}
const numberJumpsSorted = computed(() =>
  [...numberJumps.value].sort((a, b) => (jumpSlot(a) || 0) - (jumpSlot(b) || 0))
);
// Kumulativní posun od skoků pro dané POŘADÍ ZOBRAZENÉ stránky (1-based).
function jumpsUptoSlot(slot) {
  let s = 0;
  for (const j of numberJumps.value) {
    const at = jumpSlot(j);
    if (at != null && at <= slot) s += j.delta;
  }
  return s;
}
// Zobrazené číslo stránky včetně posunu (pro všechny výpisy adresované uživateli).
// Vstup je VŽDY pořadí zobrazené stránky (výsledek dispPage / totalPages).
function withOffset(n) {
  if (n == null || n === '') return '';
  return n + pagesOffset.value + jumpsUptoSlot(n);
}
async function loadHiddenPages() {
  const s = await dbGetSong(song.id);
  hiddenPages.value = Array.isArray(s?.hiddenPages) ? [...s.hiddenPages].sort((a, b) => a - b) : [];
  // Rám (ořez) je globální volba skladby — načte se s ní.
  songFrame.value = !!(s && s.frame === 1);
  stretchFactor.value = Number.isFinite(s?.stretch) ? Math.max(0, Math.min(1, s.stretch)) : 1;
  pagesOffset.value = Number.isFinite(s?.pagesOffset) ? s.pagesOffset : 0;
  numberJumps.value = Array.isArray(s?.numberJumps)
    ? s.numberJumps
        .filter(j => j && Number.isFinite(j.page) && Number.isFinite(j.delta) && j.delta !== 0)
        .map(j => ({ page: j.page, delta: j.delta }))
    : [];
}
// Po jakékoli změně množiny odebraných stránek: přepočítat `totalPages`
// (počítadlo, slider i pás miniatur pracují se ZOBRAZENÝMI stránkami).
function recomputePageOrder() {
  totalPages.value = visiblePages.value.length;
}
// Uloží seznam odebraných stránek na skladbu (nesahá na PDF ani na anotace).
async function persistHiddenPages() {
  const s = await dbGetSong(song.id);
  if (!s) return;
  s.hiddenPages = [...hiddenPages.value].sort((a, b) => a - b);
  await dbSaveSong(s);
}
// Posun číslování se ukládá na skladbu stejně jako odebrané stránky —
// je to vlastnost not, ne stav UI.
async function persistPagesOffset() {
  const s = await dbGetSong(song.id);
  if (!s) return;
  s.pagesOffset = pagesOffset.value;
  await dbSaveSong(s);
}
// Tlačítka − / + v panelu Odebrat stránky. Krok o 1 stačí — posun je
// typicky o jednu až pět stránek a hrubý skok se dělá zadáním „první stránky“.
async function bumpOffset(delta) {
  if (delta === 0) return;
  pagesOffset.value += delta;
  await persistPagesOffset();
  showToast('Číslování posunuto o ' + (pagesOffset.value > 0 ? '+' : '') + pagesOffset.value
    + ' (1. strana = ' + (1 + pagesOffset.value) + ')');
}
// Zadání „první stránky“: uživatel řekne, jaké číslo má podle předlohy
// první stránka PDF. Offset je z toho dopočítaný, takže se číslování
// okamžitě srovná s notami, které má v ruce.
async function applyFirstPage() {
  const raw = String(firstPageValue.value).trim();
  const n = parseInt(raw, 10);
  if (!raw || !Number.isFinite(n)) return;
  pagesOffset.value = n - 1;
  await persistPagesOffset();
  showToast('Číslování nastaveno — 1. strana je ' + n + '.');
  firstPageValue.value = '';
}
// --- Skoky v číslování: „tato stránka má číslo K" --------------------------
// Uloží se na skladbu (jako odebrané stránky a posun) — je to vlastnost not,
// ne stav UI, takže s ní putuje do zálohy.
async function persistNumberJumps() {
  const s = await dbGetSong(song.id);
  if (!s) return;
  s.numberJumps = numberJumps.value.map(j => ({ page: j.page, delta: j.delta }));
  await dbSaveSong(s);
}
// Nejbližší POŘADÍ ZOBRAZENÉ stránky pro zadané zobrazené číslo (inverze
// k `withOffset`). Slouží k zadání čísla stránky, když jsou ve hře skoky.
function slotForDisplayed(n) {
  const total = visiblePages.value.length;
  if (total <= 0) return 0;
  let best = 0, bestErr = Infinity;
  for (let s = 1; s <= total; s++) {
    const err = Math.abs(s + pagesOffset.value + jumpsUptoSlot(s) - n);
    if (err < bestErr) { bestErr = err; best = s; }
  }
  return best - 1;   // 0-based slot
}
// „Tato stránka má číslo K": nastaví skok ukotvený na AKTUÁLNÍ stránce tak,
// aby tato stránka hlásila K a od ní dál se číslování posunulo. Skok, který na
// téže stránce už je, se přepíše — nemusí se nic rušit předem.
async function applyNumberHere() {
  const raw = String(thisPageValue.value).trim();
  const n = parseInt(raw, 10);
  if (!raw || !Number.isFinite(n)) return;
  const idx = currentPage.value;              // index do PDF — kotva skoku
  const slot = visibleIndex.value + 1;        // pořadí zobrazené stránky (1-based)
  // Posun platný PŘED touto stránkou + základní posun celé skladby.
  const before = pagesOffset.value + jumpsUptoSlot(slot - 1);
  const delta = n - slot - before;
  // Zruš případný skok, který působí právě na téhle stránce (i když je ukotvený
  // na odebrané stránce před ní) — jinak by se oba sečetly.
  const rest = numberJumps.value.filter(j => jumpSlot(j) !== slot);
  numberJumps.value = delta === 0
    ? rest
    : [...rest, { page: idx, delta }].sort((a, b) => a.page - b.page);
  await persistNumberJumps();
  showToast(delta === 0
    ? 'Číslo ' + n + ' už této stránce odpovídá'
    : 'Od této stránky se čísluje ' + (delta > 0 ? '+' : '') + delta
      + ' (tato stránka = ' + n + '.)');
  thisPageValue.value = '';
}
// Zrušení jednoho skoku v číslování (stránky za ním se vrátí k předchozímu číslování).
async function removeNumberJump(page) {
  numberJumps.value = numberJumps.value.filter(j => j.page !== page);
  await persistNumberJumps();
  showToast('Skok v číslování zrušen');
}
// Odebere stránku z listování (VRATNĚ). Když uživatel odebere stránku, na které
// PRÁVĚ STOJÍ, přesune se na nejbližší viditelnou; když odebere jinou (třeba
// z pásu miniatur), jeho místo v notách se NESMÍ hnout (Jan: čteš noty a ono to
// odskočí jinam — to je přesně to, co u čtečky obtěžuje).
async function removePage(idx) {
  if (idx == null || idx < 0 || idx >= rawPageCount.value) return;
  if (hiddenPages.value.includes(idx)) return;
  if (visiblePages.value.length <= 1) { showToast('Poslední stránku odebrat nelze'); return; }
  const wasCurrent = (idx === currentPage.value);
  const dispNo = dispPage(idx);
  hideCacheEntry(idx);
  hiddenPages.value = [...hiddenPages.value, idx].sort((a, b) => a - b);
  recomputePageOrder();
  await persistHiddenPages();
  if (wasCurrent) await moveToPage(nearestVisible(idx));
  showToast(wasCurrent
    ? 'Stránka odebrána — zobrazeno ' + totalPages.value + ' stránek'
    : 'Odebrána stránka ' + dispNo + ' (původní ' + (idx + 1) + ') · zbývá ' + totalPages.value);
}
async function removeCurrentPage() {
  await removePage(currentPage.value);
}
// Vrátí konkrétní odebranou stránku zpět do listování.
async function restorePage(idx) {
  if (!hiddenPages.value.includes(idx)) return;
  hiddenPages.value = hiddenPages.value.filter(p => p !== idx);
  recomputePageOrder();
  await persistHiddenPages();
  showToast('Stránka vrácena (celkem ' + totalPages.value + ')');
}
async function restoreRemovedPages() {
  if (!hiddenPages.value.length) return;
  hiddenPages.value = [];
  recomputePageOrder();
  await persistHiddenPages();
  showToast('Všechny stránky vráceny (celkem ' + totalPages.value + ')');
}
// Nejbližší viditelná stránka k danému indexu (preferuj následující).
function nearestVisible(idx) {
  const vis = visiblePages.value;
  if (!vis.length) return 0;
  if (vis.includes(idx)) return idx;
  let up = null, down = null;
  for (const p of vis) {
    if (p > idx && up === null) up = p;
    if (p < idx) down = p;
  }
  return up !== null ? up : down;
}
// Uvolní cache odebrané stránky (ať nedrží bitmapu, když už ji nikdo neuvidí).
function hideCacheEntry(idx) {
  for (const k of [...cached.keys()]) {
    const page = Number(String(k).split('@')[0]);
    if (page === idx) dropPageCanvas(k);
  }
  clearCanvas();
}

// Slider stránek + miniatury
const pageSlider = ref(0);        // 0-based, vázaný na currentPage
const sliderOpen = ref(false);    // zobrazení slideru
const thumbs = new Map();           // pageIdx -> dataURL miniatury (NEREAKTIVNÍ: viz thumbTick)
const thumbTick = ref(0);           // bump při nové miniatuře → překreslí se jen pás
const thumbPromises = new Map();    // pageIdx -> Promise (probíhající render miniatury)
let thumbObserver = null;           // IntersectionObserver pro lazy-load miniatur
// Virtuální pás miniatur: v DOM držíme jen okno kolem aktuální stránky.
// Šířka jednoho prvku je 72 px + 8 px mezera = 80 px (viz .thumb-item CSS).
const THUMB_ITEM_W = 80;
const THUMB_WINDOW = 21;            // počet prvků v DOM (lichý → uprostřed aktuální)
const visibleThumbs = computed(() => {
  thumbTick.value;                  // závislost: dorazila nová miniatura
  const total = totalPages.value;   // počet ZOBRAZENÝCH stránek
  if (!total) return [];
  const cur = pageSlider.value;     // pozice mezi ZOBRAZENÝMI stránkami
  const half = Math.floor(THUMB_WINDOW / 2);
  let from = Math.max(0, cur - half);
  let to = Math.min(total - 1, from + THUMB_WINDOW - 1);
  from = Math.max(0, to - THUMB_WINDOW + 1);
  const out = [];
  const vis = visiblePages.value;
  for (let slot = from; slot <= to; slot++) {
    const idx = vis[slot];          // index do PDF (odebrané stránky v pásu nejsou)
    if (idx == null) continue;
    out.push({ slot, idx, src: thumbs.get(idx) || '' });
  }
  return out;
});
// Prázdné pruhy po stranách drží geometrii pásu (scroll i slider sedí na
// skutečný počet stránek, i když je v DOM jen okno).
const thumbPadLeft = computed(() => {
  const v = visibleThumbs.value;
  return v.length ? v[0].slot * THUMB_ITEM_W : 0;
});
const thumbPadRight = computed(() => {
  const v = visibleThumbs.value;
  if (!v.length) return 0;
  return Math.max(0, (totalPages.value - 1 - v[v.length - 1].slot) * THUMB_ITEM_W);
});
let thumbDebounce = null;           // debounce pro rychlé tažení sliderem
let thumbQueue = [];                // fronta stránek čekajících na render miniatury
let thumbActive = 0;                // počet právě renderovaných miniatur
const THUMB_MAX_CONCURRENT = 2;     // max souběžných renderů miniatur

// Skoky (Da Capo / VIDE) — per skladba
const jumps = ref([]);            // [{id, fromPage, toPage, label, color, size, place, toMark}]
const jumpMode = ref(false);      // režim vytváření skoku
const jumpStart = ref(null);      // výchozí stránka (0-based) nebo null
const jumpEnd = ref(null);        // cílová stránka (0-based) nebo null
const jumpLabel = ref('');        // text tlačítka
// VZHLED TLAČÍTKA (Jan, 18. 11. 2026: „rozšířit možnosti jak zobrazíme
// tlačítko pro daný skok — změna textu, barvy, atd.“). Text = `label`,
// barva = `color`, velikost = `size` (platí pro tlačítka na okraji displeje;
// tlačítko naklepané přímo na noty se velikostí přizpůsobí svému obdélníku).
// Ukládá se U KAŽDÉHO SKOKU ZVLÁŠŤ, takže VIDE a Da Capo se poznají na první
// pohled — u zpívání se nečte popisek, ale barva.
const JUMP_COLORS = ['#c9a87c', '#c0392b', '#2e8b57', '#1f6fd0', '#7a4fbf', '#5a534a'];
const JUMP_SIZES = [{ k: 's', t: 'Malé' }, { k: 'm', t: 'Střední' }, { k: 'l', t: 'Velké' }];
const jumpColor = ref('#c9a87c');   // výchozí = akcent appky
const jumpSize = ref('m');
const jumpEditId = ref(null);       // id skoku, který se právě upravuje (jinak nový)
// CÍL SKOKU NA CÍLOVÉ STRÁNCE (Jan, 18. 11. 2026: „na stránce, na kterou
// skáčeme, by to chtělo vložit značku na místo, kam chce uživatel konkrétně
// skočit“). Bod se klepne na cílové stránce; kreslí se plochý čárkovaný
// rámeček v barvě skoku, takže je vidět i při ručním listování. Po použití
// skoku se na 4 s rozsvítí plnou barvou.
const jumpToMark = ref(null);      // { page, x, y } v souřadnicích anotační vrstvy
const jumpTargetMode = ref(false); // probíhá ťuknutí na cíl
const JUMP_MARK_W = 92;            // výchozí šířka rámečku cíle v referenčních px stránky
const JUMP_MARK_H = 56;
// VZHLED ZNAČKY CÍLE (Jan, 18. 11. 2026: „tato značka by se však měla dát různě
// upravit. Velikost, tvar, barva, atd.“). Geometrie se ukládá U KAŽDÉHO SKOKU
// (`toMark.w/h/shape/border/fill/color`), takže VIDE a Da Capo můžou mít každý
// jinou. Starší skoky bez těchto polí dostanou výchozí hodnoty (viz
// `jumpMarkGeom`) — nic se nerozbije.
const JUMP_MARK_SIZES = [
  { k: 's', t: 'Malá', w: 62, h: 36 },
  { k: 'm', t: 'Střední', w: 92, h: 56 },
  { k: 'l', t: 'Velká', w: 148, h: 88 },
];
const JUMP_MARK_SHAPES = [
  { k: 'rect', t: 'Rámeček' },
  { k: 'round', t: 'Zaoblený' },
  { k: 'ellipse', t: 'Elipsa' },
  { k: 'line', t: 'Podtržení' },
];
const jumpMarkW = ref(JUMP_MARK_W);
const jumpMarkH = ref(JUMP_MARK_H);
const jumpMarkShape = ref('rect');
const jumpMarkBorder = ref(2);     // tloušťka linky v ref. px
const jumpMarkFill = ref(true);    // jemná výplň barvou
const jumpMarkColor = ref('');     // '' = stejná barva jako tlačítko skoku
function setJumpMarkSize(s) { jumpMarkW.value = s.w; jumpMarkH.value = s.h; }
// Prvek skoku označený klepnutím v okně Skoky ({ id, part: 'btn'|'mark' }).
// Dokud je nastavený, je anotační vrstva aktivní a prvek se dá táhnout po notách.
const jumpSel = ref(null);
const jumpFlash = ref(null);       // rozsvícení značky po skoku (plná geometrie)
let jumpFlashTimer = null;
// Umístění tlačítka přímo na noty = KLASICKÝ RECTANGLE SELECT (Jan, Dec 2026):
// „nešlo by vytváření rozměrů startovního tlačítka předělat že tří bodů na
// klasické Rectangle select? Že bych pomocí toho vybral oblast a tam by se
// vytvořilo tlačítko přesně v těch rozměrech.“ Táhne se z rohu do rohu a
// obdélník = obdélník tlačítka (1:1, žádné přepočítávání).
// Minimální rozměry zůstávají, aby prstem rozmázlé ťuknutí neudělalo
// nepoužitelně tenké tlačítko.
const JUMP_MIN_W = 60, JUMP_MIN_H = 28;
const jumpPlace = ref(null);       // {x, y, w, h, page} hotové umístění na stránce
const jumpPlaceMode = ref(false);  // probíhá tažení obdélníku
const jumpPlacePoints = ref([]);   // [start, aktuální] při tažení (kvůli úklidu v jiných režimech)
const jumpDragRect = ref(null);    // náhled taženého obdélníku ve souřadnicích vrstvy
let _jumpDrag = null;              // { from: {x,y}, pointerId }
const jumpPlaceHint = computed(() =>
  'Táhni po notách obdélník — tlačítko bude přesně tak velké');
function jumpRectBox(a, b) {
  return {
    x: Math.min(a.x, b.x), y: Math.min(a.y, b.y),
    w: Math.abs(b.x - a.x), h: Math.abs(b.y - a.y),
  };
}
function startJumpPlace() {
  if (jumpPlaceMode.value) { jumpPlaceMode.value = false; jumpPlacePoints.value = []; jumpDragRect.value = null; _jumpDrag = null; return; }
  jumpPlaceMode.value = true;
  jumpPlacePoints.value = [];
  jumpDragRect.value = null;
  _jumpDrag = null;
  jumpPlace.value = null;
  jumpSel.value = null;   // umisťování a označený prvek se nesmí míchat
  // POZOR: annotMode se tu ZÁMĚRNĚ NEMĚNÍ. Dřív se vypínal, jenže tím se spustil
  // watch na annotMode, který umisťování hned zrušil — a když uživatel měl otevřené
  // anotace, nemohl umístit vůbec nic. Anotační panel se při umisťování jen schová
  // (v-if="annotMode && !jumpPlaceMode"), vrstva se aktivuje přes jumpPlaceMode.
}
// Potvrzení taženého obdélníku. `r` jsou souřadnice vrstvy (jako anotace).
function commitJumpPlaceRect(r, page) {
  const w = Math.max(JUMP_MIN_W, Math.round(r.w));
  const h = Math.max(JUMP_MIN_H, Math.round(r.h));
  jumpPlace.value = { x: Math.round(r.x), y: Math.round(r.y), w, h, page };
  jumpPlaceMode.value = false;
  jumpPlacePoints.value = [];
  jumpDragRect.value = null;
  _jumpDrag = null;
}
// Zpětná kompatibilita: staré volání (3 body) už nikdo neposílá — obdélník se
// bere z tažení. Nechává se jen jako pojistka pro `window.__barDev` a staré sondy.
function commitJumpPlace() {
  const pts = jumpPlacePoints.value;
  const [a, b, c] = pts;
  if (!a || !b) return;
  const left = Math.min(a.x, b.x), top = Math.min(a.y, b.y);
  const right = Math.max((c || b).x, a.x, b.x), bottom = Math.max(a.y, b.y);
  commitJumpPlaceRect({ x: left, y: top, w: right - left, h: bottom - top }, currentPage.value);
}

// --- Cíl skoku (kam přesně na cílové stránce začít hrát) -------------------
// Jeden bod = jedno ťuknutí. Rámeček se kreslí KOLEM bodu, aby uživatel viděl,
// kterou osnovu/takt si označil, a nemusel mířit na pixel.
function startJumpTarget() {
  if (jumpTargetMode.value) { jumpTargetMode.value = false; return; }
  // Sběr bodů pro tlačítko a pro cíl se nesmí míchat
  jumpPlaceMode.value = false; jumpPlacePoints.value = [];
  jumpSel.value = null;
  jumpTargetMode.value = true;
  // Cíl se klepe na CÍLOVÉ stránce — připomeneme, na kterou že to je
  if (jumpEnd.value !== null && jumpEnd.value !== currentPage.value) {
    showToast(`Přejdi na cílovou stránku ${withOffset(dispPage(jumpEnd.value))} a ťukni na místo`);
  }
}
function commitJumpTarget(p) {
  jumpToMark.value = { page: currentPage.value, x: p.x, y: p.y };
  jumpTargetMode.value = false;
}
// Geometrie značky cíle s podporou starých dat (bez w/h/shape).
function jumpMarkGeom(m) {
  const w = Math.max(12, Number(m && m.w) || JUMP_MARK_W);
  const h = Math.max(12, Number(m && m.h) || JUMP_MARK_H);
  return {
    w, h,
    shape: (m && m.shape) || 'rect',
    border: Math.max(1, Number(m && m.border) || 2),
  };
}
// Barva s průhledností (výplň značky) — vstup i výstup hex.
function jumpHexA(hex, a) {
  const h = String(hex || '').replace('#', '');
  const full = h.length === 3 ? h.split('').map(c => c + c).join('') : h;
  if (full.length < 6) return `rgba(201,168,124,${a})`;
  const r = parseInt(full.slice(0, 2), 16), g = parseInt(full.slice(2, 4), 16), b = parseInt(full.slice(4, 6), 16);
  return `rgba(${r},${g},${b},${a})`;
}
// Rámeček cíle v CSS px (souřadnice anotační vrstvy → displej).
// Tvar i tloušťka jdou z dat skoku; `preview`/`flash` řeší CSS jen stylem linky.
function jumpMarkStyle(m) {
  const s = cssW.value / (cropBox.value.w || 1);
  const g = jumpMarkGeom(m);
  const w = g.w * s, h = g.h * s;
  const color = (m && m.color) || jumpColor.value || JUMP_COLORS[0];
  const st = {
    left: (m.x - cropBox.value.x) * s - w / 2 + 'px',
    top: stretchDyPx(m.y) + (m.y - cropBox.value.y) * s - h / 2 + 'px',
    width: w + 'px', height: h + 'px',
    borderColor: color,
    borderRadius: '4px',
    background: 'transparent',
  };
  if (g.shape === 'line') {
    // Podtržení = tlustá linka u spodní hrany obdélníku (výška obdélníku
    // jen posouvá linku pod označený systém, nekreslí se celý rámeček).
    st.borderStyle = 'solid';
    st.borderWidth = `0 0 ${Math.max(2, g.border + 1)}px 0`;
    st.borderRadius = '2px';
  } else {
    st.borderStyle = 'dashed';
    st.borderWidth = g.border + 'px';
    if (g.shape === 'ellipse') st.borderRadius = '50%';
    else if (g.shape === 'round') st.borderRadius = Math.round(Math.min(w, h) * 0.3) + 'px';
    if (m && m.fill) st.background = jumpHexA(color, 0.16);
  }
  return st;
}
// Cíle všech skoků na této stránce + rozpracovaný cíl (náhled před uložením)
const shownTargetMarks = computed(() => {
  const draft = jumpToMark.value;
  const out = jumps.value
    .filter(j => j.toMark && j.toMark.page === currentPage.value)
    // Právě upravovaný skok kreslí NÁHLED (draft) — jinak by změna velikosti
    // nebo barvy v panelu na stránce nebyla vidět.
    .filter(j => !(draft && j.id === jumpEditId.value))
    .map(j => ({
      id: j.id, x: j.toMark.x, y: j.toMark.y,
      w: j.toMark.w, h: j.toMark.h, shape: j.toMark.shape,
      border: j.toMark.border, fill: j.toMark.fill,
      color: j.toMark.color || j.color || JUMP_COLORS[0],
      preview: false,
      sel: !!(jumpSel.value && jumpSel.value.id === j.id && jumpSel.value.part === 'mark'),
    }));
  if (draft && draft.page === currentPage.value
      && !out.some(m => Math.abs(m.x - draft.x) < 3 && Math.abs(m.y - draft.y) < 3)) {
    out.push({
      id: '__draft', x: draft.x, y: draft.y,
      w: jumpMarkW.value, h: jumpMarkH.value, shape: jumpMarkShape.value,
      border: jumpMarkBorder.value, fill: jumpMarkFill.value,
      color: jumpMarkColor.value || jumpColor.value, preview: true, sel: false,
    });
  }
  return out;
});
const jumpFlashOnPage = computed(() => jumpFlash.value && jumpFlash.value.page === currentPage.value
  ? jumpFlash.value : null);

// Záložky (konkrétní stránky) — per skladba
const bookmarks = ref([]);        // [{id, page, label}]
const bookmarkMode = ref(false);  // režim přidávání záložky
const bookmarkLabel = ref('');    // text záložky (volitelný)
const bookmarkEditingId = ref(null); // id záložky, jejíž řádek je právě v režimu úpravy
const bmEditLabel = ref('');         // text v inputu NA ŘÁDKU (ne v poli pro novou)
const bmEditPage = ref('');          // číslo stránky v inputu na řádku (zobrazené číslo)
const bmEditInput = ref(null);       // element inputu v řádku (fokus po tapu na tužku)
// v-for → funkční ref (pole elementů); vždy drží jen jediný prvek v úpravě.
function setBmEditInput(el) {
  bmEditInput.value = el || null;
}
const penOnly = ref(false);       // kreslit jen perem (ignorovat dotyk prstem/rukou) — výchozí VYPNUTO (většina lidí nemá stylus)

// Rozměry a stránka

// Skrytá čísla taktů (`hidden`) existují jen kvůli SKOKU NA TAKT — na papíře
// už tištěná čísla jsou, takže by se zdvojovala. Kreslí se jen v režimu Ruka,
// aby se dala zkontrolovat, přesunout nebo smazat; jinde nejsou vidět ani
// je nejde chytit (pageHits jde přes pageItems).
// Skrytá čísla taktů: přepínač „Čísla: skrytá / viditelná“ v okně číslování je
// JEDINÉ, co rozhoduje o viditelnosti — u vkládání je jedno, jaký mód zrovna
// běžel (Jan, listopad 2026). Dřív se stav pekl do anotace (`hidden`), takže
// „schovat všechno“ nešlo. Příznak `hidden` ze starých dat se proto ignoruje.
const pageItems = computed(() => annotations.value.items.filter(i =>
  i.page === currentPage.value
  // Značky jsou primárně jen indexy pro skok (značka v notách už je vytištěná).
  // Kreslí se, jen když si je uživatel ZOBRAZÍ jako text (mkVisible), nebo když
  // je otevřené okno Značek. V režimu Ruka se kreslí JEN ta značka, kterou
  // zrovna upravuješ (editingId) — dřív se v Ruce kreslily VŠECHNY a značky pak
  // zůstaly viset v notách i po zavření okna, i když bylo nastaveno „jen index“
  // (Jan, 27. 11. 2026).
  && (!i.mk || mkVisible.value || mkPanelOpen.value || mkPickMode.value
      || (tool.value === 'edit' && editingId.value === i.id))
  // V režimu ČÍSLOVÁNÍ musí být skrytá čísla VIDĚT (jako u nástroje Ruka):
  // jinak uživatel nepozná, co už očísloval a co ne (Jan, Nov 2026).
  && (!(i.barNum && barNumsHidden.value) || tool.value === 'edit' || barnumMode.value)));

// Skoky, které začínají na aktuální stránce
const currentJumps = computed(() => jumps.value.filter(j => j.fromPage === currentPage.value));

// Cache přednačtených stránek (canvasy) pro rychlé listování
const cached = reactive(new Map());      // key -> canvas
// key -> { canvas, w, h }: ne jen „hotovo", ale i KTERÝ canvas a v jakém
// rozlišení. Bez identity canvasu se po vyhození z cache hlásila hotová
// stránka, jejíž bitmapa už byla uvolněná → prázdná (bílá) stránka.
const preRendered = new Map();
const renderPromises = new Map();        // key -> Promise (probíhající render)
const renderTasks = new Map();           // key -> pdf.js RenderTask (pro zrušení)
const docMap = new Map();                 // songId -> offscreen doc cache (od pdf.js)
let renderToken = 0;                      // generační token: zruší zastaralé rendery při rychlém listování
let prefetchToken = 0;                    // stejné pro přednačítání sousedů

const songName = computed(() => song.name || song.fileName || '');

// Rotace jde na .rotor, ne na canvas — anotační vrstva i tlačítka skoků jsou
// jeho sourozenci, takže se otočí SPOLU s notami a zůstanou přilepené k místu,
// kam je uživatel naklepal. Kdyby se otáčel jen canvas, kreslilo by se vedle.
// .stage jen nese zoom a posun a má rozměry podle toho, jak stránka po otočení
// zabírá (při 90°/270° prohozené) — tím se otočená stránka správně vejde.
//
// ŽIVÁ rotace (prsty / držení tlačítka) je POUZE CSS a PDF se při ní nikdy
// nepřekresluje (Jan: „obrázek se neustále přegenerovává, hrozně se to seká“).
//
// Model, který to drží jednoduchý a plynulý:
//   * Bitmapa stránky se VŽDY kreslí v NEOTOČENÉM měřítku (fit-na-šířku), ať je
//     zrovna otočená jakkoli. Cache tedy nemusí být klíčovaná rotací a otočení
//     neinvaliduje ani jeden canvas → žádné překreslování při rotaci.
//   * `.rotor` se jen otočí (`rotate(Ndeg)`) a `.stage` přeškáluje hotovou
//     bitmapu (`liveFit`) — ale JEN u čtvrtvrtových orientací (±90° tlačítko),
//     kde se papír musí vejít. Rotace prsty je rigidní (měřítko 1).
//   * `liveFit` = poměr měřítka, které má papír po otočení mít (`fitScale`),
//     k měřítku, ve kterém je bitmapa nakreslená. Otočený papír se ZMENŠUJE jen
//     při vědomé změně orientace; meziúhly se jen otáčejí a smí přesáhnout okraj
//     (Jan: „Může být mimo okraje. Případně si to pak zmenším.“).
//   * DŮSLEDEK: zoom ani posun uživatele se otočením NESMÍ hnout. Uživatel
//     vidí přesně ten stav, který měl pod rukama, jen otočený.
const stageStyle = computed(() => ({
  width: visW.value + 'px',
  height: visH.value + 'px',
  transform: 'translate(' + panX.value + 'px,' + panY.value + 'px) scale(' + (zoom.value * liveFit.value) + ')',
  transformOrigin: 'center center',
  willChange: 'transform',
}));
// `liveFit` = přeškálování už vykreslené bitmapy. Je to OBYČEJNÝ REF, ne computed
// z úhlu — a v tom je celá oprava Janovy stížnosti „po dokončení rotace se obraz
// pohne. Zoom i pozici.“
//
// CO BYLO ŠPATNĚ (naměřeno v headless Chrome, sonda probe-release-snap.py):
//   Dřív se `liveFit` počítal Z ÚHLU (contain-fit otočeného papíru dělený
//   měřítkem bitmapy), a aby nebyl vidět skok v okamžiku, kdy se gesto rozhodne
//   pro rotaci, byl zpožděný „rampou“ (ROT_EASE_DEG = 30°). Jenže tím se skok
//   jen PŘESUNUL na konec gesta: dokud rampa běžela, držel `liveFit` vyhlazenou
//   (a tedy ŠPATNOU) hodnotu, a v okamžiku puštění prstu se přepnul na přesnou —
//   naměřeno 0,9097 → 0,7741 v JEDNOM SNÍMKU, tj. **−14,9 % skok**. Uživatel to
//   vidí přesně tak, jak to popsal: po dokončení rotace (při „přegenerování“)
//   se papír zmenší a s ním se posune i střed obrazu. U krátkého gesta (12°) je
//   rampa nejvíc mimo, takže skok je největší.
//
// SPRÁVNÝ MODEL (a Jan ho popsal slovy „obraz po rotaci zkrátka zůstal přesně
// tak jak je, jak si ho uživatel nastavil“): **rotace je RIGIDNÍ — mění jen
// úhel, měřítko ani posun nikdy.** `liveFit` proto mění VÝHRADNĚ ±90° TLAČÍTKO
// (vědomá změna orientace stránky, kde se papír opravdu musí vejít) a vycentrování;
// žádná rotační cesta (gesto prsty, 1°, 0,1°, držení) na něj nesahá.
//   * Gesto: `liveFit` se nemění vůbec → není co skákat, ani na začátku, ani po
//     puštění. Zbývá jediná práce na snímek = `rotate()` na `.rotor` (GPU), takže
//     je to plynulejší i výkonnostně — vypadla reaktivní závislost stage na úhlu.
//   * Otočený papír na velký úhel přesahuje čtecí plochu (ořez) — to je záměr
//     a je to vidět; na srovnání křivého skenu i na 90° orientaci slouží tlačítka.
//   * Strop 2,5 je jen pojistka proti absurdnímu roztažení; reálně je cíl <= 1.
const liveFit = ref(1);
// Měřítko, které má papír po otočení na `deg` mít (poměr k nakreslené bitmapě).
// V nule vychází přesně 1 (fitScale(0) == měřítko bitmapy), takže návrat do 0°
// nemá zlom pravidla.
function fitFor(deg) {
  const bd = baseDims.value;
  if (!bd.w || !bd.h) return 1;
  // Bez otočení je bitmapa nakreslená přesně v cílové velikosti (fit-na-šířku,
  // u rámu navíc omezený výškou) → žádné přeškálování.
  if (!deg) return 1;
  const drawn = cssW.value / bd.w;          // měřítko nakreslené bitmapy
  if (!(drawn > 0)) return 1;
  return Math.min(2.5, fitScale(bd.w, bd.h, deg) / drawn);
}
// Cílové měřítko pro daný úhel. „Vejít se CELÁ" má smysl jen u ČTVRTVRTOVÝCH
// orientací (tlačítko ±90°, uložené zobrazení stránky na šířku) — tam se papír
// opravdu musí vejít, jinak by na šířku přetékal. U MEZIÚHLŮ (křivý sken
// srovnávaný prsty o 2°) by „vejít se celá" znamenalo, že se papír při každém
// stupni zmenšuje a zase zvětšuje — přesně to cuknutí, které Jan nechce.
// Meziúhly proto jedou RIGIDNĚ: měřítko 1, papír se jen otáčí.
function fitTargetFor(deg) {
  const whole = Math.abs(deg % 90) < 0.001 || Math.abs(Math.abs(deg % 90) - 90) < 0.001;
  return whole ? fitFor(deg) : 1;
}
const rotorStyle = computed(() => ({
  width: cssW.value + 'px',
  height: cssH.value + 'px',
  transform: 'translate(-50%, -50%)' + (rot.value ? ' rotate(' + rot.value + 'deg)' : ''),
  // Úhel stránky pro POTOMKY, kteří se mají narovnat (tlačítka skoků).
  // Hodnota je ve stupních, potomek si udělá `rotate(-1 * var(--rot))`.
  '--rot': rot.value + 'deg',
}));
// Rozměry, jak stránka po otočení zabírá na obrazovce
const visW = computed(() => Math.round(rotAvail(cssW.value, cssH.value, rot.value).w));
const visH = computed(() => Math.round(rotAvail(cssW.value, cssH.value, rot.value).h));

function pathD(it) {
  // 1-bodový díl (zbytek tahu rozdělený gumou) se vykreslí jako tečka
  if (it.points.length === 1) {
    const p = it.points[0];
    const r = Math.max(1.5, (it.width || 2) / 2);
    return `M${p.x - r},${p.y} a${r},${r} 0 1,0 ${r * 2},0 a${r},${r} 0 1,0 ${-r * 2},0`;
  }
  return it.points.map((p, i) => (i === 0 ? `M${p.x},${p.y}` : `L${p.x},${p.y}`)).join(' ');
}

// --- Načtení ---
onMounted(async () => {
  // Bílá stavová lišta — plátno pod notami pokračuje až do horního okraje.
  nastavBarvuListy(TC_CTECKA);
  // Pozici pro návrat po aktualizaci si přečti HNED na začátku — níž se čeká
  // na PDF a každá změna aktuální stránky by `noty.lastPos` přepsala dřív, než
  // se stihne obnovit (Jan, 27. 11. 2026: „vrací se vždy na první stránku“).
  const bootPosRaw = readLocal(POS_KEY);
  const bootFlagRaw = readLocal(UPDATE_KEY);
  // DIAG (jen dev): zvenčí se dostat k renderu stránky a detekci čar, aby šla
  // změřit skutečná geometrie skenu bez hádání. V produkci se nepřidává.
  if (import.meta.env.DEV) {
    window.__barDev = { renderPageRegion, getPageWidthHeight, detectBarlines, detectPageSystems, song, currentPage, layerScale, annotations, stretchPlan, stretchExtraU, cropBox, cssW, cssH, planStretch, stretchFactor, setStretchFactor, stretchLess, stretchMore, barFillPreview, commitBarFill, fillPageAt, fillSystemAt, barStep, barNext, barLast, barLift, barNumsHidden, barGoValue, pageItems, toast, goToTypedBar, barIndex, barSelArmed, barInsertArmed, barnumMode, annotMode, toggleBarnum, editingId, barFillPageBusy, runBarFillPage, marks, mkPickMode, mkPanelOpen, mkVisible, toggleMarkVisible, openMarks, startMarkPick, mkLabel, mkInsertAt, saveMark, goToTypedMark, mkJumpValue, findMarkTarget, barJumpMark, gotoPage, jumps, jumpMode, jumpStart, jumpEnd, jumpLabel, jumpColor, jumpSize, jumpPlace, jumpPlaceMode, jumpPlacePoints, jumpToMark, jumpTargetMode, jumpEditId, jumpFlash, toggleJumpMode, saveJump, goJump, editJump, startJumpTarget, commitJumpTarget, startJumpPlace, commitJumpPlace, shownTargetMarks, jumpBoxStyle, jumpStripStyle, JUMP_COLORS, jumpMarkStyle,
    stripMode, setStripMode, stripHasSwitch, mkActiveId, stripActiveId, goMark,
    setTool, hlMode, hlPoints, hlRectHeight, jumpDragRect,
    mkStripGroups, mkStripOpenKey, goStripGroup, mkStripManual, mkStripPickKey, mkStripCurrentKey,
    jumpMarkW, jumpMarkH, jumpMarkShape, jumpMarkBorder, jumpMarkFill, jumpMarkColor,
    JUMP_MARK_SIZES, JUMP_MARK_SHAPES, setJumpMarkSize, selectJumpPart, jumpSel,
    jumpPartGeom, jumpSelOnPage, nextPage, prevPage, tool, controlMode,
    annotSize, annotColor, eraseStrokeOnSeg, applyErase, history, redoStack, pushHistory, undoAnnot, redoAnnot,
    saveAnnotations, dropDanglingStrokeDots, eraserSize, setEraserSize, ERASER_RADII };
  }
  await nextTick();
  loadPanelOffsets();   // panely tam, kam si je uživatel odtáhl
  installBackGuard();   // obrana proti systémovému gestu zpět
  loadTextSize();   // velikost textu zvolená při minulém vkládání (viz textSize)
  loadTextStyle();  // barva textu + rámeček zvolené při minulém vkládání
  loadNoteSize();   // velikost noty zvolená při minulém vkládání (viz noteSize)
  const s = await dbGetSong(props.id);
  if (!s) { router.push('/'); return; }
  song.id = s.id; song.data = s.data; song.name = s.name; song.fileName = s.fileName;
  resetBarScan();   // index taktů z PDF patří k předchozí skladbě
  loadBarNextForSong();   // počítadlo čísel taktů je per skladba

  // Načíst skupinu (setlist) z query, pokud je otevřeno přes skupinu
  const gid = router.currentRoute.value.query.group;
  console.log('[group] query.group =', gid);
  if (gid) {
    const g = await dbGetGroup(gid);
    console.log('[group] dbGetGroup =', g);
    if (g && g.songIds.length) {
      group.value = g;
      const all = await dbGetAllSongs();
      groupSongs.value = g.songIds.map(id => all.find(x => x.id === id)).filter(Boolean);
      groupIndex.value = groupSongs.value.findIndex(x => x.id === props.id);
      console.log('[group] loaded, groupSongs =', groupSongs.value.length, 'groupIndex =', groupIndex.value);
    } else {
      console.log('[group] group null nebo bez skladeb');
    }
  }

  const dim = await getPageWidthHeight(song, 1);
  rawPageCount.value = await getPageCount(song);
  // Odebrané stránky jsou uložené na skladbě (součást PDF, ne UI stav).
  await loadHiddenPages();
  recomputePageOrder();
  // PRVNÍ otevření skladby musí respektovat odebrané stránky: `currentPage`
  // začíná na 0 (index do PDF), takže když je 1. stránka odebraná, vykreslila se
  // právě ona — počítadlo hlásilo „1 / 5“, ale na papíře byla odebraná stránka.
  // Při listování to spraví `gotoPage()`, `switchSong()` to dělá taky; tady to
  // chybělo (Jan, Oct 2026).
  currentPage.value = visiblePages.value[0] ?? 0;

  const saved = await dbGetAnnotations(props.id);
  if (saved && Array.isArray(saved.items)) annotations.value.items = saved.items;
  mkOrder.value = (saved && Array.isArray(saved.mkOrder)) ? saved.mkOrder : null;
  mkVisible.value = !!(saved && saved.mkVisible);
  if (saved && Number.isFinite(saved.mkSize)) mkSize.value = saved.mkSize;
  else syncMkSizeFromItems();
  // Nová skladba = nové záložky → otevřená skupina v liště se řídí aktuální
  // stránkou, ne ručním zavřením z předchozí skladby.
  resetStripGroupPick();
  // Razítko soustavy, ve které jsou anotace uložené (viz rebaseAnnotationRef).
  annotRefOnLoad = (saved && saved.ref) ? saved.ref : null;
  jumpsRebased = false;
  // Staré noty (směr nožičky v klíči) → nový zápis se `flipY` (viz normalizeNoteFlips)
  const norm1 = normalizeNoteFlips();
  // Staré jemné barvy → nová výrazná paleta (rovnou, bez zásahu uživatele)
  const upg1 = upgradeAnnotationColors();
  // Zbytky po staré gumě (1-bodové kusy tahu = „podivné body“ v notách)
  const dots1 = dropDanglingStrokeDots();
  if (norm1 || upg1 || dots1) {
    await dbSaveAnnotations(annotationsForDb(annotations.value.items));
  }

  // Načíst skoky (Da Capo / VIDE)
  const savedJumps = await dbGetJumps(props.id);
  if (savedJumps && Array.isArray(savedJumps.items)) jumps.value = savedJumps.items;

  // Načíst záložky (konkrétní stránky)
  const savedBookmarks = await dbGetBookmarks(props.id);
  if (savedBookmarks && Array.isArray(savedBookmarks.items)) {
    bookmarks.value = savedBookmarks.items;
    // Pořadí přežije reload: ruční přerovnání (manualOrder) se ukládá do DB.
    // Bez něj se záložky srovnají vzestupně podle stránky.
    bmManualOrder.value = !!savedBookmarks.manualOrder;
    if (!bmManualOrder.value) bookmarks.value.sort((a, b) => a.page - b.page);
  }

  // Načíst uložená zobrazení jednotlivých stránek (zoom/posun/rotace)
  pageViews.clear();
  const pvs = await dbGetAllPageViews(song.id);
  for (const pv of pvs) if (pv && pv.page != null) pageViews.set(pv.page, pv);

  // Velikost stránky aby se vešla na výšku
  computeFit();
  syncViewerW();   // šířka okna pro --edge-w (okrajové pruhy nesmí lhát o hraně)
  // Aplikovat uložené výchozí zobrazení (stránka → skladba → fit), jinak fit 1.0
  await applySongView();
  await renderCurrent();
  // Přepočet anotací do soustavy, ve které se právě kreslí (viz rebaseAnnotationRef)
  await rebaseAnnotationRef();
  loading.value = false; // první stránka vykreslena → skrýt loading
  // Po AKTUALIZACI appky se vrátíme na stránku, kde uživatel byl (Jan, 27. 11.
  // 2026). Tlačítko „Aktualizovat“ si před reloadem nechá v localStorage
  // značku; tady se spotřebuje. Bez značky se skladba otvírá jako dřív na
  // první stránce.
  restoreAfterUpdate(bootPosRaw, bootFlagRaw);
  window.addEventListener('resize', onResize);
  // Udržet displej zapnutý, dokud je prohlížeč otevřený (jako jiné appky)
  setupWakeLock();
  // Změřit výšku horní lišty → CSS proměnná pro kotvení panelů pod ni.
  // ResizeObserver ji drží aktuální i při změně písma/otočení displeje.
  measureBar();
  if (barEl.value && typeof ResizeObserver !== 'undefined') {
    barObs = new ResizeObserver(measureBar);
    barObs.observe(barEl.value);
  }
});

function measureBar() {
  const b = barEl.value;
  if (b) topBarH.value = Math.round(b.getBoundingClientRect().height);
}

// --- Návrat na stejnou stránku po aktualizaci -------------------------------
// Kde uživatel v notách byl, si pamatujeme v localStorage (id skladby + index
// stránky). Restart appky kvůli aktualizaci je jediná situace, kdy se pozice
// obnovuje sama — jinak se skladba otvírá na první stránce jako dřív.
const POS_KEY = 'noty.lastPos';
const UPDATE_KEY = 'noty.restoreAfterUpdate';
const UPD_POS_KEY = 'noty.updatePos';   // pozice zamrzlá při ťuknutí na Aktualizovat
const readLocal = (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } };
const dropLocal = (k) => { try { localStorage.removeItem(k); } catch (e) { /* nic */ } };
// Během obnovování se stránka mění „sama“ — taková změna není nová pozice
// uživatele a nesmí smazat značku pro návrat.
let _posRestoring = false;
function rememberPosition() {
  if (_posRestoring) return;
  try {
    localStorage.setItem(POS_KEY, JSON.stringify({ id: song.id, page: currentPage.value, t: Date.now() }));
  } catch (e) { /* soukromý režim */ }
}
// `bootPosRaw` / `bootFlagRaw` = hodnoty přečtené na ZAČÁTKU mountu (viz
// onMounted): při startu se `lastPos` přepíše první vykreslenou stránkou dřív,
// než se PDF načte, a obnovení pak skončilo vždy na jedničce.
function restoreAfterUpdate(bootPosRaw, bootFlagRaw) {
  const flag = Number(bootFlagRaw || 0);
  if (!flag) return;
  if (Date.now() - flag > 5 * 60 * 1000) {   // stará značka (appka mezitím jinde)
    dropLocal(UPDATE_KEY); dropLocal(UPD_POS_KEY);
    return;
  }
  // Přednost má pozice zamrzlá při ťuknutí na Aktualizovat; záloha je snímek
  // `lastPos` z prvního okamžiku startu (starší data, kde `updatePos` nebylo).
  let pos = null;
  try { pos = JSON.parse(readLocal(UPD_POS_KEY) || 'null'); } catch (e) { pos = null; }
  if (!pos) { try { pos = JSON.parse(bootPosRaw || 'null'); } catch (e) { pos = null; } }
  if (!pos || pos.id !== song.id) { dropLocal(UPDATE_KEY); dropLocal(UPD_POS_KEY); return; }
  const page = Number(pos.page);
  if (!Number.isInteger(page) || page < 0 || page >= rawPageCount.value) return;
  if (page === currentPage.value) return;
  _posRestoring = true;
  gotoPage(page, true);
  nextTick(() => {
    _posRestoring = false;
    rememberPosition();   // ať `lastPos` nezůstane na předstartovní hodnotě
  });
}
// Značku maže až SKUTEČNÉ listování uživatele. Kdyby se smazala hned při
// obnovení, druhý start těsně po aktualizaci (service worker, pád, ruční
// reload) by skončil na jedničce.
watch(currentPage, () => {
  rememberPosition();
  if (!_posRestoring) { dropLocal(UPDATE_KEY); dropLocal(UPD_POS_KEY); }
});

onUnmounted(() => {
  // Zpět do knihovny = tmavá stavová lišta (čtečka měla bílou).
  nastavBarvuListy(TC_KNIHOVNA);
  panelDragEnd();          // nedokončené tažení panelu nesmí nechat viset listenery
  uninstallBackGuard();
  window.removeEventListener('resize', onResize);
  if (barObs) { barObs.disconnect(); barObs = null; }
  disconnectThumbObserver();
  releaseWakeLock();
  clearTimeout(_bmSaveTimer);
  if (toastTimer) { clearTimeout(toastTimer); toastTimer = null; }
  if (_rotCommitTimer) { window.clearTimeout(_rotCommitTimer); _rotCommitTimer = null; }
  cancelRotTween(false);
  _bmDrag = null;
});

// --- Screen Wake Lock: displej nezhasíná, dokud je prohlížeč otevřený ---
let wakeLock = null;
let wakeTimer = null;
let wakeVisibleHandler = null;
async function acquireWakeLock() {
  try {
    if ('wakeLock' in navigator) {
      wakeLock = await navigator.wakeLock.request('screen');
      // Znovu vyžádat, když se lock ztratí (OS/prohlížeč ho časem uvolňuje) —
      // jinak se displej po chvíli začne zase stmívat.
      wakeLock.addEventListener('release', () => {
        wakeLock = null;
        // Pokud je viewer stále otevřený, okamžitě vyžádáme znovu
        acquireWakeLock();
      });
    }
  } catch (err) {
    console.warn('Wake Lock nelze aktivovat', err);
  }
}
function setupWakeLock() {
  acquireWakeLock();
  // Prohlížeč může lock uvolnit i bez události (např. při ztrátě aktivity),
  // proto periodicky znovu vyžádáme a při návratu do karty taky.
  window.clearInterval(wakeTimer);
  wakeTimer = setInterval(() => { if (!wakeLock) acquireWakeLock(); }, 10000);
  wakeVisibleHandler = () => {
    // Návrat do karty: OS mohl během spánku zahodit dotyky/tah perem bez
    // pointerupu → visel by `_activePointerId` a listování by bylo mrtvé.
    resetGestureState();
    if (document.visibilityState === 'visible') acquireWakeLock();
  };
  document.addEventListener('visibilitychange', wakeVisibleHandler);
}
function releaseWakeLock() {
  if (wakeTimer) { window.clearInterval(wakeTimer); wakeTimer = null; }
  if (wakeVisibleHandler) { document.removeEventListener('visibilitychange', wakeVisibleHandler); wakeVisibleHandler = null; }
  if (wakeLock) { wakeLock.release().catch(() => {}); wakeLock = null; }
  // Držení otáčení nesmí přežít odchod z prohlížeče
  rotHoldCancel();
}

let availW = 800, availH = 1100;
// Je pro aktuální stránku rám opravdu aktivní? (řídí se uloženou preferencí)
let frameActive = false;

// Rozměry, jak stránka PO OTOČENÍ zabere na obrazovce (pro fit a centrování)
function rotAvail(baseW, baseH, deg) {
  if (!deg) return { w: baseW, h: baseH };
  const a = Math.abs(deg) * Math.PI / 180;
  const cos = Math.abs(Math.cos(a)), sin = Math.abs(Math.sin(a));
  return { w: baseW * cos + baseH * sin, h: baseW * sin + baseH * cos };
}
// Měřítko stránky. Bez otočení zůstává ZABĚHNUTÉ fit-na-šířku (Jan: „ze všeho
// vejde celá stránka" je moc malé); s otočením se musí otočená stránka vejít
// CELÁ, jinak by její okraje zašly pod horní lištu.
// `zoom` zůstává násobitel nad tímhle měřítkem (1 = přesně tohle).
function fitScale(baseW, baseH, deg) {
  if (!baseW || !baseH) return 1;
  // Obsah se vždy vejde do CELÉ šířky čtecí plochy (i s rámem — okrajové
  // tap zóny se s rámem ignorují, Jan: „roztáhneme ten rám až do krajů“).
  if (!deg) return availW / baseW;
  const r = rotAvail(baseW, baseH, deg);
  return Math.min(availW / r.w, availH / r.h) * 0.985;
}

// Uložené výchozí zobrazení skladby (globální) — zoom, posun i rotace
async function applySongView() {
  const view = await dbGetSongView(song.id);
  songView.value = view || null;
  songZoom.value = (view && view.zoom) ? view.zoom : 1.0;
  hasSavedZoom.value = !!view;
  await applyPageView();
  updatePageViewFlag();
}
// Uložené zobrazení AKTUÁLNÍ stránky má přednost; jinak globální nastavení
// skladby; jinak fit 100 %. Uložená hodnota `null` = „tuhle položku zdediť
// z globálního nastavení" (aby stránka s uloženým zoomem nepotlačila
// globální rotaci).
async function applyPageView() {
  const pv = pageViews.get(currentPage.value) || null;
  const v = songView.value;
  zoom.value = (pv && pv.zoom != null) ? pv.zoom : ((v && v.zoom) ? v.zoom : 1.0);
  rot.value  = (pv && pv.rot  != null) ? pv.rot  : ((v && v.rot)  ? v.rot  : 0);
  panX.value = (pv && pv.panX != null) ? pv.panX : ((v && v.panX) ? v.panX : 0);
  panY.value = (pv && pv.panY != null) ? pv.panY : ((v && v.panY) ? v.panY : 0);
  // Rám (ořez) je JEN centrování obsahu — měřítko a posun zůstávají uživateli.
  // Dřív se tu při aktivním rámu zoom/posun vynulovaly, takže se kombinace
  // „ořez + 95 %“ nikdy neuložila (uložilo se 1,0). Rám a zoom jsou dvě
  // nezávislé věci a ukládají se spolu v `pview`.
  // Měřítko musí odpovídat právě nastavenému úhlu — uložená stránka na šířku
  // (nebo vrácení na 0°) se musí správně vejít, ne zdědit měřítko z jiné orientace.
  liveFit.value = fitTargetFor(rot.value);
  // Až se canvas po případném renderu dovykreslí, dorovnat jeho rozměry.
  nextTick(() => commitRotation());
}
// Je aktuální stránka nastavená zvlášť?
function updatePageViewFlag() {
  const pv = pageViews.get(currentPage.value);
  hasSavedPageView.value = !!(pv && (pv.zoom != null || pv.rot != null || pv.panX != null || pv.panY != null));
}
// Uloží aktuální zoom + posun + rotaci jako výchozí pro CELOU skladbu
async function saveZoomAsDefault() {
  songView.value = { zoom: zoom.value, panX: panX.value, panY: panY.value, rot: rot.value, frame: songFrame.value ? 1 : 0 };
  songZoom.value = zoom.value;
  hasSavedZoom.value = true;
  await dbSaveSongView({
    songId: song.id, zoom: zoom.value, panX: panX.value, panY: panY.value, rot: rot.value,
    frame: songFrame.value ? 1 : 0,
  });
  showToast('Výchozí zobrazení skladby uloženo');
}
// Uloží aktuální zoom + posun + rotaci jako výchozí pro TUTO stránku.
// Při vycentrování má přednost před globálním nastavením skladby.
async function savePageViewAsDefault() {
  const page = currentPage.value;
  const view = {
    songId: song.id, page, zoom: zoom.value, panX: panX.value, panY: panY.value,
    rot: rot.value, frame: frameActive ? 1 : 0,
  };
  pageViews.set(page, view);
  hasSavedPageView.value = true;
  await dbSavePageView(view);
  showToast('Výchozí zobrazení stránky ' + (page + 1) + ' uloženo');
}
// Zruší zvláštní nastavení této stránky → zpět na globální / fit
// Pomocná cesta po jakékoli změně preferencí: zahodit cache (mění se rám,
// zoom i rozměry) a překreslit podle nového stavu.
async function afterPrefsChange(msg) {
  resetPageCache();
  await applyPageView();
  updatePageViewFlag();
  await renderCurrent();
  if (msg) showToast(msg);
}
// Samostatné mazání pro každou formu preference (menu Zobrazení).
async function deletePageView() {
  const page = currentPage.value;
  if (!pageViews.has(page)) return;
  pageViews.delete(page);
  await dbDeletePageView(song.id, page);
  await afterPrefsChange('Zobrazení stránky smazáno');
}
async function deleteSongView() {
  if (!songView.value) return;
  songView.value = null;
  songZoom.value = 1.0;
  hasSavedZoom.value = false;
  await dbDeleteSongView(song.id);
  await afterPrefsChange('Výchozí zobrazení skladby smazáno');
}
// Rám je GLOBÁLNÍ přepínač skladby — žádné mazání „rámu stránky“ tu není;
// vypnutí dělá totéž tlačítko ořezu.

// --- TOVÁRNÍ RESET ZOBRAZENÍ ------------------------------------------------
// Smaže úplně všechny preference zobrazení této skladby: uložené pohledy
// všech stránek, globální zobrazení skladby i globální rám. Anotace, záložky,
// skoky ani odebrané stránky se NEMAŽOU — je to reset zobrazení, ne not.
// Destruktivní akce bez dialogu (Jan dialogy nechce): první klepnutí tlačítko
// jen „nabije“, druhé do 4 s teprve maže.
const resetArmed = ref(false);
let resetArmTimer = null;
function disarmReset() {
  resetArmed.value = false;
  if (resetArmTimer) { clearTimeout(resetArmTimer); resetArmTimer = null; }
}
async function factoryResetViews() {
  if (!resetArmed.value) {
    resetArmed.value = true;
    if (resetArmTimer) clearTimeout(resetArmTimer);
    resetArmTimer = setTimeout(disarmReset, 4000);
    showToast('Klepni znovu — smaže všechny preference zobrazení');
    return;
  }
  disarmReset();
  await dbDeleteAllPageViews(song.id);
  pageViews.clear();
  await dbDeleteSongView(song.id);
  songView.value = null;
  songZoom.value = 1.0;
  hasSavedZoom.value = false;
  songFrame.value = false;
  stretchFactor.value = 1;
  const s = await dbGetSong(song.id);
  if (s) { s.frame = 0; s.stretch = 1; await dbSaveSong(s); }
  await afterPrefsChange('Všechny preference zobrazení smazány');
}
// Otočení stránky o delta stupňů (kladné = vpravo) — z TLAČÍTEK.
// Rotace je ČISTĚ CSS záležitost (bitmapa je vždy neotočená), takže velký skok
// (90°) se dá plynule DOBĚHNOUT animací úhlu — nic se přitom nepočítá z pdf.js
// a nic se nepřekresluje. Bez toho papír na jeden snímek skočí a je cítit
// cuknutí; s tweenem se otočí stejně plynule jako prsty.
// ⚠️ Tween mění i měřítko (`liveFit`) — je to vědomá změna orientace, kdy se
// otočená stránka musí vejít do čtecí plochy. Proto se cíl měřítka nastaví JEDNOU
// na začátku animace (papír se plynule zmenšuje/zvětšuje spolu s otáčením)
// a snímky animace do něj už nesahají.
function rotateBy(delta) {
  if (Math.abs(delta) >= ROT_TWEEN_MIN_DEG) { tweenRotation(delta); return; }
  setRotation(normDeg(rot.value + delta));
}
const ROT_TWEEN_MIN_DEG = 20;    // menší kroky (1°, 0,1°) jsou spojité samy
let _rotTween = null;            // { from, delta, dur, start, raf }
function tweenRotation(delta) {
  cancelRotTween(true);
  const from = rot.value;
  const to = normDeg(from + delta);
  // Trvání roste s úhlem, ale drží se v rozumných mezích (delší už působí loudavě).
  const dur = Math.max(140, Math.min(340, Math.abs(delta) * 3.0));
  // ⚠️ Měřítko se musí animovat SPOLU s úhlem — kdyby se nastavilo na cílovou
  // hodnotu hned na začátku, papír by v jednom snímku skočil (naměřeno −30 %)
  // a teprve pak se otáčel. Oba konce drží `fitTargetFor`: u meziúhlů je to 1
  // (rigidní), u ±90° fit otočené stránky, takže se papír plynule zmenšuje.
  const fitFrom = fitTargetFor(from);
  const fitTo = fitTargetFor(to);
  liveFit.value = fitFrom;
  const start = performance.now();
  const state = { from, delta, dur, start, raf: 0 };
  _rotTween = state;
  const step = (now) => {
    const t = Math.min(1, (now - start) / dur);
    const e = t * t * (3 - 2 * t);            // smoothstep — rozjezd i doběh
    rot.value = normDeg(from + delta * e);
    liveFit.value = fitFrom + (fitTo - fitFrom) * e;
    if (t < 1) {
      state.raf = requestAnimationFrame(step);
    } else {
      if (_rotTween === state) _rotTween = null;
      rot.value = to;
      liveFit.value = fitTo;
      if (_rotCommitTimer) { window.clearTimeout(_rotCommitTimer); _rotCommitTimer = null; }
      commitRotation();
    }
  };
  state.raf = requestAnimationFrame(step);
}
// Zruší rozběhnutou animaci. `settle` = dorazit na cílový úhel (jinak by stránka
// zůstala viset mezi dvěma polohami, když uživatel klikne podruhé).
function cancelRotTween(settle = false) {
  const s = _rotTween;
  if (!s) return;
  cancelAnimationFrame(s.raf);
  _rotTween = null;
  if (settle) rot.value = normDeg(s.from + s.delta);
}
// Jediné místo, které mění úhel po MALÝCH krocích (tlačítka 1°/0,1°, držení):
// nastaví úhel a po chvíli nečinnosti (tj. po skončení držení) dorovná cache.
// ⚠️ Měřítko (`liveFit`) tady ZÁMĚRNĚ neměníme. Rotace je rigidní: když si
// uživatel drží prstem nebo tlačítkem 1° papír v nějakém přiblížení, papír se
// jen otáčí a nikdy se mu nezmění měřítko ani posun (Jan: „obraz po rotaci
// zkrátka zůstal přesně tak jak je, jak si ho uživatel nastavil“). Měřítko mění
// pouze ±90° tlačítko (vědomá změna orientace) — viz tweenRotation.
let _rotCommitTimer = null;
const ROT_COMMIT_MS = 450;
function setRotation(deg) {
  rot.value = deg;
  if (_rotCommitTimer) window.clearTimeout(_rotCommitTimer);
  _rotCommitTimer = window.setTimeout(() => { _rotCommitTimer = null; commitRotation(); }, ROT_COMMIT_MS);
}
// Dorovnání po skončení změny úhlu. V novém modelu rotace NEMĚNÍ nic, co by
// vyžadovalo práci: bitmapa je vždy neotočená, `cssW/cssH` na rotaci nezávisí
// a cache je klíčovaná jen stránkou. Kopie canvasy by tedy byla čistě zbytečná
// práce navíc (naměřeno: 1 `drawImage` navíc po každém otočení, i když se obraz
// nezměnil). Kontrolujeme proto jedinou věc, která reálně může nesedět: rozměry
// viditelného canvasu (např. po změně velikosti okna) — a jen tehdy vykreslíme.
function commitRotation() {
  syncViewerW();
  const c = canvasEl.value;
  if (!c) return;
  const want = cssW.value + 'x' + cssH.value;
  const has = parseFloat(c.style.width) + 'x' + parseFloat(c.style.height);
  if (want !== has) renderCurrent();
}
// Zachováno pro gesto dvěma prsty (konec tahu). Dřív tady byl reset zoomu na
// 1.0 a posunu na 0 — to bylo přesně to cuknutí, které Janovi vadilo („stránka
// prvně resetuje svůj zoom a pozici, pak teprve začne rotovat“). Dnes je zoom
// i posun soustředný s rotací, takže se s nimi nesmí hýbat: `keepUserView` proto
// říká jen to, že si uživatel drží svůj pohled a nesahá se na nic.
// Funkce zůstává (volá ji gesto i staré cesty), ale je záměrně inertní vůči
// zoomu/posunu — jediné, co dělá, je dorovnání cache.
async function refreshAfterRotation(keepUserView = false) {
  void keepUserView;
  commitRotation();
}
// Držení tlačítka otáčení = plynulé otáčení (jako auto-repeat na klávesnici).
// Klepnutí udělá JEDEN krok přes @click; držení pustí opakování až po počáteční
// prodlevě, aby se krok nepočítal dvakrát (pointerdown + click u jednoho ťuknutí).
// Během držení se NEPŘEKRESLUJE nic — papír se jen otočí (CSS) a přesné
// dorovnání proběhne jednou po puštění tlačítka (setRotation → commitRotation).
let _rotHoldTimer = null;
let _rotDelayTimer = null;
let _rotHoldValue = 0;
let _rotHoldRepeats = 0;
const ROT_HOLD_DELAY_MS = 400;   // jak dlouho držet, než se rozjede opakování
const ROT_HOLD_STEP_MS = 60;
function rotHoldStart(delta) {
  rotHoldCancel();
  _rotHoldValue = rot.value;
  _rotHoldRepeats = 0;
  _rotDelayTimer = window.setTimeout(() => {
    _rotDelayTimer = null;
    _rotHoldTimer = window.setInterval(() => {
      _rotHoldValue = ((_rotHoldValue + delta) % 360 + 360) % 360;
      setRotation(_rotHoldValue);
      _rotHoldRepeats++;
    }, ROT_HOLD_STEP_MS);
  }, ROT_HOLD_DELAY_MS);
}
function rotHoldCancel() {
  if (_rotDelayTimer) { window.clearTimeout(_rotDelayTimer); _rotDelayTimer = null; }
  if (_rotHoldTimer) { window.clearInterval(_rotHoldTimer); _rotHoldTimer = null; }
}
// Dokončení držení: doladit přesně. Když se opravdu opakovalo, klik, který po
// pointerup následuje, se zahodí (jinak by přidal ještě jeden krok navíc).
function rotHoldStop() {
  const repeated = _rotHoldRepeats > 0;
  rotHoldCancel();
  if (!repeated) return;              // ťuknutí → jeden krok udělá @click
  if (_rotCommitTimer) { window.clearTimeout(_rotCommitTimer); _rotCommitTimer = null; }
  commitRotation();                   // finální dorovnání
  _rotHoldDidRepeat = true;
  window.setTimeout(() => { _rotHoldDidRepeat = false; }, 0);
}
let _rotHoldDidRepeat = false;
// Klepnutí na tlačítko otáčení — po držení se zahodí (krok už proběhl v držení).
function rotateClick(delta) {
  if (_rotHoldDidRepeat) { _rotHoldDidRepeat = false; return; }
  rotateBy(delta);
}
// Úhel pro popisek: celé stupně, ale u jemného doladění ukáže desetinu.
// Jan si u křivého skenu ladí třeba 0,4° — „3°" by mu to zatajilo.
const rotLabel = computed(() => {
  const v = rot.value;
  const rounded = Math.round(v * 10) / 10;
  const isWhole = Math.abs(rounded - Math.round(rounded)) < 0.05;
  return (isWhole ? String(Math.round(rounded)) : rounded.toFixed(1).replace('.', ',')) + '°';
});
// Zruší rotaci a vrátí stránku do výchozího zobrazení.
// Tween se nejdřív dorazí (jinak by animace přepsala nulu, kterou jsme právě
// nastavili) — a zoom/posun uživatele zůstávají, stejně jako u ostatních cest.
async function resetRotation() {
  cancelRotTween(false);
  liveFit.value = fitTargetFor(0);   // zpět do svislé orientace → znovu fit na šířku
  setRotation(0);
}
function computeFit() {
  // .page-area je přes celou výšku (lišta je overlay), ale má padding-top o výšce
  // lišty. Odečteme ho, aby se noty vešly POD lištu a nepod ni nezajely.
  const el = pageAreaEl.value || viewerEl.value;
  if (el) {
    // Lišta je overlay → do fitu nevstupuje. Odečítá se jen skutečné odsazení
    // plochy (symetrické, včetně safe-area), takže ořez využije celou výšku
    // a papír zůstane vycentrovaný.
    const cs = getComputedStyle(el);
    const padT = parseFloat(cs.paddingTop) || 0;
    const padB = parseFloat(cs.paddingBottom) || 0;
    const padL = parseFloat(cs.paddingLeft) || 0;
    const padR = parseFloat(cs.paddingRight) || 0;
    availH = Math.max(200, el.clientHeight - padT - padB - 8);
    availW = Math.max(200, el.clientWidth - padL - padR);
  }
}

// Základní (neotočené) rozměry aktuální stránky v PDF bodech — z nich se počítá
// fit pro otočenou stránku i inverzní rotace souřadnic pero → canvas.
// Musí být reaktivní, protože z něj počítá `fitFor` (a přes něj měřítko pro ±90°).
// Původní past: dokud `liveFit` byl computed s ranou návratovou cestou nad
// NEREAKTIVNÍ proměnnou, dependency tracking se nikdy nezapnul a měřítko zůstalo
// navždy v cache (naměřeno: během celého gesta se nezměnilo). Ref to drží.
const baseDims = ref({ w: 0, h: 0 });

// Referenční soustava = celá stránka při fit na šířku (šířka = availW).
// V ní jsou uložené anotace; ořez se do ní promítá jen přes viewBox.
function pageReference(dim) {
  return { w: Math.round(availW), h: Math.round((dim.height / dim.width) * availW) };
}
// Geometrie zobrazení stránky: výřez obsahu, jeho velikost na displeji
// a tentýž výřez v PDF bodech pro render.
// Rezervy kolem oříznuté stránky (Jan: „10 px z každé strany a 15 px ze spodku“).
// Drží se ve SCREEN px, ne v poměrech stránky — jde o vzduch na displeji.
const FRAME_BOTTOM_RES = 15;
function framedHeight() {
  // Papír je v ploše vycentrovaný, takže se volné místo dělí napůl: aby byl
  // DOLNÍ okraj přesně 15 px, musí být canvas o 2×(15 − padding) nižší.
  const el = pageAreaEl.value;
  if (!el) return Math.max(120, availH - 6);
  const cs = getComputedStyle(el);
  const padB = parseFloat(cs.paddingBottom) || 0;
  const padT = parseFloat(cs.paddingTop) || 0;
  const contentH = el.clientHeight - padT - padB;
  return Math.max(120, contentH - 2 * Math.max(0, FRAME_BOTTOM_RES - padB));
}

function pageGeometry(dim, frac, ref, targetW, maxH = 0) {
  const box = {
    x: frac.x * ref.w, y: frac.y * ref.h,
    w: frac.w * ref.w, h: frac.h * ref.h,
  };
  let scale = targetW / box.w;
  // Oříznutá stránka se musí vejít i NA VÝŠKU. Samotné fit-na-šířku stačilo
  // u celé stránky, ale úzký/svislý výřez se šířkou roztáhl tak, že přetekl
  // displej (Jan: „zvětší na větší velikost než se vejde“). U neoříznuté
  // stránky se nic nemění — tam zůstává zaběhnuté fit-na-šířku.
  if (maxH > 0) scale = Math.min(scale, maxH / box.h);
  return {
    frac, box,
    w: Math.max(1, Math.round(box.w * scale)),
    h: Math.max(1, Math.round(box.h * scale)),
    cropPt: {
      x: frac.x * dim.width, y: frac.y * dim.height,
      w: frac.w * dim.width, h: frac.h * dim.height,
    },
  };
}

async function renderCurrent() {
  const doc = song.data;
  if (!doc) return;
  // Čerstvé měření plochy PŘED geometrií: uložená (zastaralá) výška by
  // nechala výřez přerůst displej a spodek by se ořízl.
  computeFit();
  // Nárok na tuto generaci renderu — při rychlém listování se starší render zruší
  const myToken = ++renderToken;
  const page = currentPage.value;
  const dim = await getPageWidthHeight(song, page + 1);
  if (myToken !== renderToken) return; // mezitím se listovalo dál
  // Bitmapa se VŽDY kreslí v NEOTOČENÉM měřítku — rotaci nese jen CSS na
  // `.rotor` a přeškálování na `.stage` (`liveFit`). Otočením se tedy
  // neinvaliduje cache ani nic nepřekresluje.
  const ref = pageReference(dim);
  refW.value = ref.w;
  refH.value = ref.h;
  const info = await getPageInfo(page);
  const frac = info.frac;
  if (myToken !== renderToken) return;
  // Rám je aktivní jen když si ho přeje preference (uložené zobrazení má
  // přednost) nebo je zapnutý, A detekce našla skutečný výřez.
  const wantFrame = preferredFrame(page);
  const framed = wantFrame && !(frac.x <= 0.001 && frac.y <= 0.001 && frac.w >= 0.999 && frac.h >= 0.999);
  frameActive = framed;
  pageFramed.value = framed;
  const usedFrac = framed ? frac : { x: 0, y: 0, w: 1, h: 1 };
  // Oříznutá stránka nedostane plnou šířku: 15 px rezervy z každé strany,
  // aby osnovy nebyly nalepené na hraně displeje (Jan).
  const geo = pageGeometry(dim, usedFrac, ref, availW,
                          framed ? framedHeight() : 0);
  cropBox.value = geo.box;
  // --- VERTIKÁLNÍ ROZTAŽENÍ (Jan, prosinec 2026) --------------------------
  // Oříznutá stránka je nízká, takže nahoře i dole zbývá dost místa. Noty
  // zůstanou stejně vysoké a roste jen PRÁZDNÁ mezera mezi systémy — do té se
  // nic nekreslí, takže se obsah jen poskládá o kus dál od sebe.
  // Cíl: přesně výška čtecí plochy (nic nepřeteče, nic se nescrolluje).
  const pxPerUnit = geo.box.w > 0 ? geo.w / geo.box.w : 1;
  const gapsU = (info.gaps || []).map(([a, b]) => [a * ref.h, b * ref.h]);
  const targetH = framed ? framedHeight() : 0;
  const wantUnits = targetH > geo.h
    ? ((targetH - geo.h) / pxPerUnit) * stretchFactor.value
    : 0;
  const plan = planStretch(geo.box, gapsU, wantUnits);
  stretchPlan.value = plan.totalH > geo.box.h + 0.5 ? plan : null;
  const extraU = plan.totalH - geo.box.h;
  const extraPx = extraU * pxPerUnit;
  // Výřez v BODECH PDF, který je právě na plátně — nezávislý zdroj pravdy pro
  // přepočet klepnutí v lupě (`_barMapCandidates`, kandidát „plátno“).
  _pageRender = { page, cropPt: { x: geo.cropPt.x, y: geo.cropPt.y, w: geo.cropPt.w, h: geo.cropPt.h } };
  // fitFor počítá měřítko bitmapy vůči těmhle rozměrům (referenční px).
  baseDims.value = { w: geo.box.w, h: geo.box.h };
  cssW.value = geo.w;
  cssH.value = Math.round(geo.h + extraPx);
  // Měřítko po rotaci musí odpovídat právě zjištěnému rámu (fitScale se
  // opírá o `frameActive`).
  liveFit.value = fitTargetFor(rot.value);
  await nextTick();
  if (myToken !== renderToken) return;
  // Render vždy do offscreen canvasu, pak zkopírovat na viditelný.
  // Dva souběžné rendery tak nikdy nepíšou do stejného canvasu.
  const cacheKey = keyFor(page);
  const songId = song.id;
  let off = null;
  try {
    off = await ensurePageRendered(cacheKey, page, geo);
  } catch (e) {
    // Selhání pdf.js (zahlcený worker, render zrušený při vyhazování z cache)
    // nesmí nechat stránku bílou: zahodit plátno a zkusit to jednou znovu.
    if (song.id !== songId) return;   // mezitím se přešlo na jinou skladbu
    console.warn('render stránky ' + (page + 1) + ' selhal, zkouším znovu', e);
    dropPageCanvas(cacheKey);
    try {
      off = await ensurePageRendered(cacheKey, page, geo);
    } catch (e2) {
      console.warn('render stránky ' + (page + 1) + ' selhal i na druhý pokus', e2);
      off = null;
    }
  }
  if (myToken !== renderToken) return; // mezitím se listovalo dál
  if (!off) {
    // Ať to Jan nepovažuje za mrznutí: další klepnutí na stránku to zkusí znovu.
    if (page === currentPage.value) showToast('Stránka se nevykreslila – klepni na ni znovu');
    return;
  }
  // Zkopírovat offscreen canvas na viditelný (scalovaně podle dpr)
  const ctx = canvasEl.value.getContext('2d');
  const dpr = window.devicePixelRatio || 1;
  canvasEl.value.width = Math.round(geo.w * dpr);
  canvasEl.value.height = Math.round((geo.h + extraPx) * dpr);
  canvasEl.value.style.width = geo.w + 'px';
  canvasEl.value.style.height = Math.round(geo.h + extraPx) + 'px';
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, canvasEl.value.width, canvasEl.value.height);
  if (extraPx > 0.5) {
    // Roztažené: pásma obsahu se jen POSOUVAJÍ (1:1, žádné přeškálování, takže
    // noty zůstanou ostré a stejně vysoké), mezi nimi zůstane papír.
    const gapSample = plan.cuts.length
      ? ((plan.cuts[0].y0 + plan.cuts[0].y1) / 2 - geo.box.y) * pxPerUnit * dpr
      : 2 * dpr;
    ctx.fillStyle = paperColorAt(off, gapSample);
    ctx.fillRect(0, 0, canvasEl.value.width, canvasEl.value.height);
    const W = canvasEl.value.width;
    const k = pxPerUnit * dpr;
    for (const b of plan.bands) {
      const sy = (b.y0 - geo.box.y) * k;
      const sh = (b.y1 - b.y0) * k;
      const dy = (plan.mapY(b.y0) - b.y0) * k;
      ctx.drawImage(off, 0, Math.round(sy), W, Math.round(sh),
                    0, Math.round(sy + dy), W, Math.round(sh));
    }
  } else {
    ctx.drawImage(off, 0, 0, canvasEl.value.width, canvasEl.value.height);
  }
  evictCache(page);          // držet jen okno kolem aktuální stránky
  prefetchSiblings(page);
}

// Přednačtení sousedních stránek do offscreen cache, aby listování nečekalo
async function prefetchSiblings(center) {
  const doc = song.data;
  if (!doc) return;
  const myToken = ++prefetchToken;
  for (const i of [center - 1, center + 1, center - 2, center + 2]) {
    if (myToken !== prefetchToken) return;   // listovalo se dál → tohle už nemá smysl
    if (i < 0 || i >= rawPageCount.value) continue;
    const key = keyFor(i);
    // Nezahltit pdf.js worker: víc než dva rendery naráz na tabletu jen
    // zpomalí ten, na který se čeká (aktuální stránku).
    if (renderPromises.size >= 2) return;
    if (preRendered.has(key) || renderPromises.has(key)) continue;
    // VŠECHNY awaity musí být PŘED rozhodnutím „renderuj" — jinak se sem
    // během čekání na rozměry/ořez vklíní druhé přednačtení a obě si vezmou
    // stejný canvas (pdf.js pak hlásí „Cannot use the same canvas during
    // multiple render() operations" a promise zůstane v mapě navždy).
    const dim = await getPageWidthHeight(song, i + 1);
    const ref = pageReference(dim);
    const frac = await getPageCrop(i);
    if (myToken !== prefetchToken) return;
    const framed = preferredFrame(i) && !(frac.x <= 0.001 && frac.y <= 0.001 && frac.w >= 0.999 && frac.h >= 0.999);
    const usedFrac = framed ? frac : { x: 0, y: 0, w: 1, h: 1 };
    // Oříznutá stránka nedostane plnou šířku: 15 px rezervy z každé strany,
    // aby osnovy nebyly nalepené na hraně displeje (Jan).
    const geo = pageGeometry(dim, usedFrac, ref, availW,
                             framed ? framedHeight() : 0);
    ensurePageRendered(key, i, geo).catch((e) => {
      console.warn('přednačtení stránky ' + (i + 1) + ' selhalo', e);
    });
  }
}

// --- JEDINÉ místo, kde se stránka vykresluje do cache ---------------------
// Dřív si `renderCurrent` i `prefetchSiblings` skládaly promise samy a nikdo
// ji neuklízel při chybě. Odmítnutá promise pak zůstala v `renderPromises`
// NAVŽDY: každé další vykreslení té stránky na ni čekalo a spadlo → stránka
// bila bílá až do opuštění díla (Jan, prosinec 2026: „pomůže jen úplně vyjet
// z díla a najet zpět"). Tady se promise uklidí vždy a „hotovo" se zapíše jen
// k canvasu, který opravdu existuje a má správné rozlišení.
function ensurePageRendered(key, pageIdx, geo) {
  const w = Math.max(1, Math.round(geo.w));
  const h = Math.max(1, Math.round(geo.h));
  let myTask = null;
  const off = getOrCreateCacheCanvas(key, w, h);
  const done = preRendered.get(key);
  if (done && done.canvas === off && done.w === w && done.h === h) return Promise.resolve(off);
  const pending = renderPromises.get(key);
  if (pending && pending.pw === w && pending.ph === h) return pending.then(() => off);
  // ⚠️ Žádné `await` mezi testem výš a `renderPromises.set()` níž.
  const p = renderPageRegion(song, pageIdx + 1, off, geo.cropPt, w, h, {
    onTask: (task) => { myTask = task; if (renderPromises.get(key) === p) renderTasks.set(key, task); },
  }).then(() => {
    // Stránka se mohla mezitím vyhodit z cache — pak se výsledek zahodí.
    if (cached.get(key) === off) preRendered.set(key, { canvas: off, w, h });
    return off;
  }).finally(() => {
    if (renderPromises.get(key) === p) renderPromises.delete(key);
    if (myTask && renderTasks.get(key) === myTask) renderTasks.delete(key);
  });
  p.pw = w; p.ph = h;
  renderPromises.set(key, p);
  return p;
}

// Zahodit jednu stránku z cache i s bitmapou (a zrušit běžící render).
function dropPageCanvas(key) {
  const task = renderTasks.get(key);
  if (task) { try { task.cancel(); } catch (e) { /* už doběhl */ } }
  renderTasks.delete(key);
  renderPromises.delete(key);
  preRendered.delete(key);
  const c = cached.get(key);
  if (c) { c.width = 0; c.height = 0; cached.delete(key); }
}

// Vyhodit VŠECHNO (změna preferencí, jiná skladba). Běžící rendery se ruší,
// jinak by po vyčištění dorazily do mapy „hotovo" pro neexistující canvas.
function resetPageCache() {
  for (const k of [...cached.keys()]) dropPageCanvas(k);
  for (const k of [...renderTasks.keys()]) dropPageCanvas(k);
  cached.clear(); preRendered.clear(); renderPromises.clear(); renderTasks.clear();
}

// Klíč cache = jen stránka. Rotace do klíče NEPATŘÍ — bitmapa je vždy neotočená,
// takže otočení stránky nesmí invalidovat cache (dřív se tu klíčovalo `page@deg`,
// což při každé změně úhlu vyhodilo celou cache a přinutilo překreslit PDF).
function keyFor(pageIdx) { return pageIdx + (preferredFrame(pageIdx) ? '@f' : '@n'); }

function getOrCreateCacheCanvas(i, w, h) {
  if (cached.has(i)) return cached.get(i);
  const c = document.createElement('canvas');
  c.width = Math.round(w);
  c.height = Math.round(h);
  cached.set(i, c);
  return c;
}

// Cache stránek smí držet jen omezený počet offscreen canvasů. Každý je
// plnorozlišťový (A4 na dpr 2 ≈ 2,6 Mpx ≈ 10 MB), takže bez omezení jich
// prohlížeč po prolistování dokumentu drží stovky (měřeno: 47 stránek = 630 MB)
// a aplikace se „čím dál více seká" (Jan). Držíme okno kolem aktuální stránky
// (aktuální ±2 a sousedy pro přednačtení) a starší uvolňujeme — při návratu
// zpět se stránka jen znovu vykreslí, což je levnější než držet gigabajty.
const CACHE_KEEP = 7;   // ±3 stránky od aktuální
function evictCache(center) {
  if (cached.size <= CACHE_KEEP) return;
  const keep = new Set();
  for (let d = -3; d <= 3; d++) {
    const p = center + d;
    if (p >= 0 && p < rawPageCount.value) keep.add(p);
  }
  for (const k of [...cached.keys()]) {
    const page = Number(String(k).split('@')[0]);   // klíč je jen číslo stránky
    // Rozpracovaný render NEVYHAZUJ: pdf.js by kreslil do plátna, které jsme
    // právě zmenšili na 0, a jeho promise by spadla. Dožene to příští evikce.
    if (!keep.has(page) && !renderPromises.has(k)) dropPageCanvas(k);
  }
}

function onResize() {
  syncViewerW(); computeFit(); renderCurrent();
  // Změna rozměru plochy = jiná referenční soustava (refW). Bez přepočtu by
  // se poznámky po otočení displeje / změně okna rozešly s notami.
  // Debounce: rotace displeje posílá resize mnohokrát za sebou a každý
  // přepočet by přeškáloval a uložil anotace (zaokrouhlovací drift).
  if (!annotations.value.items.length) return;
  clearTimeout(refRebaseTimer);
  refRebaseTimer = setTimeout(() => { refRebaseTimer = null; rebaseAnnotationRef(); }, 300);
}
let refRebaseTimer = null;
// Šířka okna pro výpočet okrajové zóny (--edge-w). Musí se aktualizovat při
// každé změně rozměru, jinak by vizuál zůstal na staré hodnotě.
function syncViewerW() {
  const el = viewerEl.value;
  if (el) viewerW.value = el.clientWidth;
  // Přetažené panely mohou po změně velikosti/otočení displeje skončit mimo
  // obrazovku — vrátit úchyt na dosah (viz rescuePanelOffsets).
  nextTick(rescuePanelOffsets);
}

// Vyčistí viditelný canvas — při přechodu na novou stránku se nezobrazuje stará
function clearCanvas() {
  const c = canvasEl.value;
  if (!c) return;
  const ctx = c.getContext('2d');
  ctx.clearRect(0, 0, c.width, c.height);
}

// Přesun na stránku (await-ovatelný) — používá se tam, kde na dokončení záleží
// (odebrání stránky, přechod mezi skladbami). `gotoPage` je synchronní varianta
// pro gesta a tlačítka, kde čekat nelze.
async function moveToPage(i) {
  if (i == null || i < 0 || i >= rawPageCount.value) return;
  if (hiddenPages.value.includes(i)) i = nearestVisible(i);
  gotoPage(i);
}
function gotoPage(i, force) {
  if (i < 0 || i >= rawPageCount.value) return;
  // Odebranou stránku přeskoč na nejbližší viditelnou — jinak by zůstal
  // prázdný canvas (stránka se sice vykreslí, ale do listování nepatří).
  if (hiddenPages.value.includes(i)) i = nearestVisible(i);
  if (i === currentPage.value && !force) return;
  endEdit();   // listování = konec výběru prvku (rámeček patří jiné stránce)
  resetGestureState();   // otočení stránky = starý tah/gesto je mrtvé (nedoručí pointerup)
  currentPage.value = i;
  pageSlider.value = visibleIndex.value;
  // Nová stránka má vlastní uložené zobrazení (nebo se použije globální skladby)
  applyPageView();
  updatePageViewFlag();
  // Okamžitá navigace: vyčistit canvas (nezobrazovat starou stránku) a
  // spustit render na pozadí. NEčekáme na dokončení — při rychlém listování
  // by se každý tap zablokoval. Token v renderCurrent zajistí, že se vykreslí
  // jen ta poslední požadovaná stránka.
  clearCanvas();
  renderCurrent();
}

// --- Slider stránek + miniatury ---
function toggleSlider() {
  sliderOpen.value = !sliderOpen.value;
  if (sliderOpen.value) {
    annotMode.value = false; // jiný panel → vypnout anotaci
    zoomPanelOpen.value = false;
    rotPanelOpen.value = false;
    pagesPanelOpen.value = false; pagesListOpen.value = false;
    sharePanelOpen.value = false;
    endEdit();               // a zrušit výběr prvku (rámeček by zůstal viset)
    pageSlider.value = visibleIndex.value;
    for (let i = Math.max(0, visibleIndex.value - 3); i <= Math.min(visiblePages.value.length - 1, visibleIndex.value + 3); i++) {
      ensureThumb(visiblePages.value[i]);
    }
    // Po vykreslení pásu miniatur posunout na aktuální stránku a zapojit lazy-load
    nextTick(() => {
      const strip = thumbStripEl.value;
      if (strip) {
        scrollThumbIntoView(currentPage.value);
        setupThumbObserver(strip);
      }
    });
  } else {
    disconnectThumbObserver();
    // Při zavření slideru zrušit čekající miniatury (rychlé tažení na konec
    // by jinak nechalo ve frontě stovky stránek, které se pak zbytečně renderují)
    if (thumbDebounce) { clearTimeout(thumbDebounce); thumbDebounce = null; }
    thumbQueue = [];
  }
}
// Lazy-load miniatur: načte se, když se miniatura přiblíží do viewportu pásu.
// Pás je virtuální, takže se observer musí znovu zapojit po každé změně okna
// (jinak by se nové prvky nikdy nenačetly).
function setupThumbObserver(strip) {
  disconnectThumbObserver();
  if (!('IntersectionObserver' in window)) return;
  thumbObserver = new IntersectionObserver((entries) => {
    for (const en of entries) {
      if (en.isIntersecting) {
        const idx = Number(en.target.dataset.idx);
        ensureThumb(idx);
        thumbObserver.unobserve(en.target);
      }
    }
  }, { root: strip, rootMargin: '200px' });
  for (const child of strip.children) {
    if (child.dataset.idx != null && !thumbs.has(Number(child.dataset.idx))) {
      thumbObserver.observe(child);
    }
  }
}
function disconnectThumbObserver() {
  if (thumbObserver) { thumbObserver.disconnect(); thumbObserver = null; }
}
// Slidování → živý náhled (hodnota + miniatura), bez navigace.
// Debounce: při rychlém tažení se renderuje jen POSLEDNÍ pozice, ne každá mezilehlá.
// Virtuální pás se při tažení posouvá oknem, takže se musí znovu zapojit observer
// a přednačíst miniatury okna — jinak by přišel prázdný pás.
function onSliderInput(e) {
  const v = Math.round(Number(e.target.value));
  pageSlider.value = v;
  if (thumbDebounce) clearTimeout(thumbDebounce);
  thumbDebounce = setTimeout(() => {
    thumbDebounce = null;
    for (let i = Math.max(0, v - 3); i <= Math.min(visiblePages.value.length - 1, v + 3); i++) {
      ensureThumb(visiblePages.value[i]);
    }
    nextTick(() => {
      const strip = thumbStripEl.value;
      if (strip) { scrollThumbIntoView(v); setupThumbObserver(strip); }
    });
  }, 90);
}
// Puštění slideru → NIKAM neskočit; skok jen kliknutím na miniaturu nebo stránku.
// (slidování jen zvýrazní náhled přes pageSlider)
// Posunout pás miniatur tak, aby byla aktuální miniatura na očích.
// Pás je virtuální → prvek se hledá podle data-idx, ne podle pořadí v DOM.
function scrollThumbIntoView(idx) {
  const strip = thumbStripEl.value;
  if (!strip) return;
  const item = strip.querySelector(`[data-idx="${idx}"]`);
  if (item) item.scrollIntoView({ inline: 'center', block: 'nearest' });
}
// Zajistit miniaturu stránky (render do malého canvasu → dataURL).
// Fronta s omezením souběžnosti — při rychlém tažení sliderem se nespustí
// stovky renderů najednou (to dřív zahltilo paměť a shodilo appku).
function ensureThumb(i) {
  if (i == null || i < 0 || i >= rawPageCount.value) return;
  if (hiddenPages.value.includes(i)) return;   // odebraná stránka miniaturu nemá
  if (thumbs.has(i)) return;
  if (thumbPromises.has(i)) return;
  if (thumbQueue.includes(i)) return;
  thumbQueue.push(i);
  pumpThumbQueue();
}

function pumpThumbQueue() {
  while (thumbActive < THUMB_MAX_CONCURRENT && thumbQueue.length > 0) {
    const i = thumbQueue.shift();
    thumbActive++;
    const p = renderThumb(i).finally(() => {
      thumbActive--;
      thumbPromises.delete(i);
      pumpThumbQueue();
    });
    thumbPromises.set(i, p);
  }
}

async function renderThumb(i) {
  const c = document.createElement('canvas');
  // Miniatura ~ 120px na šířku
  const dim = await getPageWidthHeight(song, i + 1);
  const ar = dim.width / dim.height;
  const w = 120;
  const h = w / ar;
  await renderPage(song, i + 1, c, h);
  thumbs.set(i, c.toDataURL('image/jpeg', 0.7));
  // Uvolnit bitmapu miniaturního canvasu hned (drží se jen dataURL) a dát vědět
  // pásu, ať překreslí jen okno — ne celý dokument.
  c.width = 0; c.height = 0;
  thumbTick.value++;
  pruneThumbs(i);
}
// Miniatury držíme jen v okně kolem aktuální stránky — u velkých skladbách by
// dataURL za všechny stránky zbytečně bobtnaly (a každá nová miniatura by
// rozhýbala celý pás).
const THUMB_KEEP = 60;
function pruneThumbs(center) {
  if (thumbs.size <= THUMB_KEEP) return;
  const keep = new Set();
  for (let d = -THUMB_KEEP / 2; d <= THUMB_KEEP / 2; d++) {
    const p = center + d;
    if (p >= 0 && p < rawPageCount.value) keep.add(p);
  }
  for (const k of [...thumbs.keys()]) if (!keep.has(k)) thumbs.delete(k);
}

// Přepnutí na jinou skladbu ve skupině (setlist)
// toEnd = true → skočit na POSLEDNÍ stránku (při zpětném listování), jinak na první
async function switchSong(idx, toEnd) {
  const s = groupSongs.value[idx];
  if (!s) return;
  endEdit(); // výběr prvku patří předchozí skladbě → zrušit
  // Okamžitě uložit anotace aktuální skladby (jinak by se debounce odpálil až po přepnutí
  // a uložil by B-čkové items pod B-čkový song.id → A-čková anotace by se ztratila)
  await flushAnnotations();
  // načíst novou skladbu
  song.id = s.id; song.data = s.data; song.name = s.name; song.fileName = s.fileName;
  resetBarScan();   // index taktů z PDF patří k předchozí skladbě
  loadBarNextForSong();   // každá skladba začíná svým číslem taktu
  groupIndex.value = idx;
  // Uložená zobrazení nové skladby (per-stránková i globální) — vycentruje,
  // nastaví zoom, posun i rotaci
  pageViews.clear();
  const pvsNew = await dbGetAllPageViews(s.id);
  for (const pv of pvsNew) if (pv && pv.page != null) pageViews.set(pv.page, pv);
  await applySongView();
  // vyčistit cache a anotace
  resetPageCache();
  thumbs.clear(); thumbPromises.clear(); sliderOpen.value = false; disconnectThumbObserver();
  if (thumbDebounce) { clearTimeout(thumbDebounce); thumbDebounce = null; }
  thumbQueue = [];
  loading.value = true; // loading overlay při přechodu mezi skladbami
  const saved = await dbGetAnnotations(s.id);
  annotations.value.items = (saved && Array.isArray(saved.items)) ? saved.items : [];
  mkOrder.value = (saved && Array.isArray(saved.mkOrder)) ? saved.mkOrder : null;
  mkVisible.value = !!(saved && saved.mkVisible);
  if (saved && Number.isFinite(saved.mkSize)) mkSize.value = saved.mkSize;
  else syncMkSizeFromItems();
  // Nová skladba = nové záložky → otevřená skupina v liště se řídí aktuální
  // stránkou, ne ručním zavřením z předchozí skladby.
  resetStripGroupPick();
  annotRefOnLoad = (saved && saved.ref) ? saved.ref : null;
  jumpsRebased = false;
  // Staré noty (směr nožičky v klíči) → nový zápis se `flipY` (viz normalizeNoteFlips)
  const norm2 = normalizeNoteFlips();
  // Staré jemné barvy → nová výrazná paleta i při přechodu mezi skladbami
  const upg2 = upgradeAnnotationColors();
  if (norm2 || upg2) {
    await dbSaveAnnotations(annotationsForDb(annotations.value.items));
  }
  rawPageCount.value = await getPageCount(song);
  await loadHiddenPages();
  recomputePageOrder();
  currentPage.value = toEnd ? visiblePages.value[visiblePages.value.length - 1] : (visiblePages.value[0] ?? 0);
  // Aplikovat zobrazení až TEĎ, kdy je známá cílová stránka (applySongView výše
  // pracuje s currentPage, který se nastavuje až tady — jinak by se vzalo
  // nastavení předchozí stránky).
  await applyPageView();
  updatePageViewFlag();
  await renderCurrent();
  await rebaseAnnotationRef();
  loading.value = false;
}

// Plynulý přechod: na poslední ZOBRAZENÉ stránce dopředu → další skladba, na první dozadu → předchozí.
// Když mají noty záložky, jde se mezi ČÁSTMI v pořadí záložek (viz bmNextSection) —
// velký sešit složený z více skladeb se tak dá na koncertě projít v jiném pořadí,
// než v jakém jdou stránky za sebou.
async function nextPage() {
  const vi = visibleIndex.value;
  const jump = bmNextSectionTarget(vi);
  if (jump === BM_NAV_STOP) return;          // konec programu → dál se nechodí
  if (jump != null) {
    await gotoPage(jump);
    return;
  }
  const vi2 = visibleIndex.value;
  if (vi2 < visiblePages.value.length - 1) {
    await gotoPage(visiblePages.value[vi2 + 1]);
  } else if (group.value && groupIndex.value < groupSongs.value.length - 1) {
    await switchSong(groupIndex.value + 1);
  }
}
// Tlačítka listování v anotačním režimu: aktivní jen když existuje
// předchozí/další stránka (nebo skladba ve skupině).
const canPrevPage = computed(() => {
  const t = bmPrevSectionTarget(visibleIndex.value);
  if (t === BM_NAV_STOP) return false;
  if (t != null) return true;
  return visibleIndex.value > 0 || !!(group.value && groupIndex.value > 0);
});
const canNextPage = computed(() => {
  const t = bmNextSectionTarget(visibleIndex.value);
  if (t === BM_NAV_STOP) return false;
  if (t != null) return true;
  return visibleIndex.value < visiblePages.value.length - 1 ||
    !!(group.value && groupIndex.value < groupSongs.value.length - 1);
});

async function prevPage() {
  const vi = visibleIndex.value;
  const jump = bmPrevSectionTarget(vi);
  if (jump === BM_NAV_STOP) return;          // začátek programu → dál se nechodí
  if (jump != null) {
    await gotoPage(jump);
    return;
  }
  const vi2 = visibleIndex.value;
  if (vi2 > 0) {
    await gotoPage(visiblePages.value[vi2 - 1]);
  } else if (group.value && groupIndex.value > 0) {
    await switchSong(groupIndex.value - 1, true); // zpět → konec předchozí skladby
  }
}

// Přímé přepnutí na předchozí/další skladbu (tlačítka) — vždy na první stránku skladby
async function prevSong() {
  if (group.value && groupIndex.value > 0) await switchSong(groupIndex.value - 1);
}
async function nextSong() {
  if (group.value && groupIndex.value < groupSongs.value.length - 1) await switchSong(groupIndex.value + 1);
}

// --- Swipe / tap / pinch / pan pro přepínání stránek, zoom a posun ---
let _touchStart = null;
let _pinch = null;      // stav DVOUPRSTÉHO gesta (zoom + posun): { lastD, lastM }
let _rot3 = null;       // stav TŘÍPRSTÉHO gesta (rotace): { angle0, rot0 }
let _rotGesture = null; // { rot0 } — přežije dílčí touchend, aby se po puštění
                        // posledního prstu poznalo, že šlo o rotaci (a otevřelo
                        // se okno preferencí zobrazení; viz onTouchEnd)
// GESTA PODLE POČTU PRSTŮ (Jan, Sep 2026) — nahrazuje poměrové rozhodování:
//   2 prsty = zoom + posun   (dělá se pořád, žádné rozhodování podle pohybu)
//   3 prsty = rotace         (jen rotace; měřítko ani posun se nehýbou — rigidní)
// Režim se ale PŘEPÍNÁ podle AKTUÁLNÍHO počtu dotyků, ne jen při začátku gesta —
// jinak každý dotek navíc (opřená dlaň, kloub) gesto natrvalo vypne a zoom
// přestane reagovat, přestože prsty dál táhnou. Viz probe-pinch-robustness.py.
function _mid3(t) {
  return {
    x: (t[0].clientX + t[1].clientX + t[2].clientX) / 3,
    y: (t[0].clientY + t[1].clientY + t[2].clientY) / 3,
  };
}
// Úhel tří prstů: průměr úhlů dvojic (0-1) a (1-2) — stabilnější než jedna dvojice.
function _angle3(t) {
  const a = angleOf(t[0], t[1]);
  const b = angleOf(t[1], t[2]);
  let d = a - b;
  if (d > 180) d -= 360;
  if (d < -180) d += 360;
  return b + d / 2;
}
// Rozptyl tří prstů (průměrná vzdálenost od těžiště) — z něj měřítko rotace.
function _spread3(t) {
  const m = _mid3(t);
  return (Math.hypot(t[0].clientX - m.x, t[0].clientY - m.y)
        + Math.hypot(t[1].clientX - m.x, t[1].clientY - m.y)
        + Math.hypot(t[2].clientX - m.x, t[2].clientY - m.y)) / 3;
}
// Dva prsty: ZOOM + POSUN (rotace je na třech prstech, prahy ani poměrové
// rozhodování neexistují — počet dotyků je jednoznačný). Tenhle komentář
// nahrazuje starý popis poměrového modelu, který je zrušený:
//   * mrtvý úsek na začátku gesta (prahy 8° / 20 % → 6 snímků bez pohybu)
//   * „cuknutí“ po puštění prstu (liveFit se počítal z úhlu a byl zpožděný rampou)
// Obojí dnes řeší rigidní rotace: rotace nemění měřítko ani posun, takže
// falešné rozhodnutí režimu neublíží (uživatel jen o pár stupňů pootočí).
// Pero právě kreslí / kreslilo = stránku NELISTOVAT (Jan: „anotace se dělají perem“).
// _lastPenAt drží čas posledního tahu perem — chrání i proti zpožděnému touchendu,
// který na reálném tabletu dorazí až po uvolnění pera.
let _lastPenAt = 0;
let _lastTouchStrokeAt = 0;   // prst kreslil na anotační vrstvě → teprve pak smí listovat
let _palmUntil = 0;           // do kdy se nesmí listovat kvůli opřené dlani
const PEN_GUARD_MS = 800;
// Kratší okno pro MRTVÝ TAH: uživatel začal nový tah → ten starý, který nikdy
// nedostal pointerup, je mrtvý už po ~250 ms. Pero, které PRÁVĚ kreslí, píše
// průběžné `pointermove`, takže se tím neuvolní (ověřeno sondou).
const STALE_POINTER_MS = 250;
function blockedNav() {
  _staleGuard();   // mrtvý tah (nedoručený pointerup) nesmí blokovat listování navěky
  if (_activePointerId !== null) return true;
  if (Date.now() - _lastPenAt < PEN_GUARD_MS) return true;
  if (Date.now() - _lastTouchStrokeAt < PEN_GUARD_MS) return true;
  return false;
}
function markPen() { _lastPenAt = Date.now(); }
// Dva prsty (zoom/posun) a tři prsty (rotace) jsou dva režimy JEDNOHO gesta.
// Režim se určuje z AKTUÁLNÍCH dotyků a přepíná se za pochodu — ale OPŘENÁ DLAŇ
// se do počtu nepočítá. Kdyby se počítala, dlaň ležící vedle dvou prstů by
// gesto překlopila do rotace: zoom by přestal hýbat a stránka by se pootočila
// (přesně Janovo „chvíli zoomuje, pak najednou ne“).
function fingersNow(touches) {
  if (!touches) return [];
  return [...touches].filter((t) => !isPalmTouch(t));
}
function onTouchStart(e) {
  // V anotačním režimu se listovat SMÍ, ale JEN prstem na kraji displeje.
  // Rozlišení je na úrovni pointerType (viz onLayerDown), tady rozhoduje jen
  // to, že pero zrovna kreslí nebo kreslilo → dotyk patří opřené ruce.
  if (blockedNav()) { _touchStart = null; _pinch = null; _rot3 = null; return; }
  // Dotyk v notách ozbrojí okno, ve kterém se spolkne náhodné gesto zpět
  // (swipe od okraje displeje) — viz backGuard().
  armBackGuard();
  // Tah na spodní liště (záložky/značky, horizontální scroll) nekreslí jako swipe stránky
  if (e.target && e.target.closest && e.target.closest('.bottom-strip')) return;
  const fs = fingersNow(e.touches);
  const n = fs.length;
  // ---------------------------------------------------------------
  // ZMĚNA POČTU DOTYKŮ BĚHEM GESTA (Jan, Sep 2026)
  // Dřív se stav gesta nastavoval JEN při touchstartu s přesně 2 (nebo 3)
  // dotyky a při jiném počtu se jen zrušil. Na reálném tabletu je ale
  // touchstart častý — opřená dlaň, kloub, druhá ruka, překlepnutí firmwaru —
  // a každý takový dotyk gesto trvale vypnul: zoom se přestal hýbat, i když
  // prsty dál táhly, a uživatel to vidí jako „prsty ztratily kontakt“.
  // Naměřeno (probe-pinch-robustness.py, 800×1280): zoom po takovém dotyku
  // neudělal +0,000 až do konce gesta.
  // Teď se režim jen PŘEPNE podle aktuálního počtu PRSTŮ a stav se vždy znovu
  // založí z AKTUÁLNÍ geometrie, takže gesto navazuje tam, kde papír je.
  // ---------------------------------------------------------------
  if (n >= 3) {
    // TŘI prsty = ROTACE (rigidní — měřítko ani posun se nehýbou).
    // Gesto ZAPNE rotační režim samo (Jan) — mřížka se tak ukáže i tomu, kdo
    // si rotaci vyvolal gestem, ne tlačítkem.
    autoOpenRotMode();
    if (!_rot3) _rot3 = { angle0: _angle3(fs), rot0: rot.value };
    _pinch = null;
    _touchStart = null;
    return;
  }
  if (n === 2) {
    // DVA prsty = ZOOM + POSUN. `lastD`/`lastM` jsou klíčové pro plynulost:
    // kotva se obnoví na AKTUÁLNÍ vzdálenost a střed, takže právě proběhlá
    // změna geometrie (přidání/odebrání dotyku) neudělá zoom skok.
    autoOpenZoomMode();   // gesto dvěma prsty = režim zvětšení a posunu
    const d = dist(fs[0], fs[1]);
    const m = mid(fs[0], fs[1]);
    _pinch = { lastD: d, lastM: m, lastAt: Date.now() };
    _rot3 = null;
    _touchStart = null;
    return;
  }
  if (n === 1) {
    const t = fs[0];
    // Ukládáme i CÍL dotyku — při uvolnění se podle něj pozná, že klepnutí
    // patřilo ovládacímu prvku (anotační panel je v okrajové zóně) a nemá listovat.
    _touchStart = {
      x: t.clientX, y: t.clientY, t: Date.now(), target: e.target,
      palm: false,
      edge: inEdgeZone(t.clientX), // začátek tahu v okrajovém pruhu
    };
  }
  if (n === 0) {
    // Zbyly jen DOTYKY S POLOMĚREM DLANĚ → tohle gesto nesmí dělat nic:
    // ani zoom, ani rotaci, a hlavně NESMÍ LISTOVAT (Jan: „ať to nepřepíná
    // třeba i opřená dlaň“). Dřív se dlaň zahazovala hned tady v touchstartu;
    // když jsem dlaň začala filtrovat z celého gesta, muselo se tohle hlídat
    // zvlášť — jinak dlaň na okraji začala listovat (naměřeno jako regrese).
    if (e.touches && e.touches.length > 0) {
      _palmUntil = Date.now() + 700;
      _touchStart = null;
    }
  }
}
function onTouchMove(e) {
  if (blockedNav()) return;   // pero kreslí → neposouvat ani zoomovat
  const fs = fingersNow(e.touches);
  const n = fs.length;
  if (n >= 3) {
    // TŘI prsty = rotace. Když se třetí PRST objevil až v průběhu gesta, začne
    // se rotace měřit od TEĎ — jinak by dlaň ležící na místě vyrobila úhel
    // z prstu, který se mezitím pohnul, a stránka by cukla.
    if (!_rot3) {
      _rot3 = { angle0: _angle3(fs), rot0: rot.value };
      _pinch = null;
      return;
    }
    // Rotace se bere od ZAČÁTKU rotační fáze (ne po krocích), jinak by se chyba
    // nasčítala a stránka by ujížděla. Rotace je RIGIDNÍ: měřítko ani posun se
    // jí nehýbou, takže papír zůstane přesně tam, kde si ho uživatel nastavil
    // (Jan: „obraz po rotaci zůstane přesně tak, jak je“).
    rot.value = normDeg(_rot3.rot0 + angleDelta(_angle3(fs), _rot3.angle0));
    // Zapamatuj začátek rotační fáze pro konec gesta (touchend chodí
    // po jednotlivých prstech a `_rot3` se při něm zahazuje).
    if (!_rotGesture) _rotGesture = { rot0: _rot3.rot0 };
    return;
  }
  if (n === 2) {
    // Když se počet PRSTŮ změnil (z 1 nebo ze 3), stav se tu ZALOŽÍ ZNOVU
    // z aktuální geometrie — gesto tím pokračuje plynule z místa, kde papír je.
    const d = dist(fs[0], fs[1]);
    const m = mid(fs[0], fs[1]);
    if (!_pinch) { _pinch = { lastD: d, lastM: m, lastAt: Date.now() }; _rot3 = null; return; }
    const g = _pinch;
    // DVA prsty = zoom + posun. Žádné rozhodování podle pohybu — zoom i posun
    // se dělají vždy, takže gesto nikdy „neujede“ do jiného režimu.
    if (d !== g.lastD) {
      zoom.value = clampZoom(zoom.value * (d / g.lastD));
      g.lastD = d;
    }
    panX.value += m.x - g.lastM.x;
    panY.value += m.y - g.lastM.y;
    g.lastM = m;
    g.lastAt = Date.now();
    return;
  }
  if (n === 1 && (_pinch === null) && (_rot3 === null)) return;
  // Zbyl jediný PRST. Gesto tím končí (posun jedním prstem záměrně NEEXISTUJE:
  // pere se s okrajovým swipem na listování a s klepnutím na střed, které
  // přepíná ovládání). Důležité ale je, že se stav UKLIDÍ — dřív zůstal viset
  // a další dva prsty se do mrtvého stavu jen „přilepily“, takže zoom nereagoval.
  // Nic se s papírem neděje; jakmile uživatel přiloží dva prsty, touchmove stav
  // znovu zakotví z aktuální geometrie a zoom plynule pokračuje.
  _pinch = null;
  _rot3 = null;
}
// Klepnutí v anotačním režimu patří nástrojům, NIKDY listování — kromě okrajových
// zón, kde listovat chceme.
// Proč: okrajová klepnutí se dřív vyhodnocovala i nad anotačním panelem, který
// sedí v LEVÉ části displeje a je široký (min-width 220 px) → klepnutí na
// tlačítko nástroje (např. tužka) přepnulo i stránku. Proto se ověřuje CÍL
// dotyku: cokoli uvnitř panelu/lišty/tlačítka se nepočítá jako listování.
function isControlTarget(el) {
  if (!el || !el.closest) return false;
  return !!el.closest(
    'button, input, textarea, select, a, label,' +
    '.annot-panel, .barnum-panel, .top-bar, .zoom-panel, .jump-panel, .edit-bar, .slider-panel,' +
    '.bookmark-strip, .jump-strip, .jump-on-page, .page-go, .text-input-card,' +
    '.wedge-hint, .viewer-loading, .jp-place-hint'
  );
}
// Šířka okrajové zóny pro listování — JEN úzký pruh u okraje displeje.
// Jan: „stránky se přepínají jen prstem, a to jen na krajích displeje.“
// Historie zmenšování (vždy −10 px na tabletu, na mobilu se musel hýbat i podíl,
// jinak by se krok na malém displeji vůbec neprojevil):
//   * 1. kolo: strop 90 → 80 px, podíl 20 % → 15 %  (tablet 80, mobil 58,5)
//   * 2. kolo (nyní, Jan: „ještě o dalších 10 px užší“): strop 80 → 70 px,
//     podíl 15 % → 10 %. Naměřeno: tablet 800 px → 70 px (přesně −10),
//     mobil 390 px → 48 px (bylo 58,5; 10 % z 390 = 39 px, takže se uplatní
//     podlaha EDGE_MIN_PX). Podlaha 48 px zůstává, aby pruh na malém displeji
//     nezmizel úplně.
const EDGE_MAX_PX = 70;   // strop na tabletu
const EDGE_SHARE = 0.10;  // podíl šířky okna
const EDGE_MIN_PX = 48;   // podlaha na malém displeji
function edgeWidth() {
  const el = viewerEl.value;
  if (!el) return EDGE_MAX_PX;
  return Math.max(EDGE_MIN_PX, Math.min(el.clientWidth * EDGE_SHARE, EDGE_MAX_PX));
}
// Okrajová zóna pro ROZHODNUTÍ o listování. Vykreslený pruh (--edge-w) ukazuje
// přesně tuhle šířku, takže co uživatel vidí, je to, kde se listuje.
function inEdgeZone(clientX) {
  const el = viewerEl.value;
  if (!el) return false;
  const r = el.getBoundingClientRect();
  const localX = clientX - r.left;
  return localX < edgeWidth() || localX > r.width - edgeWidth();
}
// Šířka okrajové zóny jako reaktivní hodnota pro vizuál (--edge-w). Musí být
// přesně stejná, jako počítá edgeWidth() — jinak by pruh ukazoval jinou hranu,
// než kde listování opravdu funguje. Zvlášť důležité teď, když je pruh vidět.
// POZOR: čtení `el.clientWidth` NENÍ reaktivní — computed by se vyhodnotil
// jednou a svoje číslo by si držel i po změně velikosti okna (naměřeno: při
// zúžení okna na 390 px zůstal --edge-w na 80 px, zatímco edgeWidth() už
// počítala 58,5 px → vizuál LHAL o 20 px a klepnutí uvnitř pruhu nelistovalo).
// Šířku proto držíme v `viewerW` a aktualizujeme ji při každé změně rozměru.
const viewerW = ref(0);
const edgeW = computed(() => {
  const w = viewerW.value;
  if (!w) return EDGE_MAX_PX;
  return Math.max(EDGE_MIN_PX, Math.min(w * EDGE_SHARE, EDGE_MAX_PX));
});
// Opřená dlaň: dotyk má násobně větší poloměr kontaktu než prst. Takový dotyk
// nikdy nelistuje (Jan: „ať to nepřepíná třeba i opřená dlaň“).
// Prst se hlásí asi 25–35 px, dlaň 60+ px → práh 50 px.
// POZOR: dlaň se musí vyfiltrovat z CELÉHO gesta, ne jen z listování — když se
// počítá jako „třetí prst“, překlopí dvouprstý zoom do rotačního režimu a
// uživatel vidí, že „zoom přestal reagovat a stránka se místo toho pootočila“.
// Naměřeno (probe-pinch-robustness.py): dlaň (r=70) ležící vedle pinche otočila
// stránku o 7,6° a zoom se nehnul o 0,000.
function isPalmTouch(t) {
  const rx = t.radiusX || 0;
  const ry = t.radiusY || 0;
  return Math.max(rx, ry) > 50;
}
function annotEdgeTap(x, y, target) {
  // V anotačním režimu se okrajovým klepnutím NElístuje — kraj patří psaní
  // poznámek. Listuje se dvěma tlačítky (annot-nav).
  if (annotMode.value) return;
  // Klepnutí na ovládací prvek (tlačítko nástroje, panel, lišta) NElístuje
  if (isControlTarget(target)) return;
  if (blockedNav()) return;
  const el = viewerEl.value;
  if (!el) return;
  const r = el.getBoundingClientRect();
  // Vertikálně vynecháme pruh horní lišty (patří ovládání)
  const inTop = y < (r.top + (topBarH.value || 0) + 8);
  if (inTop) return;
  const localX = x - r.left;
  if (localX < edgeWidth()) prevPage();
  else if (localX > r.width - edgeWidth()) nextPage();
}

function onTouchEnd(e) {
  // Vybírání místa pro ZNAČKU prstem: ťuknutí prstem na plátně normálně
  // znamená listování (a v anotaci se prstem nekreslí), takže tady se dotyk
  // použije jako VOLBA MÍSTA a stránka se neotočí (Jan: „budeme to dělat
  // ručně“ — ťukne prstem na značku a opíše ji).
  if (mkPickMode.value && e.changedTouches && e.changedTouches.length) {
    const t = e.changedTouches[0];
    if (!isPalmTouch(t)) {
      pickMarkAt(toLayerCoords({ clientX: t.clientX, clientY: t.clientY }));
      return;
    }
  }
  // Gesto se ukončuje, když nezůstane žádný PRST (dlaň se nepočítá). Při
  // PŘECHODNÉM úbytku (jeden ze dvou/tří prstů se zvedl) se stav NERUŠÍ —
  // jinak by pokračující pinch po znovupřiložení prstu neměl na co navázat
  // a zoom by přestal hýbat.
  const fs = fingersNow(e.touches);
  const left = fs.length;
  // Dlaň se musí poznat i na KONCI dotyku: prohlížeč po dotyku vygeneruje
  // kompatibilitní `click`, a ten nese poloměr jen tady. Bez tohohle by dlaň
  // položená na okraji displeje stránku přepnula (naměřeno jako regrese).
  if (e.changedTouches && [...e.changedTouches].some(isPalmTouch)) {
    _palmUntil = Date.now() + 700;
    _pinch = null; _rot3 = null; _touchStart = null;
    return;
  }
  const g = _pinch;
  const r3 = _rot3;
  // Rotace se pozná i tehdy, když prohlížeč posílá touchend PO JEDNOTLIVÝCH
  // PRSTECH (naměřeno v Chrome: 3 prsty → touchend s left=2, pak left=1):
  // při prvním touchendu se `_rot3` zahodí a původní kód tak o rotaci na konci
  // nevěděl. `_rotGesture` proto drží začátek otočení až do posledního prstu.
  const rotG = _rotGesture;
  if (left > 0) {
    if (left >= 3) { _pinch = null; }
    else if (left === 2) { _rot3 = null; _pinch = null; }   // re-anchoring až v touchmove
    else { _pinch = null; _rot3 = null; }
    return;
  }
  _pinch = null;
  _rot3 = null;
  _rotGesture = null;
  // Tříprstové gesto = rotace: po puštění jen dorovnat cache (během tahu se
  // nevykresluje nic — rotuje se pouze CSS). Zoom ani posun se nedotýkají.
  // Když se stránka opravdu pootočila, otevře se hned okno PREFERENCÍ ZOBRAZENÍ
  // (ukládání pozice/otočení stránky) — Jan, Dec 2026: „Když rotuji stránku
  // pomocí gesta tří prstů, tak by se mělo automaticky zobrazit okno pro
  // ukládání preferencí pozice. Takhle musím rotovat, ručně otevřít okno pro
  // preference a uložit to.“
  if (r3 || rotG) {
    refreshAfterRotation(true);
    // Ukládací ikony jsou nově PŘÍMO v panelu rotace (viz template), takže se
    // žádné druhé okno neotvírá. Jen se poznamená konec gesta, aby případný
    // kompatibilitní `click` hned nelistoval / nezavíral panely.
    _rotEndedAt = Date.now();
    return;
  }
  // Dvouprstové gesto: po zoomu/posunu není co dorovnávat, ale cache se dorovná
  // stejnou cestou (drží rozměry canvasu v souladu s oknem).
  if (g) { refreshAfterRotation(true); return; }
  const t = e.changedTouches && e.changedTouches[0];
  const st = _touchStart;
  _touchStart = null;
  // Pero právě kreslí / během tohoto dotyku kreslilo → dotyk patřil opřené ruce
  if (_activePointerId !== null || _penDrewDuringTouch) { _penDrewDuringTouch = false; return; }
  if (!st || !t) return;
  // Opřená dlaň (na začátku i na konci dotyku) NIKDY nelistuje.
  // Dlaň ale nesmí listovat ani přes kompatibilitní `click`, který prohlížeč
  // po dotyku vygeneruje — tam poloměr dotyku k dispozici není, takže si
  // dlaň poznamenáme stranou a onTap se podle toho zahodí.
  if (st.palm || isPalmTouch(t)) { _palmUntil = Date.now() + 700; return; }
  const dx = t.clientX - st.x;
  const dy = t.clientY - st.y;
  const dt = Date.now() - st.t;
  const tapped = Math.abs(dx) < 20 && Math.abs(dy) < 20 && dt < 400;
  const wasAnnot = annotMode.value;
  if (tapped) {
    // V anotaci klepnutí na noty NElístuje. Listuje jen klepnutí, které
    // ZAČALO i SKONČILO v okrajovém pruhu (prst se nepřesunul z kraje doprostřed)
    // a netrefilo ovládací prvek (anotační panel sedí v levém kraji).
    if (wasAnnot && st.edge && inEdgeZone(t.clientX)) {
      annotEdgeTap(t.clientX, t.clientY, st.target);
    } else if (!wasAnnot && !isControlTarget(st.target)) {
      // Ťuknutí prstem na stránku v režimu čtení = režimy gesta (zoom/rotace)
      // končí. Dělá se i tady, ne jen v onTap: na reálném tabletu nemusí
      // kompatibilitní `click` po každém dotyku dorazit (např. hned po
      // tříprstém gestu ho prohlížeč nevygeneruje), takže spoléhat jen na
      // onTap by nechalo mřížku viset na obrazovce.
      closeGesturePanels();
    }
    return; // v režimu čtení tap dál řeší onTap (listování v okrajové zóně)
  }
  // Swipe prstem listuje JEN když začal v okrajovém pruhu (Jan: „jen na krajích displeje“)
  // POZOR: Jan swipe pro listování ZÁMĚRNĚ NECHCE — listuje se jen klepnutím
  // na okraj. Tenhle kus je tu historicky; nesmí ale dělat nic jiného než
  // přesun o stránku, aby se po dotyku na okraj nechovalo nic neočekávaně.
  // V ANOTACI se nelistuje vůbec — kraj patří psaní (listuje se tlačítky).
  // A NESMÍ listovat ani při tažení obdélníku (tlačítko skoku / zvýrazňovač):
  // tah začínající u okraje by jinak místo obdélníku otočil stránku.
  const rectSelecting = jumpPlaceMode.value || jumpTargetMode.value || mkPickMode.value
    || _jumpDrag || _hlDrag;
  if (!wasAnnot && !rectSelecting && st.edge && Math.abs(dx) > Math.abs(dy) && Math.abs(dx) > 50) {
    if (dx < 0) nextPage(); // swipe vlevo → další stránka/nota
    else prevPage();        // swipe vpravo → předchozí stránka/nota
  }
}
function dist(a, b) {
  return Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
}

// touchcancel = prohlížeč/OS gesto ukončil (na tabletu typicky proto, že si
// systém převzal dotyky — třemi prsty dělá PrintScreen). Dřív appka tenhle
// signál VŮBEC neposlouchala: stav gesta zůstal viset, takže následné dva
// prsty se do starého (mrtvého) stavu jen „přilepily“ a zoom nereagoval.
// Teď se vše uklidí, takže následné dva prsty se chytí čistého stavu.
function onTouchCancel(e) {
  const fs = fingersNow(e && e.touches);
  // Zůstaly-li PRSTY (typicky: OS si vzal tři prsty, dva zůstaly), gesto
  // nekončí — jen se překlopí režim a stav se znovu založí z aktuální
  // geometrie. Kdyby se tu všechno zahodilo, dva zbylé prsty by dál táhly
  // a papír by nereagoval (přesně „prsty ztratily kontakt“).
  if (fs.length > 0) {
    _pinch = null;
    _rot3 = null;
    return;
  }
  _pinch = null;
  _rot3 = null;
  _touchStart = null;
  refreshAfterRotation(true);
}
function mid(a, b) {
  return { x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2 };
}
// Úhel spojnice dvou prstů (stupně, 0 = vodorovně doprava). Slouží k otáčení
// stránky dvěma prsty — měří se ZMĚNA úhlu proti začátku gesta.
function angleOf(a, b) {
  return Math.atan2(b.clientY - a.clientY, b.clientX - a.clientX) * 180 / Math.PI;
}
// Nejkratší rozdíl dvou úhlů v rozsahu (-180, 180] — aby přechod přes 180°
// (nebo 0°) neudělal skok o 350°.
function angleDelta(now, start) {
  let d = (now - start) % 360;
  if (d > 180) d -= 360;
  if (d <= -180) d += 360;
  return d;
}
function normDeg(v) {
  return ((v % 360) + 360) % 360;
}

// Klepnutí jedním prstem na stránku ZAVŘE režimy, které otevřelo gesto
// (Jan, Oct 2026): „Když po těchto úpravách uživatel jedním prstem ťukne na
// stránku, tak by se tyto módy měly všechny zavřít.“
// Proč zvlášť funkce: zavírá se z VÍCE cest (klepnutí myší/prstem přes onTap,
// tap prstem přes touch cestu) a každá z nich musí uklidit stejně.
function closeGesturePanels() {
  zoomPanelOpen.value = false;
  rotPanelOpen.value = false;
  prefsPanelOpen.value = false;
  sharePanelOpen.value = false;
}
// Konec rotačního gesta jen ztlumí kompatibilitní `click`, který prohlížeč po
// dotyku může vyhodit (jinak by hned zase zavřel panely nebo otočil stránku).
// Ukládací ikony jsou v panelu rotace samotném, žádné druhé okno se neotevírá.
let _rotEndedAt = 0;

// Tap: okraje → listování (jen mimo anotaci, tlačítka, lištu a formuláře).
// Pero klepnutím NElístuje — listuje se jen prstem (Jan: „anotace se dělají perem,
// stránky se přepínají jen prstem“), a navíc jen v úzkém pruhu u okraje.
function onTap(e) {
  if (annotMode.value) return;
  if (jumpPlaceMode.value) return;   // probíhá umisťování — klepnutí patří vrstvě
  if (jumpTargetMode.value) return;  // probíhá označování cíle — klepnutí patří vrstvě
  if (mkPickMode.value) return;      // vybírá se místo značky — klepnutí patří vrstvě
  if (e.pointerType === 'pen') return;   // pero nikdy nelistuje
  if (blockedNav()) return;              // právě kreslilo pero → spíš dlaň než prst
  if (Date.now() < _palmUntil) return;   // opřená dlaň — její dotyk právě skončil
  // Ťuknutí, kterým se právě vybíralo místo ZNAČKY, nesmí listovat (Jan,
  // Dec 2026: „Když vložím značku tam, kde je oblast pro otáčení stránek,
  // značka se vloží, ale stránka se bohužel otočí taky.“). Prohlížeč po dotyku
  // vyhodí kompatibilitní `click`, který dorazí AŽ po tom, co pickMarkAt()
  // shodí mkPickMode — bez téhle pojistky projde do okrajového listování.
  if (Date.now() - _mkPickedAt < 600) return;
  // Stejná pojistka po rotačním gestu: click by hned zase zavřel panely,
  // které se po otočení otevřely (okno preferencí zobrazení).
  if (Date.now() - _rotEndedAt < 600) return;
  // Plovoucí tlačítka, panely a vstupy necháme bez stránkování (input ve správci záložek
  // by jinak spadl do okrajové zóny a skočil na předchozí stránku).
  if (e.target.closest('button')) return;
  if (e.target.closest('input, textarea, select')) return;
  if (e.target.closest('.top-bar, .jump-panel, .slider-panel, .bookmark-strip, .page-go-backdrop')) return;
  if (e.target.closest('.zoom-panel, .annot-panel, .barnum-panel, .edit-bar, .jp-list, .page-go')) return;
  // Ťuknutí na stránku (mimo lištu i panely) = režimy gesta končí. Dělá se to
  // PŘED listováním, aby se panel zavřel i při klepnutí v okrajové zóně.
  // Když tap jen zavírá otevřený panel, lišta se NEsundává (jinak by uživatel
  // při zavírání panelu přišel i o lištu, ze které ho otevřel).
  //
  // ⚠️ OKRAJ LISTUJE VŽDY — i s otevřeným oknem Skoků / Záložek / Značek
  // (Jan, 18. 11. 2026: „Listování stránek když je zapnuté okno pro vytváření
  // skoků nefunguje.“). Dřív se okrajová zóna vyhodnocovala AŽ za
  // `if (hadPanel) return;`, takže s otevřeným panelem ťuknutí na okraj
  // neskončilo jen bez listování — neudělalo vůbec nic. Okno skoku se ale bez
  // listování použít nedá: Start i Konec jsou na různých stránkách a cíl se
  // označuje na cílové stránce. Panel je odtahovací (⠿), takže okraji nestojí v cestě.
  const el = viewerEl.value;
  if (!el) return;
  const localX = e.clientX - el.getBoundingClientRect().left;
  const edge = edgeWidth();
  if (localX < edge) { prevPage(); return; }
  if (localX > el.clientWidth - edge) { nextPage(); return; }
  const hadPanel = zoomPanelOpen.value || rotPanelOpen.value || prefsPanelOpen.value
    || pagesPanelOpen.value || sliderOpen.value || jumpMode.value || bookmarkMode.value
    || mkPanelOpen.value || sharePanelOpen.value;
  closeGesturePanels();
  if (hadPanel) return;
  toggleTopBar();
}

// Schování/ukázání horní lišty. Noty se při schované liště roztáhnou do
// uvolněného pruhu, proto se po přepnutí znovu spočítá fit a překreslí stránka.
let _mkPickedAt = 0;   // kdy naposledy uživatel ťukl na místo značky
function toggleTopBar() {
  // Ťuknutí, kterým uživatel vybíral místo pro ZNAČKU, nesmí zároveň
  // schovat/ukázat lištu (a tím zavřít panel Značek) — dotyk dorazí i sem.
  if (Date.now() - _mkPickedAt < 600) return;
  if (annotMode.value || jumpPlaceMode.value || jumpTargetMode.value || mkPickMode.value) return;   // v anotaci se kreslí
  barHidden.value = !barHidden.value;
  try { localStorage.setItem('topbarHidden', barHidden.value ? '1' : '0'); } catch (e) {}
  if (barHidden.value) {
    // Panely visí na liště — se schovanou lištou by zůstaly bez kontextu.
    zoomPanelOpen.value = false; rotPanelOpen.value = false; prefsPanelOpen.value = false;
    pagesPanelOpen.value = false; pagesListOpen.value = false; sliderOpen.value = false;
    sharePanelOpen.value = false;
    jumpMode.value = false; bookmarkMode.value = false; mkPanelOpen.value = false; endEdit();
  }
  // Žádné přepočítávání fitu: lišta je overlay, stránka se nesmí pohnout.
}
function showTopBar() {
  if (!barHidden.value) return;
  barHidden.value = false;
  try { localStorage.setItem('topbarHidden', '0'); } catch (e) {}
}

// --- Animovaný režim ovládání (Jan, listopad 2026) ---------------------------
// Volba se nastavuje v knihovně (ozubené kolo) a drží se ve stejném klíči
// localStorage jako tam. Výchozí je TLAČÍTKOVÝ panel, aby se stávajícím
// uživatelům nic neměnilo pod rukama.
//
// Průběh v animovaném režimu:
//  1. podržení ✏️ → z tlačítka vyletí jeho „duch“ do LEVÉHO HORNÍHO ROHU pod
//     hlavní lištu a tam se hned rozbalí svislá lišta nástrojů (ne pod
//     tlačítkem — tam by ji zakrýval prst),
//  2. tahem svisle se vybírá nástroj (bere se jen svislá poloha prstu),
//  3. puštění nástroj vybere; pokud má nástroj volby, objeví se UPROSTŘED
//     stránky kruhový „koláč“ — jeden PRSTENEC NA KAŽDÝ PARAMETR (tužka má
//     barvu a sílu zvlášť). Uprostřed je velké tlačítko s fajfkou, které
//     palety zavře; volby se přitom uplatňují hned, takže fajfka bez výběru
//     nechá výchozí / naposledy zvolené hodnoty.
const controlMode = ref(localStorage.getItem('noty.controlMode') === 'gesture' ? 'gesture' : 'button');
const isGestureMode = computed(() => controlMode.value === 'gesture');
const annotBtnEl = ref(null);
// Poslední zvolená nota — animovaná nabídka ji předvolí i v dialogu (dřív se
// vždycky otevírala čtvrťová, takže volba z nabídky neměla efekt).
const notePresetKey = ref('ctvrt_h');

const GM_W = 58;          // šířka sloupce s kolečky
const GM_STEP = 50;       // krok mezi kolečky (46 px + 4 mezera)

const gm = reactive({
  open: false, closing: false,
  // 'tools' = lišta nástrojů (po puštění koláč voleb);
  // 'panel' = skupina nástrojů hlavní lišty (po puštění se otevře její okno).
  mode: 'tools',
  groupKey: '',
  items: [],                // položky skupiny (mode === 'panel'); nástroje řeší gmItems
  colX: 8, colY: 60, colH: 0, active: 0,
  moved: false, startX: 0, startY: 0,
  ghost: false, ghostIco: '✏️', ghostX: 0, ghostY: 0, btnCx: 0, btnCy: 0, btnW: 48,
  fingerY: 0,            // svislá poloha prstu (pro puntík ve sloupci pod tlačítkem)
  holding: false,        // drží uživatel prst? (v režimu skupiny se bez držení jen čeká na volbu)
});
let gmTimer = null;
let gmSuppressClickUntil = 0;

// Puntík (prst) a spojka k vybranému kolečku — souřadnice v px stránky.
const gmDotY = computed(() => Math.max(gm.colY + 8, Math.min(gm.colY + gm.colH - 8, gm.fingerY)));
const gmItemCy = computed(() => gm.colY + 5 + 23 + gm.active * GM_STEP);
const gmDotX = computed(() => gm.btnCx);
const gmLinkX2 = computed(() => gm.colX + GM_W - 4);

// Kruhový výběr voleb nástroje (koláč uprostřed stránky).
const pie = reactive({
  open: false, closing: false,
  vw: 0, vh: 0, cx: 0, cy: 0,
  pies: [], links: [], hoverPie: -1, hoverIdx: -1, hubHover: false, toolKey: '', checkR: 44,
  checkInR: 33, checkW: 7.5,
  checkD: '', title: '',
});
let pieSuppressDownUntil = 0;
// Puštění prstu hned po volbě (pointerdown → pieTapSector) nesmí koláč zavřít,
// když se geometrie přestavěla a bod už nesedí na žádný koláč.
let pieSuppressUpUntil = 0;

// HLÁŠKA „VYBER MÍSTO“ — po potvrzení voleb (fajfka) appka čeká na klepnutí do
// not. Všechna okna zmizí a bez hlášky to vypadá, že se nic nestalo (Jan,
// listopad 2026). Hláška visí, dokud uživatel neklepne do not nebo nezmění
// nástroj; sahá na nástroje, které se do not VKLÁDAJÍ klepnutím.
const placeHint = ref('');
const PLACE_HINTS = {
  text: 'Klepni do not — vyber místo pro text',
  note: 'Klepni do not — vyber místo pro notu',
  dynamic: 'Klepni do not — vyber místo pro dynamiku',
  mark: 'Klepni do not — vyber místo pro značku',
};
// Hláška se ukazuje u VŠECH anotačních nástrojů — u kreslicích říká, jak
// kreslit, u vkládacích, že se čeká na místo. Jan (listopad 2026): „zpráva
// o ‚Klepni do not‘ by měla být například i u zvýrazňovače“.
function showPlaceHint() {
  const t = tool.value;
  let msg = PLACE_HINTS[t];
  if (!msg && t === 'pencil') msg = 'Kresli prstem do not';
  if (!msg && t === 'highlighter') {
    msg = hlMode.value === 'free' ? 'Přejeď prstem po notách a zvýrazni je'
      : hlMode.value === 'rect' ? 'Klepni levý a pravý okraj — obdélník se doplní'
        : 'Klepni tři body: levý spodní, levý horní, pravý';
  }
  if (!msg && t === 'eraser') msg = 'Přejeď prstem po anotaci, kterou chceš smazat';
  placeHint.value = msg || '';
}

// --- Ikony notovým fontem ----------------------------------------------------
// Notační glyfy (noty, dynamika, značky) se NESMÍ centrovat podle em-boxu:
// nota s nožičkou má otisk nahoře a ve středu kolečka pak vyčnívá a působí
// oříznutá. Každý glyf proto kreslíme do malého SVG, jehož viewBox je
// vycentrovaný na skutečný OTISK glyfu (u not z dat `box`, u ostatních
// odhadem), takže je vždycky přesně ve středu a nic nepřetéká.
function glyphBox(kind, key) {
  let box, pad;
  if (kind === 'note') {
    const it = NOTE_LOOKUP.get(noteEffKey(key, false));
    box = it ? it.box : [0, 0.34, -0.15, 0.88];
    pad = 1.12;
  } else if (kind === 'dynamic') {
    const adv = DYN_ADV[key] || 0.6;
    box = [0, adv, -0.04, 0.55];
    pad = 1.12;
  } else {
    const adv = MARK_ADV[key] || 0.35;
    box = [0, adv, -0.45, 0.55];
    pad = 1.12;
  }
  const [x0, x1, y0, y1] = box;
  const cx = (x0 + x1) / 2;
  const cy = -(y0 + y1) / 2;          // SVG má y dolů, font nahoru
  // ⚠️ `pad` musí být VĚTŠÍ než 1 — jinak viewBox seřízne okraje otisku a glyf
  // se v kolečku (i ve výseči koláče) ukáže OŘÍZNUTÝ. Mezi 0.95 a 1.0 se to
  // dělo u dynamiky: šířka „mf" (0.797 em) × 0.95 = 0.757 < otisk, takže pravá
  // hrana znaku vypadla (Jan, listopad 2026: „dynamika je na středu, ale
  // oříznutá"). 1.12 nechá okolo otisku viditelnou rezervu na tahy.
  const size = Math.max(x1 - x0, y1 - y0, 0.55) * Math.max(pad, 1.12);
  return `${(cx - size / 2).toFixed(3)} ${(cy - size / 2).toFixed(3)} ` +
         `${size.toFixed(3)} ${size.toFixed(3)}`;
}

// Nabídka nástrojů (svisle). Pořadí odpovídá anotačnímu panelu.
const gmItems = computed(() => {
  const cur = tool.value;
  return [
    { key: 'pencil',      label: 'Tužka',        icon: '✏️', sel: cur === 'pencil' },
    { key: 'highlighter', label: 'Zvýrazňovač',  icon: '🖍️', sel: cur === 'highlighter' },
    { key: 'eraser',      label: 'Guma',         icon: '🧽', sel: cur === 'eraser' },
    { key: 'text',        label: 'Text',         icon: 'T',  cls: 't', sel: cur === 'text' },
    { key: 'note',        label: 'Noty',         glyph: noteGlyph('ctvrt_h').text, vb: glyphBox('note', 'ctvrt_h'), sel: cur === 'note' },
    { key: 'dynamic',     label: 'Dynamika',     glyph: dynGlyph('mf').text, vb: glyphBox('dynamic', 'mf'), sel: cur === 'dynamic' },
    { key: 'mark',        label: 'Značky',       glyph: markGlyph('k').text, vb: glyphBox('mark', 'k'), sel: cur === 'mark' },
    { key: 'edit',        label: 'Ruka',         icon: '✋', sel: cur === 'edit' },
    { key: 'actions',     label: 'Akce',         icon: '↺', sel: false },
    // UKONČENÍ ANOTACE — viditelné tlačítko s křížkem (Jan, listopad 2026:
    // „měla by být i jiná možnost, někde nějaké tlačítko s křížkem“). Jinak se
    // režim vypínal jen ťuknutím na ✏️ a uživatel na to musel přijít.
    { key: 'exit',        label: 'Konec anotace', icon: '✕', cls: 'x', sel: false },
  ];
});

// Aktuálně zobrazená lišta: buď nástroje (s koláčem), nebo skupina hlavní lišty.
const gmList = computed(() => (gm.mode === 'panel' ? gm.items : gmItems.value));

// SKUPINY NÁSTROJŮ HLAVNÍ LIŠTY — horní lišta byla přeplněná, takže se
// příbuzné nástroje schovají do jedné svislé lišty. Po puštění prstu se
// neotevírá koláč, ale rovnou okno, které dřív dělalo kliknutí na tlačítko.
// `on` rozhoduje o zvýraznění kolečka (jeho okno/režim je zrovna otevřený).
const gmGroups = computed(() => ({
  navig: [
    { key: 'bookmark', label: 'Záložky', icon: '🔖', on: bookmarkMode.value, action: openBookmark },
    { key: 'marks', label: 'Značky', icon: 'A', cls: 't', on: mkPanelOpen.value, action: openMarks },
    { key: 'jumps', label: 'Skoky', icon: '↗', on: jumpMode.value, action: toggleJumpMode },
    { key: 'barnum', label: 'Čísla taktů', icon: '1', cls: 't', on: barnumMode.value, action: toggleBarnum },
  ],
  view: [
    { key: 'zoom', label: 'Zvětšení', icon: '⌕', on: zoomPanelOpen.value, action: toggleZoomPanel },
    { key: 'rot', label: 'Rotace', icon: '⟳', on: rotPanelOpen.value, action: toggleRotPanel },
    { key: 'center', label: 'Vycentrovat', icon: '⌖', on: prefsPanelOpen.value, action: togglePrefsPanel },
  ],
}));

function gmGroupItems(key) {
  const g = gmGroups.value[key] || [];
  // `sel` = kolečko je „vybrané“ (jeho okno je otevřené) — stejná vizuální
  // logika jako u nástrojů, jen se stav čte z `on`.
  return g.map(x => ({ ...x, sel: !!x.on }));
}

// Poslední zvolená dynamika / značka — animovaná nabídka je předvolí, takže
// koláč má hned od otevření ZVÝRAZNĚNOU vybranou výseč (a vloží se tatáž
// hodnota). Bez toho se koláč u dynamiky otevíral jako „nic nevybráno".
const lastDynKey = ref('mf');
const lastMarkKey = ref('k');

// Volby nástroje rozdělené po PARAMETRECH — každý parametr = jeden prstenec
// koláče. `kind` rozhoduje, jak se volba kreslí: color (kolečko barvy),
// text (číslo / popisek), glyph (notový glyf s vlastním viewBoxem).
// `all = true` vrací I volby, které jsou právě schované (Šířka/Styl rámu bez
// rámečku, Šířka/Výška podle způsobu zvýrazňovače). Používá se JEN pro výpočet
// velikosti koláčů: hlavní koláče se od začátku dimenzují na tu největší
// možnou sestavu, takže po volbě „Rámeček: ano“ NIC NEZMENŠÍ (Jan, listopad
// 2026: „velikost by se po změně parametru měnit neměla“).
function gmParams(key, all = false) {
  const mkGlyph = (kind, k, extra) => {
    const text = kind === 'note' ? noteGlyph(k).text : kind === 'dynamic' ? dynGlyph(k).text : markGlyph(k).text;
    return { kind: 'glyph', text, vb: glyphBox(kind, k), ...extra };
  };
  if (key === 'pencil') return [
    { key: 'color', label: 'Barva', items: PEN_COLORS.map(c => ({ key: 'pc' + c, kind: 'color', color: c, tool: 'pencil', on: tool.value === 'pencil' && annotColor.value === c })) },
    { key: 'size', label: 'Síla', items: [1, 2, 3, 5, 8, 12, 20].map(n => ({ key: 'pw' + n, kind: 'text', text: String(n), label: n + ' px', tool: 'pencil', size: n, on: tool.value === 'pencil' && annotSize.value === n })) },
  ];
  if (key === 'highlighter') {
    const params = [
      { key: 'color', label: 'Barva', items: HL_COLORS.map(c => ({ key: 'hc' + c, kind: 'color', color: c, tool: 'highlighter', on: tool.value === 'highlighter' && annotColor.value === c })) },
      { key: 'mode', label: 'Způsob', items: HL_MODE_LIST.map(m => ({ key: 'hm' + m.key, kind: 'text', text: m.label, label: m.label, tool: 'highlighter', mode: m.key, on: hlMode.value === m.key })) },
    ];
    // Volný způsob = tloušťka tahu, obdélník = výška pásu. Tyhle dvě volby
    // NEMAJÍ smysl samy o sobě — odemyká je až volba způsobu, takže patří
    // k němu jako vedlejší (minor) koláč, ne mezi rovnocenné parametry.
    if (hlMode.value === 'free' || (all && hlMode.value !== 'rect')) {
      const sizes = [2, 4, 6, 8, 12, 16, 24, Math.round(annotSize.value)];
      params.push({
        key: 'hsize', label: 'Šířka', parent: 'mode',
        items: [...new Set(sizes)].sort((a, b) => a - b).map(n => ({ key: 'hs' + n, kind: 'text', text: String(n), label: n + ' px', tool: 'highlighter', hlSize: n, on: tool.value === 'highlighter' && annotSize.value === n })),
      });
    } else if (hlMode.value === 'rect' || all) {
      const hs = [...new Set([...HL_PIE_HEIGHTS, Math.round(hlRectHeight.value)])].sort((a, b) => a - b);
      params.push({
        key: 'hheight', label: 'Výška', parent: 'mode',
        items: hs.map(n => ({ key: 'hh' + n, kind: 'text', text: String(n), label: n + ' px', tool: 'highlighter', hlHeight: n, on: tool.value === 'highlighter' && Math.round(hlRectHeight.value) === n })),
      });
    }
    return params;
  }
  if (key === 'eraser') {
    // Vybraný je ten prstenec, který je poloměrem NEJBLÍŽ zvolenému číslu
    // (v panelu jde zvolit i 7 px, což v koláči není) — jinak by po volbě
    // z panelu nebyl v koláči zvýrazněný žádný a nešlo by poznat, co platí.
    let nearest = 0;
    for (let i = 1; i < ERASER_RADII.length; i++) {
      if (Math.abs(ERASER_RADII[i] - eraserSize.value) < Math.abs(ERASER_RADII[nearest] - eraserSize.value)) nearest = i;
    }
    return [{
      key: 'size', label: 'Poloměr',
      items: ERASER_RADII.map((n, i) => ({
        key: 'ew' + n, kind: 'text', text: String(n), label: 'Poloměr ' + n + ' px',
        tool: 'eraser', radius: n, on: tool.value === 'eraser' && i === nearest,
      })),
    }];
  }
  if (key === 'text') {
    const params = [
      { key: 'color', label: 'Barva', items: PEN_COLORS.map(c => ({ key: 'tc' + c, kind: 'color', color: c, tool: 'text', on: tool.value === 'text' && textColor.value === c })) },
      { key: 'tsize', label: 'Velikost', items: TEXT_PIE_SIZES.map(n => ({ key: 'ts' + n, kind: 'text', text: String(n), label: n + ' px', tool: 'text', textSize: n, on: tool.value === 'text' && textSize.value === n })) },
      {
        key: 'tborder', label: 'Rámeček',
        // „ne“/„ano“ místo dřívějších znaků „—“ a „▭“: pomlčka se pletla
        // s „žádná volba“ a obdélník se v některých fontech vůbec nevykreslil
        // (Jan, listopad 2026).
        items: [
          { key: 'tboff', kind: 'text', text: 'ne', label: 'Bez rámečku', tool: 'text', textBorderOn: false, on: !textBorder.value },
          { key: 'tbon', kind: 'text', text: 'ano', label: 'S rámečkem', tool: 'text', textBorderOn: true, on: textBorder.value },
        ],
      },
    ];
    // Šířka a styl rámu mají smysl, až když rámeček je — jinak by koláč nabízel
    // volby, které nic nedělají. Proto jsou to VEDLEJŠÍ koláče svázané
    // s „Rámečkem“ (parent) a kreslí se jako menší vějíř u něj.
    if (textBorder.value || all) {
      params.push({
        key: 'tbw', label: 'Šířka rámu', parent: 'tborder',
        items: TEXT_BORDER_WIDTHS.map(w => ({ key: 'tbw' + w, kind: 'text', text: String(w), label: w + ' px', tool: 'text', textBorderWidth: w, on: textBorderWidth.value === w })),
      });
      params.push({
        key: 'tbs', label: 'Styl rámu', parent: 'tborder',
        // Styl se nepopisuje slovem („Čárky“, „Tečky“) — v prstenci je malý
        // kroužek nakreslený PRÁVĚ tím stylem, takže je vidět, jak bude rám
        // vypadat (Jan, listopad 2026).
        items: TEXT_BORDER_STYLES.map(s => ({ key: 'tbs' + s.key, kind: 'style', style: s.key, label: s.label, tool: 'text', textBorderStyle: s.key, on: textBorderStyle.value === s.key })),
      });
    }
    return params;
  }
  if (key === 'note') {
    // Vkládání not koláč NEDOSTANE (Jan, listopad 2026): okno noty je
    // propracované (dlaždice hodnot, tečka, zrcadlení, pomocné linky, náhled)
    // a otevírá se hned po ťuknutí do not. Prstenec s glyfy byl jen duplikát
    // a zdržoval — po výběru nástroje stačí hláška „Klepni do not“.
    return [];
  }
  if (key === 'dynamic') return [{
    key: 'dyn', label: 'Dynamika',
    items: DYN_PICK.slice(0, 12).map(d => mkGlyph('dynamic', d.key, {
      key: 'd' + d.key, tool: 'dynamic', dyn: d.key, label: d.key,
      on: tool.value === 'dynamic' && String(annotTextDraft.value || '').trim().toLowerCase() === d.key,
    })),
  }];
  // ZNAČKY (posuvky #, b, ♮, ozdoby…) koláč NEDOSTANOU — stejně jako noty.
  // Volba znaku je v dialogu, který se otevře po ťuknutí do not; koláč před
  // vložením byl jen zdržení navíc (Jan, 27. 11. 2026: „vkládání křížků a béček
  // se musí chovat jako vkládání not — nezobrazí se koláč, ale rovnou hláška
  // o vložení“).
  if (key === 'mark') return [];
  if (key === 'actions') return [{
    key: 'act', label: 'Akce',
    // SLOVA, ne ikony: ↶ a ↷ vypadají skoro stejně a 🗑/✕ se pletly taky.
    // Mazání je navíc v podnabídce, takže musí být na první pohled jasné,
    // které tlačítko maže jen stránku a které celou skladbu (Jan, prosinec 2026).
    items: [
      { key: 'undo', kind: 'text', text: 'Zpět', label: 'Zpět — vrátit poslední akci', disabled: !canUndo.value, action: () => undoAnnot() },
      { key: 'redo', kind: 'text', text: 'Vpřed', label: 'Vpřed — vrátit zpět provedené vrácení', disabled: !canRedo.value, action: () => redoAnnot() },
      { key: 'delpage', kind: 'text', text: 'Smazat str.', label: 'Smazat anotace na této stránce', action: () => clearPageAnnots() },
      { key: 'delall', kind: 'text', text: 'Smazat vše', label: 'Smazat všechny anotace v celé skladbě', action: () => clearAnnots() },
    ],
  }];
  return [];
}

function gmHaptic(ms = 8) {
  try { if (navigator.vibrate) navigator.vibrate(ms); } catch (e) { /* bez podpory */ }
}

function onAnnotBtnClick() {
  if (Date.now() < gmSuppressClickUntil) return;   // klik po gestu nesmí režim vypnout
  annotTap();
}

// JEDNO ťuknutí na ✏️ — společná logika pro skutečný klik i pro puštění prstu
// po podržení, které se netáhlo (jinak se první ťuknutí „ztratilo“: podržení
// otevřelo lištu, puštění ji zavřelo a klik spolkl `gmSuppressClickUntil`).
function annotTap() {
  // Nabídka otevřená → ťuknutí ji ZAVŘE (a když ji ťuknutí i zapnulo, vypne se
  // s ní i anotační režim, aby tlačítko nezůstalo svítit).
  if (gm.open) {
    const wasTap = gm.mode === 'tap';
    gmClose();
    if (wasTap && annotMode.value) toggleAnnot();
    return;
  }
  // ŤUKNUTÍ = totéž menu jako podržení, jen bez oblasti pro prst a s lištou
  // PŘÍMO POD tlačítkem (Jan, listopad 2026: „kliknutí by mělo otevřít stejnou
  // nabídku jako táhnutí prstem, ale bez té oblasti na prst“). Zapnutí režimu
  // i otevření menu proto jdou jedním ťuknutím — dřív se jen zapnul režim a
  // nástroj se nedal vybrat, dokud uživatel nepřišel na podržení.
  if (!annotMode.value) {
    if (!isGestureMode.value) { toggleAnnot(); return; }   // tlačítkový režim: dnešní chování
    annotMode.value = true;
    gmOpen('tap', [], annotBtnEl.value);
    return;
  }
  toggleAnnot();   // režim už běží → ťuknutí ho vypne
}

// Krátké ťuknutí = přepínač režimu jako dřív; PODRŽENÍ otevře animovanou nabídku.
function onAnnotBtnDown(e) {
  if (!isGestureMode.value) return;
  clearTimeout(gmTimer);
  gm.startX = e.clientX; gm.startY = e.clientY; gm.moved = false;
  gmTimer = window.setTimeout(() => gmOpen(), 170);
}
function onAnnotBtnUp() {
  clearTimeout(gmTimer);
}

// Svislá lišta se otevírá VLEVO U OKRAJE STRÁNKY pod hlavní lištou. Pod
// tlačítkem by ji zakrýval prst, kterým uživatel drží a táhne (Jan).
// Animace je záměrně KRÁTKÁ — duch doletí a lišta stojí hned; delší prodleva
// působila jako „zaseknuté“ gesto.
function gmOpen(mode = 'tools', items = [], el = annotBtnEl.value, groupKey = '') {
  if (gm.open) return;
  if (mode === 'tools' && !isGestureMode.value) return;
  if (!el) return;
  const vh = window.innerHeight;
  const r = el.getBoundingClientRect();
  const bar = document.querySelector('.top-bar');
  const barBottom = bar ? Math.max(0, bar.getBoundingClientRect().bottom) : 56;
  gm.mode = mode;
  gm.groupKey = groupKey;
  gm.items = mode === 'panel' ? items : [];
  const list = mode === 'panel' ? gm.items : gmItems.value;
  const colH = list.length * GM_STEP + 12;
  // Pruh pro prst a puntík mají smysl jen u podržení (prst drží tlačítko a táhne).
  // Při ťuknutí (mode 'tap') prst nikde není, takže se pruh nekreslí.
  gm.colH = mode === 'tap' ? 0 : colH;
  if (mode === 'tap') {
    // Lišta PŘÍMO POD tlačítkem — ťuknutí nemá oblast pro prst, takže není
    // důvod uhýbat doleva (Jan, listopad 2026).
    gm.colX = Math.max(4, Math.min(window.innerWidth - GM_W - 4,
      Math.round(r.left + r.width / 2 - GM_W / 2)));
    gm.colY = Math.min(barBottom + 8, vh - 12 - colH);
  } else {
    // Lišta nestojí v rohu, ale HNED NALEVO od stisknutého tlačítka (Jan,
    // listopad 2026: „místo úplně do levého rohu, tak jen nalevo od prstu“).
    gm.colX = Math.max(4, Math.round(r.left - GM_W));
    gm.colY = Math.max(8, Math.min(barBottom + 8, vh - 12 - colH));
  }
  gm.btnCx = r.left + r.width / 2;
  gm.btnCy = r.top + r.height / 2;
  gm.btnW = r.width;
  gm.ghostX = gm.colX + GM_W / 2;
  gm.ghostY = gm.colY + 5 + 23;
  gm.ghostIco = (el.textContent || '').trim().slice(0, 2) || '✏️';
  gm.ghost = true;
  gm.open = true; gm.closing = false; gm.moved = false;
  // `holding` = „drží uživatel prst". U nástrojů ano (táhne), u skupiny a
  // nabídky po ťuknutí ne — tam se čeká na klepnutí, takže musí hned platit
  // zachytávač dotyků (jinak by dotyk mimo lištu propadl do not).
  gm.holding = mode === 'tools';
  const cur = list.findIndex(x => x.sel);
  gm.active = cur >= 0 ? cur : 0;
  // Puntík ve sloupci pod tlačítkem startuje na vybraném kolečku, aby spojka
  // nevisela odnikud dřív, než uživatel pohne prstem.
  gm.fingerY = gm.colY + 5 + 23 + gm.active * GM_STEP;
  // Klik hned po gestu nesmí režim vypnout — ale jen u nástrojů (tam se gesto
  // táhne a `click` přijde po puštění). Nabídka po ťuknutí se naopak musí dát
  // hned zavřít druhým ťuknutím (Jan, listopad 2026).
  if (mode === 'tools') gmSuppressClickUntil = Date.now() + 1000;
  gmHaptic(15);
  window.setTimeout(() => { gm.ghost = false; }, 240);
  window.addEventListener('pointermove', gmMove, { passive: true });
  window.addEventListener('pointerup', gmUp, true);
  window.addEventListener('pointercancel', gmCancel, true);
}

// Otevření skupiny z hlavní lišty: lišta se rozbalí HNED při doteku (tlačítko
// nemá druhý význam jako ✏️) a prst rovnou vybírá tahem. Puštění bez pohybu
// jen lištu nechá otevřenou — teprve klepnutí na kolečko otevře okno.
function onGroupDown(e, key) {
  // Skupiny patří ANIMOVANÉMU režimu. Tlačítkový režim má samostatná tlačítka
  // (záložky, značky, skoky, čísla / vycentrovat, zvětšení, rotace), takže se
  // svislá lišta nesmí otevřít ani omylem (Jan, prosinec 2026).
  if (!isGestureMode.value) return;
  const el = e.currentTarget;
  // Druhé ťuknutí na TOTÉŽ tlačítko lištu ZAVŘE — a spolu s ní i OKNA, která
  // k té skupině patří (zoom / rotace / vycentrování), ne jen svislou lištu
  // (Jan, listopad 2026). Jiná skupina ji přepne.
  if (gm.open) {
    const same = gm.mode === 'panel' && gm.groupKey === key;
    gmClose();
    if (same) { closeGroupPanels(key); return; }
    window.setTimeout(() => { if (!gm.open) openGroupPanel(key, el); }, 220);
    return;
  }
  // Okno skupiny je otevřené, ale lišta ne (otevřelo se z lišty) → ťuknutí na
  // tlačítko skupiny zavře VŠE. Dřív se v tuhle chvíli nabídka znovu otevřela,
  // takže druhé ťuknutí neudělalo nic viditelného a „zavřít" šlo až na potřetí
  // (Jan, 27. 11. 2026: „další kliknutí naopak znovu otevře zoom menu").
  if (groupPanelsOpen(key)) { closeGroupPanels(key); return; }
  openGroupPanel(key, el);
}

// Která okna patří ke které skupině hlavní lišty — zavírají se s ní.
function closeGroupPanels(key) {
  if (key === 'view') {
    zoomPanelOpen.value = false; rotPanelOpen.value = false; prefsPanelOpen.value = false;
  } else if (key === 'navig') {
    bookmarkMode.value = false; mkPanelOpen.value = false;
    jumpMode.value = false; barnumMode.value = false;
  }
}
function groupPanelsOpen(key) {
  if (key === 'view') return zoomPanelOpen.value || rotPanelOpen.value || prefsPanelOpen.value;
  if (key === 'navig') return bookmarkMode.value || mkPanelOpen.value || jumpMode.value || barnumMode.value;
  return false;
}

function openGroupPanel(key, el) {
  const items = gmGroupItems(key);
  if (!items.length) return;
  gmOpen('panel', items, el, key);
}

// Nejbližší kolečko lišty podle SVISLÉ polohy (x se ignoruje — prst nemusí
// trefit úzký sloupec, stačí táhnout podél něj).
// ⚠️ Středy se POČÍTAJÍ z geometrie lišty (`colY` + 5 px padding + půlka
// kolečka + krok), NIKDY se neměří přes getBoundingClientRect během náběhové
// animace — ta mění měřítko a prst by pak vybíral jiné kolečko, než na které
// ukazuje.
function gmNearestY(y) {
  const top = gm.colY + 5 + 23;
  const i = Math.round((y - top) / GM_STEP);
  return Math.max(0, Math.min(gmList.value.length - 1, i));
}

function gmMove(e) {
  if (!gm.open || gm.closing) return;
  const x = e.clientX, y = e.clientY;
  if (Math.hypot(x - gm.startX, y - gm.startY) > 6) gm.moved = true;
  // Puntík ve sloupci pod tlačítkem sleduje prst (i když je prst vedle lišty) —
  // spojka od něj k vybranému kolečku dělá vizuální návaznost „prst → volba“.
  gm.fingerY = Math.max(gm.colY, Math.min(gm.colY + gm.colH, y));
  if (y < gm.colY - 4) return;   // nad lištou (u tlačítka) se nevybírá
  const i = gmNearestY(y);
  if (i >= 0 && i !== gm.active) { gm.active = i; gmHaptic(); }
}

function gmApplyTool(i) {
  const it = gmList.value[i];
  if (!it) return;
  if (gm.mode === 'panel') { if (it.action) it.action(); return; }
  if (it.key === 'exit') { annotMode.value = false; return; }   // ✕ = konec anotace
  if (it.key === 'actions') return;
  setTool(it.key);
}
function gmApplyOption(o) {
  if (!o) return;
  if (o.disabled) return;
  if (o.action) { o.action(); return; }
  if (o.tool) setTool(o.tool);
  if (o.color) annotColor.value = o.color;
  if (o.size != null) annotSize.value = o.size;
  if (o.radius != null) setEraserSize(o.radius);
  if (o.mode) setHlMode(o.mode);
  if (o.hlSize != null) annotSize.value = o.hlSize;
  if (o.hlHeight != null) { hlRectHeight.value = o.hlHeight; saveHlRectHeight(); }
  if (o.note != null) { notePresetKey.value = o.note; annotTextDraft.value = o.note; }
  if (o.dyn != null) annotTextDraft.value = o.dyn;
  if (o.mark != null) annotTextDraft.value = o.mark;
  if (o.dyn != null) lastDynKey.value = o.dyn;
  if (o.mark != null) lastMarkKey.value = o.mark;
  // Text: velikost a rámeček (šířka/styl) se nastavují rovnou „pro další text“,
  // takže se propíšou i do dialogu a do vkládání (ten čte drafty).
  if (o.textSize != null) {
    textSize.value = clampTextSize(o.textSize);
    textSizeDraft.value = textSize.value;
    saveTextSize();
  }
  if (o.textBorderOn != null) {
    textBorder.value = !!o.textBorderOn;
    textBorderDraft.value = textBorder.value;
    saveTextStyle();
  }
  if (o.textBorderWidth != null) {
    textBorderWidth.value = o.textBorderWidth;
    textBorderWidthDraft.value = textBorderWidth.value;
    saveTextStyle();
  }
  if (o.textBorderStyle != null) {
    textBorderStyle.value = o.textBorderStyle;
    textBorderStyleDraft.value = textBorderStyle.value;
    saveTextStyle();
  }
  gmHaptic();
  // Hover (pozice prstu) po volbě uklidit — zůstal viset na staré geometrii
  // a vypadalo to, že jsou vybrané dvě hodnoty (Jan, listopad 2026).
  pie.hoverPie = -1; pie.hoverIdx = -1; pie.hubHover = false;
  // Počet voleb se mohl změnit (u textu přibyl/ubyl rámeček) → koláče znovu.
  pieRebuild();
}

// Ťuknutí přímo na kolečko lišty = výběr nástroje (+ koláč voleb) / otevření okna skupiny.
function gmTapItem(i) {
  if (gm.closing) return;
  gm.active = i;
  gmFinishTool();
}

function gmUp() {
  if (!gm.open || gm.closing) return;
  gm.holding = false;
  if (gm.mode === 'panel') {
    // SKUPINA (záložky / značky / skoky / čísla / zobrazení): puštění prstu
    // NIKDY neotevře okno samo. Dřív puštění po sebemenším tahu potvrdilo
    // položku pod prstem (`gm.moved` > 6 px) a uživatel, který jen ťukl na
    // tlačítko skupiny, dostal rovnou otevřené okno záložek, aniž si něco
    // vybral (Jan, prosinec 2026). Okno otevírá VÝHRADNĚ klepnutí na kolečko.
    return;
  }
  if (gm.mode === 'tap') {
    // Nabídka po ťuknutí na ✏️: puštění po TAŽENÍ volbu potvrdí, puštění bez
    // pohybu nechá lištu otevřenou (uživatel pak klepne na kolečko).
    if (gm.moved) gmFinishTool();
    return;
  }
  if (gm.moved) gmFinishTool();
  else {
    // Puštění bez tahu = OBYČEJNÉ ŤUKNUTÍ na tlačítko, i když podržení trvalo
    // déle než práh otevření lišty. Dřív se tu lišta jen zavřela a klik spolkl
    // `gmSuppressClickUntil`, takže první ťuknutí „nic neudělalo“ a anotace
    // šla vypnout až na druhý pokus (Jan, listopad 2026).
    gmClose();
    window.setTimeout(annotTap, 180);   // až lišta doopravdy zmizí
  }
}

// Vybere nástroj, zavře lištu a (pokud nástroj nějaké volby má) otevře koláč.
function gmFinishTool() {
  const item = gmList.value[gm.active] || {};
  if (gm.mode === 'panel') {
    gmClose();
    if (item.action) item.action();
    return;
  }
  // ⚠️ Volby se musí spočítat AŽ PO přepnutí nástroje (`gmApplyTool`). Když se
  // `gmParams` volaly před ním, nesly příznaky `on` ze STARÉHO nástroje — koláč
  // se otevřel bez vyznačené vybrané výseče (a se špatnou hodnotou ve středu)
  // a srovnalo se to až první volbou (Jan, listopad 2026).
  gmApplyTool(gm.active);
  // Dynamika / značka nemají „stav nástroje" jako tužka (barva, síla) — jejich
  // hodnota žije v rozpisu textu, který se po vložení vymaže. Když v něm zůstane
  // hodnota z JINÉHO nástroje (např. nota), koláč nemá co zvýraznit; proto se
  // rozpis srovná na POSLEDNÍ zvolenou dynamiku / značku.
  if (item.key === 'dynamic') {
    const keys = DYN_PICK.slice(0, 12).map(d => d.key);
    const cur = String(annotTextDraft.value || '').trim().toLowerCase();
    if (!keys.includes(cur)) annotTextDraft.value = lastDynKey.value;
  } else if (item.key === 'mark') {
    const keys = MARK_GROUPS.flatMap(g => g.items).slice(0, 14).map(x => x.key);
    const cur = String(annotTextDraft.value || '').trim().toLowerCase();
    if (!keys.includes(cur)) annotTextDraft.value = lastMarkKey.value;
  }
  const params = gmParams(item.key);
  gmClose();
  if (params.length) window.setTimeout(() => pieOpen(params, item), 150);
  // Nota ani ZNAČKA koláč nemají — hned se ukáže, co má uživatel udělat
  // („Klepni do not“); znak noty / posuvky se vybírá až v dialogu po ťuknutí.
  else if (item.key === 'note' || item.key === 'mark') window.setTimeout(showPlaceHint, 150);
}
function gmCancel() {
  gmClose();
}

function gmClose() {
  if (!gm.open) return;
  gm.closing = true;
  gmSuppressClickUntil = Date.now() + 350;
  window.removeEventListener('pointermove', gmMove, { passive: true });
  window.removeEventListener('pointerup', gmUp, true);
  window.removeEventListener('pointercancel', gmCancel, true);
  window.setTimeout(() => {
    gm.open = false;
    gm.closing = false;
  }, 150);
}

// --- Kruhový výběr voleb (koláč) --------------------------------------------
// UPROSTŘED obrazovky je tlačítko s fajfkou. Když má nástroj JEDEN parametr,
// obepíná ho jeden koláč (fajfka je jeho střed). Když má parametrů víc, jsou to
// SAMOSTATNÉ koláče rozložené kolem fajfky a každý má ve svém středu vybranou
// hodnotu. Prst vybírá úhel v tom koláči, na kterém zrovna je; fajfka zavře.
// VÝSEČ SE STEJNĚ ŠIROKOU MEZEROU po celé délce.
// Dřív se dělila úhlem: hrany byly radiály, takže se u fajfky sbíhaly a mezera
// se směrem ven ROZŠIŘOVALA — vypadalo to jako „rozkrájené nožem a od sebe
// odtažené“ (Jan, prosinec 2026). Teď jsou hrany ROVNOBĚŽKY s radiálou
// posunuté o půl mezery: mezera má stejnou šířku u fajfky i na obvodu a celý
// koláč je symetrický.
function ringPath(cx, cy, r0, r1, a0, a1, gap) {
  const g = Math.max(0, gap) / 2;
  const c0 = Math.cos(a0), s0 = Math.sin(a0);
  const c1 = Math.cos(a1), s1 = Math.sin(a1);
  // kolmice k radiále ve směru rostoucího úhlu (tam, kde vede mezera)
  const n0x = -s0, n0y = c0;
  const n1x = -s1, n1y = c1;
  // Průsečík posunuté hrany s kružnicí: vzdálenost středu od hrany je g,
  // takže podél radiály zbývá sqrt(r² − g²).
  const tOut = Math.sqrt(Math.max(0, r1 * r1 - g * g));
  const tIn = Math.sqrt(Math.max(0, r0 * r0 - g * g));
  const sOut = { x: cx + n0x * g + c0 * tOut, y: cy + n0y * g + s0 * tOut };
  const sIn = { x: cx + n0x * g + c0 * tIn, y: cy + n0y * g + s0 * tIn };
  const eOut = { x: cx - n1x * g + c1 * tOut, y: cy - n1y * g + s1 * tOut };
  const eIn = { x: cx - n1x * g + c1 * tIn, y: cy - n1y * g + s1 * tIn };
  const large = (a1 - a0) > Math.PI ? 1 : 0;
  return `M${sIn.x} ${sIn.y}L${sOut.x} ${sOut.y}` +
         `A${r1} ${r1} 0 ${large} 1 ${eOut.x} ${eOut.y}` +
         `L${eIn.x} ${eIn.y}` +
         `A${r0} ${r0} 0 ${large} 0 ${sIn.x} ${sIn.y}Z`;
}

// PŮLKRUH s ROVNÝM řezem: koláč o dvou volbách se nekreslí jako dva klíny
// (jejich hrany by se sbíhaly do středu — „hrany pode úhlem“), ale jako kruh
// rozříznutý nožem. Obě hrany jsou rovnoběžné svislice vzdálené `gap` od sebe
// (rovná mezera stálé šířky), vnější i vnitřní obvod je oblouk.
// `right` = pravá půlka (volba 0), levá = volba 1.
function halfRingPath(cx, cy, r0, r1, right, gap) {
  const h = gap / 2;
  const s1 = Math.sqrt(Math.max(0, r1 * r1 - h * h));
  const x = cx + (right ? h : -h);
  let d = right
    ? `M${x} ${cy - s1}A${r1} ${r1} 0 0 1 ${x} ${cy + s1}`
    : `M${x} ${cy + s1}A${r1} ${r1} 0 0 1 ${x} ${cy - s1}`;
  // Když je mezera širší než vnitřní otvor, řez projde skrz a půlka je
  // zakončená rovnou tětivou (žádný vnitřní oblouk).
  if (r0 <= h) return d + 'Z';
  const s0 = Math.sqrt(Math.max(0, r0 * r0 - h * h));
  d += right
    ? `L${x} ${cy + s0}A${r0} ${r0} 0 0 0 ${x} ${cy - s0}`
    : `L${x} ${cy - s0}A${r0} ${r0} 0 0 0 ${x} ${cy + s0}`;
  return d + 'Z';
}

// Střed koláče = jeho vlastní souřadnice (u jednoho parametru střed displeje,
// u víc parametrů rozesazené kolem fajfky).
function piePickAt(x, y) {
  if (Math.hypot(x - pie.cx, y - pie.cy) <= pie.checkR) return { hub: true };
  for (let pi = 0; pi < pie.pies.length; pi++) {
    const p = pie.pies[pi];
    const d = Math.hypot(x - p.cx, y - p.cy);
    if (d >= p.r0 - 2 && d <= p.r1 + 16) {
      const n = p.items.length;
      const step = (Math.PI * 2) / n;
      let a = Math.atan2(y - p.cy, x - p.cx) + Math.PI / 2;   // 0 = nahoru
      a = ((a % (Math.PI * 2)) + Math.PI * 2) % (Math.PI * 2);
      return { pie: pi, idx: Math.min(n - 1, Math.floor(a / step)) };
    }
  }
  return null;
}

// Geometrie koláčů — vydělené, aby se dala po změně voleb (přibyl rámeček)
// postavit ZNOVU, aniž by se zavíralo a znovu otvíralo celé okno.
//
// Dvě úrovně (Jan, listopad 2026):
//   HLAVNÍ (major) koláče = parametry bez `parent`. Rozkládají se PRAVIDELNĚ:
//   stejný úhlový krok, stejná vzdálenost od fajfky, stejná velikost — ať jsou
//   dva, tři, čtyři nebo pět. Dřív se tři koláče lepily na střed (vzdálenost
//   byla jen `checkR + 0,55·rp`), takže vypadaly namačkané.
//   VEDLEJŠÍ (minor) koláče = parametry odemčené volbou v jiném koláči
//   (`parent: <key>`), např. Šířka/Styl rámu po „Rámeček: ano“ nebo Výška po
//   způsobu „Obdélník“. Sedí VĚJÍŘEM hned u svého hlavního koláče, jsou menší
//   a spojuje je tenká spojka — čte se to jako hierarchie, ne jako další
//   rovnocenný parametr.
function pieBuild(params) {
  const vw = window.innerWidth, vh = window.innerHeight;
  pie.vw = vw; pie.vh = vh;
  pie.cx = Math.round(vw / 2);
  pie.cy = Math.round(vh / 2);
  const checkR = Math.max(30, Math.min(46, Math.min(vw, vh) * 0.055));
  pie.checkR = checkR;
  const gap = 14;        // mezera fajfka → nejbližší koláč
  const pieGap = 12;     // mezera mezi dvěma koláči
  const margin = 8;      // od okraje displeje
  const lblH = 20;       // popisek nad/pod koláčem
  const minorK = 0.70;   // vedlejší koláč je menší než hlavní
  // Rozvržení pro DANÝ seznam parametrů. Počítá se dvakrát: pro AKTUÁLNÍ
  // volby (kreslí se) a pro „největší možnou sestavu“ (určuje velikost) —
  // proto továrna, ne funkce nad `params`.
  function calcFor(list) {
  const majorAt = list.map((p, i) => i).filter(i => !list[i].parent);
  const minorAt = list.map((p, i) => i).filter(i => !!list[i].parent);
  const m = majorAt.length;
  const one = list.length === 1;

  // Rozmístění při zadaném poloměru hlavních koláčů. `vert` = dva hlavní
  // koláče nad sebou (úzký displej), jinak vedle sebe / do kruhu.
  function layout(rp, vert) {
    const rc = rp * minorK;
    const out = list.map(() => null);
    if (one) {
      out[0] = { cx: pie.cx, cy: pie.cy, r0: checkR + 6, r1: rp, ang: 0, minor: false, parent: -1 };
      return { out, rc };
    }
    // Vzdálenost od fajfky: koláč nesmí lepit na fajfku (checkR + gap + rp)
    // a sousedé se nesmí dotýkat (tětiva 2·R·sin(π/m) ≥ 2rp + mezera).
    const ringR = Math.max((rp + pieGap) / (2 * Math.sin(Math.PI / m)), checkR + gap + rp);
    majorAt.forEach((pi, k) => {
      let a;
      if (m === 1) a = -Math.PI / 2;
      else if (m === 2) a = vert ? Math.PI / 2 + k * Math.PI : Math.PI - k * Math.PI;
      else a = -Math.PI / 2 + k * (Math.PI * 2 / m);
      out[pi] = {
        cx: pie.cx + Math.cos(a) * ringR, cy: pie.cy + Math.sin(a) * ringR,
        r0: rp * 0.44, r1: rp, ang: a, minor: false, parent: -1,
      };
    });
    // Vedlejší koláče vějířem ven z rodiče: jeden = přímo po jeho ose,
    // dva a víc = symetricky kolem ní.
    const byParent = {};
    minorAt.forEach(pi => {
      const key = list[pi].parent;
      (byParent[key] = byParent[key] || []).push(pi);
    });
    Object.keys(byParent).forEach(key => {
      const par = list.findIndex(q => q.key === key);
      const base = par >= 0 ? out[par] : null;
      const bx = base ? base.cx : pie.cx, by = base ? base.cy : pie.cy;
      const br = base ? base.r1 : rp;
      const bAng = base ? base.ang : -Math.PI / 2;
      const kids = byParent[key];
      kids.forEach((pi, j) => {
        const spread = kids.length > 1 ? 0.95 : 0;          // ±54°
        const da = kids.length > 1 ? (j - (kids.length - 1) / 2) * spread : 0;
        const a = bAng + da;
        // Mezi rodičem a vedlejším koláčem je o něco větší mezera než mezi
        // hlavními — musí se do ní vejít spojka, která hierarchii ukazuje.
        const dist = br + 20 + rc;
        out[pi] = {
          cx: bx + Math.cos(a) * dist, cy: by + Math.sin(a) * dist,
          r0: rc * 0.44, r1: rc, ang: a, minor: true, parent: par,
        };
      });
    });
    return { out, rc };
  }

  // Vejde se rozvržení na displej a nic se nepřekrývá?
  function fits(rp, vert) {
    const { out } = layout(rp, vert);
    const topSafe = 68;    // horní lišta — popisek pod ni nesmí zalézt
    for (let i = 0; i < out.length; i++) {
      const a = out[i];
      if (!a) return false;
      if (a.cx - a.r1 < margin || a.cx + a.r1 > vw - margin) return false;
      if (a.cy - a.r1 < margin || a.cy + a.r1 > vh - margin) return false;
      // Popisek nad/pod koláčem musí taky zůstat na displeji.
      const below = a.cy > pie.cy + 1;
      if (below ? a.cy + a.r1 + lblH > vh - margin : a.cy - a.r1 - lblH < topSafe) return false;
      for (let j = i + 1; j < out.length; j++) {
        const b = out[j];
        if (!b) continue;
        // Vedlejší koláč sedí u svého rodiče NASCHVÁL — mezi nimi stačí malá
        // mezera (jinak by podmínka „nepřekrývat se“ nikdy neprošla a layout
        // by se zbytečně scvrkl na minimum).
        const related = a.parent === j || b.parent === i;
        const need = a.r1 + b.r1 + (related ? 20 : pieGap);
        if (Math.hypot(a.cx - b.cx, a.cy - b.cy) < need) return false;
      }
    }
    return true;
  }

  // Největší poloměr, který se ještě vejde (mez vejde/nevejde je monotónní,
  // takže stačí půlení intervalu).
  function bestRp(vert) {
    let lo = 34, hi = one ? 240 : 155;
    if (!fits(lo, vert)) return lo;
    if (fits(hi, vert)) return hi;
    for (let it = 0; it < 18; it++) {
      const mid = (lo + hi) / 2;
      if (fits(mid, vert)) lo = mid; else hi = mid;
    }
    return lo;
  }

  return { layout, fits, bestRp, m, one };
  }

  const calc = calcFor(params);
  // Velikost se počítá z NEJVĚTŠÍ možné sestavy (včetně dosud skrytých
  // vedlejších koláčů), takže přibytí Šířky/Stylu rámu hlavní koláče NEZMENŠÍ
  // (Jan, listopad 2026: „velikost by se po změně parametru měnit neměla“).
  const maxList = gmParams(pie.toolKey, true) || [];
  const sizing = maxList.length > params.length ? calcFor(maxList) : calc;

  let rp, vert = false;
  if (sizing.one) {
    rp = Math.max(110, Math.min(240, Math.min(vw, vh) * 0.36));
  } else if (sizing.m === 2) {
    // Vedle sebe, nebo (na úzkém displeji) nad sebou — vyhraje varianta,
    // ve které jsou koláče výrazně větší.
    const h = sizing.bestRp(false);
    const v = sizing.bestRp(true);
    vert = v > h * 1.1;
    rp = vert ? v : h;
  } else {
    rp = sizing.bestRp(false);
  }
  const geo = calc.layout(rp, vert);

  pie.pies = params.map((p, pi) => {
    const g = geo.out[pi] || { cx: pie.cx, cy: pie.cy, r0: 0, r1: 0, minor: false, parent: -1 };
    const cx = g.cx, cy = g.cy, r0 = g.r0, r1 = g.r1;
    const cnt = p.items.length;
    const step = (Math.PI * 2) / cnt;
    // Mezera je ŠÍŘKA V PX (ne úhel) — stejná u fajfky i na obvodu.
    const slot = Math.max(5, Math.min(12, r1 * 0.07));
    const gapPx = slot;
    const rm = (r0 + r1) / 2;
    const sectors = p.items.map((o, i) => {
      const a0 = -Math.PI / 2 + i * step;
      const a1 = -Math.PI / 2 + (i + 1) * step;
      const am = (a0 + a1) / 2;
      return {
        ...o, i,
        d: cnt === 2 ? halfRingPath(cx, cy, r0, r1, i === 0, slot)
                     : ringPath(cx, cy, r0, r1, a0, a1, gapPx),
        ix: cx + Math.cos(am) * rm,
        iy: cy + Math.sin(am) * rm,
        // Poloměr kroužku, kterým se v koláči „Styl rámu“ kreslí ukázka stylu.
        pzr: Math.max(6, Math.min(24, (r1 - r0) * 0.30)),
        isz: Math.max(13, Math.min(34, (r1 - r0) * 0.92)),
      };
    });
    // Popisek patří NAD koláč, ale u koláčů ve spodní polovině kruhu by přelezl
    // fajfku — tam jde pod koláč.
    const below = !calc.one && cy > pie.cy + 1;
    return {
      key: p.key, label: p.label, items: p.items, sectors, cx, cy, r0, r1,
      hub: null, minor: !!g.minor, parent: g.parent,
      lblY: below ? cy + r1 + lblH : cy - r1 - 8,
    };
  });

  // Spojky rodič → vedlejší koláč (od obvodu k obvodu, aby nevedly přes
  // výseče) — na první pohled ukážou, co k čemu patří.
  pie.links = pie.pies
    .filter(p => p.minor && p.parent >= 0 && pie.pies[p.parent])
    .map(p => {
      const par = pie.pies[p.parent];
      const dx = p.cx - par.cx, dy = p.cy - par.cy;
      const d = Math.hypot(dx, dy) || 1;
      return {
        x1: par.cx + (dx / d) * par.r1, y1: par.cy + (dy / d) * par.r1,
        x2: p.cx - (dx / d) * p.r1, y2: p.cy - (dy / d) * p.r1,
      };
    });

  // Střed každého samostatného koláče nese VYBRANOU hodnotu parametru.
  if (!calc.one) pie.pies.forEach(p => { p.hub = pieHubOf(p); });

  // Terč: vnitřní kruh je 0,80× vnějšího, fajfka se kreslí v jeho měřítku
  // (stejné proporce jako v náhledu návrhu 5).
  pie.checkInR = (checkR - 2) * 0.80;
  pie.checkW = pie.checkInR * 0.227;
  const k = pie.checkInR;
  pie.checkD = `M${pie.cx - k * 0.39} ${pie.cy + k * 0.03} ` +
               `L${pie.cx - k * 0.12} ${pie.cy + k * 0.30} ` +
               `L${pie.cx + k * 0.42} ${pie.cy - k * 0.30}`;
}

// Po změně volby se může změnit SLOŽENÍ koláčů (u textu přibude/ubude rámeček,
// šířka a styl, u zvýrazňovače Šířka ↔ Výška) — pak se geometrie musí postavit
// znovu, jinak by nový parametr neměl kam nakreslit.
function pieRebuild() {
  if (!pie.open) return;
  const params = gmParams(pie.toolKey);
  if (!params.length) { pieRefresh(); return; }
  const same = params.length === pie.pies.length &&
    params.every((p, i) => pie.pies[i].key === p.key && p.items.length === pie.pies[i].items.length);
  if (same) { pieRefresh(); return; }
  pieBuild(params);
  pie.hoverPie = -1; pie.hoverIdx = -1; pie.hubHover = false;
  pieRefresh();
}

function pieOpen(params, item) {
  if (!params || !params.length) return;
  pie.toolKey = item.key;
  pie.title = item.label || '';
  pieBuild(params);
  pie.open = true; pie.closing = false;
  pie.hoverPie = -1; pie.hoverIdx = -1; pie.hubHover = false;
  pieRefresh();      // vybrané výseče a středy musí sedět hned při otevření
  pieSuppressDownUntil = Date.now() + 220;
  window.addEventListener('pointerdown', pieDown, true);
  window.addEventListener('pointermove', pieMove, { passive: true });
  window.addEventListener('pointerup', pieUp, true);
  window.addEventListener('pointercancel', pieCancel, true);
  gmHaptic(12);
}

// Kroužek ukazující styl rámu: plný / čárkovaný / tečkovaný / dvojitý.
// Dvojitá čára nemá v SVG atribut, takže ji kreslí dva soustředné kroužky.
function styleRings(kind, cx, cy, R) {
  const w = Math.max(1.6, Math.min(3.4, R * 0.17));
  if (kind === 'double') {
    const rr = Math.max(4, R * 0.68);
    return [
      { cx, cy, r: R, dash: null, w },
      { cx, cy, r: rr, dash: null, w },
    ];
  }
  const dash = kind === 'dashed' ? '7 5' : kind === 'dotted' ? '1.5 4' : null;
  return [{ cx, cy, r: R, dash, w }];
}

// Co je právě vybráno v daném koláči — kreslí se do jeho středu.
function pieHubOf(p) {
  const sel = p.items.find(o => o.on) || p.items[0];
  if (!sel) return null;
  if (sel.kind === 'color') return { kind: 'color', color: sel.color };
  if (sel.kind === 'glyph') return { kind: 'glyph', text: sel.text, vb: sel.vb, isz: p.r0 * 1.25 };
  if (sel.kind === 'style') return { kind: 'style', style: sel.style, r: p.r0 * 0.72 };
  return { kind: 'text', text: sel.text };
}

function pieRefresh() {
  if (!pie.open) return;
  const params = gmParams(pie.toolKey);
  pie.pies.forEach((p, pi) => {
    const src = params[pi];
    if (!src) return;
    p.items.forEach((o, i) => { o.on = !!(src.items[i] && src.items[i].on); });
    if (!(params.length === 1)) p.hub = pieHubOf(p);
  });
}

function pieMove(e) {
  if (!pie.open || pie.closing) return;
  const p = piePickAt(e.clientX, e.clientY);
  const hub = !!(p && p.hub);
  const pi = p && p.pie != null ? p.pie : -1;
  const idx = p && p.idx != null ? p.idx : -1;
  if (hub !== pie.hubHover || pi !== pie.hoverPie || idx !== pie.hoverIdx) {
    pie.hubHover = hub;
    pie.hoverPie = pi;
    pie.hoverIdx = idx;
    if (!hub && idx >= 0) gmHaptic();
  }
}

function pieDown(e) {
  if (!pie.open || pie.closing) return;
  if (Date.now() < pieSuppressDownUntil) return;
  // Klepnutí mimo koláče ho jen zavře — nic se nemění.
  const farAway = Math.hypot(e.clientX - pie.cx, e.clientY - pie.cy) > pie.checkR + 8 &&
    pie.pies.every(p => Math.hypot(e.clientX - p.cx, e.clientY - p.cy) > p.r1 + 24);
  if (farAway) { pieClose(); return; }
  pieMove(e);
}

function pieUp(e) {
  if (!pie.open || pie.closing) return;
  // Volba už padla na pointerdown (pieTapSector) a geometrie se tím mohla
  // PŘESTAVĚT (přibyl vedlejší koláč) — pak by se bod prstu trefil do prázdna
  // a puštění by celý koláč zavřelo. Puštění po volbě proto jen uklidí hover.
  if (Date.now() < pieSuppressUpUntil) { pie.hubHover = false; return; }
  const p = piePickAt(e.clientX, e.clientY);
  if (!p) { pieClose(); return; }
  if (p.hub) { pieClose(); showPlaceHint(); return; }   // fajfka = hotovo → čeká se na místo v notách
  if (p.pie != null && p.idx >= 0) gmApplyOption(pie.pies[p.pie].items[p.idx]);
  pie.hoverPie = p.pie; pie.hoverIdx = p.idx; pie.hubHover = false;
}

function pieTapSector(pi, i) {
  if (!pie.open || pie.closing) return;
  const p = pie.pies[pi];
  if (!p || !p.items[i]) return;
  gmApplyOption(p.items[i]);
  pieSuppressUpUntil = Date.now() + 400;
}

function pieCancel() { pieClose(); }

// Viditelnost univerzálního zavíracího křížku: ukáže se, kdykoli je otevřený
// anotační režim nebo nějaké okno. Během koláče a nabídky nástrojů ne —
// ty mají vlastní ťuknutí mimo / fajfku.
const overlayCloseVisible = computed(() => {
  if (pie.open) return false;
  // Během držení prstu (lišta nástrojů z podržení) křížek nemá smysl.
  if (gm.open && gm.mode === 'tools') return false;
  return !!(gm.open || annotMode.value || zoomPanelOpen.value || prefsPanelOpen.value ||
    pagesPanelOpen.value || pagesListOpen.value || rotPanelOpen.value ||
    sharePanelOpen.value || sliderOpen.value || mkPanelOpen.value ||
    jumpMode.value || bookmarkMode.value || barnumMode.value ||
    mkPickMode.value || jumpPlaceMode.value || jumpTargetMode.value);
});

// Zavře NEJVRCHNĚJŠÍ otevřenou věc: probíhající výběr/umístění → okno → a když
// už nic otevřeného není, ukončí anotační režim (Jan, listopad 2026).
function closeTopOverlay() {
  if (gm.open) { gmClose(); return; }
  if (mkPickMode.value) { cancelMarkPick(); showMarksPanelAfterPick(); return; }
  if (jumpPlaceMode.value || jumpTargetMode.value) {
    jumpPlaceMode.value = false; jumpTargetMode.value = false;
    jumpPlace.value = null; jumpToMark.value = null;
    showPlaceHint();
    return;
  }
  if (barPickChoice.value) { barPickChoice.value = null; return; }
  const anyPanel = zoomPanelOpen.value || prefsPanelOpen.value || pagesPanelOpen.value ||
    rotPanelOpen.value || sharePanelOpen.value || sliderOpen.value ||
    mkPanelOpen.value || jumpMode.value || bookmarkMode.value || barnumMode.value;
  if (anyPanel) {
    zoomPanelOpen.value = false; prefsPanelOpen.value = false;
    pagesPanelOpen.value = false; pagesListOpen.value = false;
    rotPanelOpen.value = false; sharePanelOpen.value = false;
    sliderOpen.value = false; mkPanelOpen.value = false;
    jumpMode.value = false; bookmarkMode.value = false;
    barnumMode.value = false;
    return;
  }
  annotMode.value = false;
  endEdit();
  showTopBar();
}

function pieClose() {
  if (!pie.open) return;
  pie.closing = true;
  window.removeEventListener('pointerdown', pieDown, true);
  window.removeEventListener('pointermove', pieMove, { passive: true });
  window.removeEventListener('pointerup', pieUp, true);
  window.removeEventListener('pointercancel', pieCancel, true);
  window.setTimeout(() => {
    pie.open = false;
    pie.closing = false;
    pie.hoverPie = -1;
    pie.hoverIdx = -1;
    pie.pies = [];
  }, 170);
}

// --- Anotace ---
function toggleAnnot() {
  // Z režimu číslování přepíná tlačítko ✏️ rovnou do anotace (ne do vypnuto) —
  // číslování je jen užší režim téže vrstvy.
  if (barnumMode.value) { barnumMode.value = false; annotMode.value = true; return; }
  annotMode.value = !annotMode.value;
  if (annotMode.value) { jumpMode.value = false; bookmarkMode.value = false; mkPanelOpen.value = false; sliderOpen.value = false; zoomPanelOpen.value = false; rotPanelOpen.value = false; pagesPanelOpen.value = false; pagesListOpen.value = false; prefsPanelOpen.value = false; sharePanelOpen.value = false; } // jiné panely zavřít
  // vypnutí řeší watch na annotMode níže (pokrývá i cesty, které by na endEdit zapomněly)
}

// POJISTKA: jakmile se anotační režim vypne (jakýmkoli způsobem — FAB, jiný panel,
// přechod skladby…), výběr prvku se zruší. Dřív se endEdit() volal ručně na ~8 místech
// a stačilo jedno opomenutí a rámeček zůstal viset přes celou obrazovku.
watch(annotMode, (on) => {
  if (on && !barnumMode.value) showTopBar();   // v anotaci musí být lišta vidět (východ z režimu)
  if (!on) {
    endEdit();
    placeHint.value = '';   // mimo anotaci nemá co vybírat
    // Přerušené umisťování skončí — jinak by zůstal viset režim sběru bodů
    if (jumpPlaceMode.value) { jumpPlaceMode.value = false; jumpPlacePoints.value = []; }
    if (jumpTargetMode.value) jumpTargetMode.value = false;
    // Vrstva při vypnutí režimu ztratí `pointer-events` → nedoručí pointerup,
    // takže nedokončený tah by nechal viset `_activePointerId` a ZABIL listování
    // (Jan: „sekne se a pak už listovat nejde“). Proto úklid i tady.
    resetGestureState();
  }
});
// Totéž při změně nástroje: rámeček patří nástroji Ruka, u jiného nástroje nemá co dělat.
watch(tool, () => endEdit());

function setTool(t) {
  endEdit();
  placeHint.value = '';   // jiný nástroj = jiná hláška (a stará už neplatí)
  // Přepnutí mezi tužkou a zvýrazňovačem musí přehodit i barvu — palety jsou
  // různé, jinak by zvýrazňovač kreslil černou (a tužka křiklavě žlutou).
  // Index v paletě drží odstín: červená zůstane červená.
  const wasHl = tool.value === 'highlighter';
  const isHl = t === 'highlighter';
  if (wasHl !== isHl) {
    const from = wasHl ? HL_COLORS : PEN_COLORS;
    const to = isHl ? HL_COLORS : PEN_COLORS;
    const i = from.indexOf(annotColor.value);
    if (i >= 0) annotColor.value = to[i];
    else annotColor.value = to[0];
  }
  tool.value = t;
  // Notový nástroj smí být vybraný jen s otevřeným řádkem notových nástrojů —
  // jinak by tlačítko svítilo a nebylo vidět, co je vlastně vybráno.
  // ⚠️ A naopak: řádek se ZAVÍRÁ, jakmile se vybere jiný nástroj. Dřív zůstával
  // otevřený (a tlačítko noty svítilo) až do ručního odklinutí — vypadalo to,
  // jako by značky nebyly součástí řady nástrojů (Jan, Nov 2026).
  notaGroupOpen.value = NOTA_TOOLS.includes(t);
  // Přepnutí na jiný nástroj = konec režimu číslování (jeho tlačítko v liště
  // by jinak svítilo, i když se už čísla nevkládají).
  if (t !== 'barnumber' && t !== 'barpick') barnumMode.value = false;
  // ⚠️ Jednorázové režimy v okně číslování (lupa, Výběr indexu, Dočíslovat)
  // musí přepnutím nástroje ZMIZET. Dřív zůstávaly zapnuté, dokud je uživatel
  // ručně neodklikl (Jan, listopad 2026: „nevyhnou, dokud je ručně
  // neodkliknu“) — a protože se v obsluze dotyku vyhodnocují dřív než pero,
  // kreslení pak „nic nedělalo“.
  barSelArmed.value = false;
  barFillArmed.value = false;
  // Vkládání zůstává zapnuté, dokud se zůstává v číslování (jinak by se při
  // každém návratu z lupy muselo zapínat znovu); opuštění číslování ho vypne.
  if (t !== 'barnumber' && t !== 'barpick') barInsertArmed.value = false;
  wedgePoints.value = []; hlPoints.value = []; annotMode.value = true;
  // Nedokončené označení taktu/systému nesmí zůstat viset po přepnutí nástroje
  // (jinak by obdélník zůstal nakreslený a další tah by se choval jako drag).
  _barDrag = null; barDragRect.value = null;
  barPickChoice.value = null; _lastBarChoice = null;   // nabídka čísel platí jen pro lupu
  jumpMode.value = false; bookmarkMode.value = false; mkPanelOpen.value = false;
  sliderOpen.value = false; zoomPanelOpen.value = false; rotPanelOpen.value = false;
  sharePanelOpen.value = false;
}

let _lastCoordPath = '';   // 'ctm' | 'ratio' — kterou cestou se naposledy přepočítalo klepnutí
function toLayerCoords(e) {
  // Přes převodní matici SVG (getScreenCTM) — ta zná zoom, posun I ROTACI stage.
  // Dřív se měřilo jen podle poměru šířek, takže na otočené stránce pero kreslilo
  // mimo kurzor (a ruka neuchopila, na co uživatel klepl).
  const clientX = e.touches ? e.touches[0].clientX : e.clientX;
  const clientY = e.touches ? e.touches[0].clientY : e.clientY;
  const svg = layerSvgEl.value;
  const ctm = svg.getScreenCTM();
  // Roztažená stránka: obrazovka ukazuje POSUNUTÉ souřadnice, ale anotace se
  // ukládají v původních (bez roztažení). Zpětný převod dělá `unmapY`, aby
  // klepnutí sedlo na notu i po roztažení (a aby se nic neposouvalo při změně
  // míry roztažení).
  const unwarp = (y) => {
    const p = stretchPlan.value;
    return p ? p.unmapY(y) : y;
  };
  if (ctm && typeof DOMPoint !== 'undefined') {
    const p = new DOMPoint(clientX, clientY).matrixTransform(ctm.inverse());
    _lastCoordPath = 'ctm';
    return { x: p.x, y: unwarp(p.y) };
  }
  // Záložní cesta (kdyby matice nebyla k dispozici) — bez rotace jako dřív.
  // ⚠️ Souřadnice vrstvy jsou v soustavě VIEWBOXu = cropBoxu, ne 0..w výřezu.
  // Dřív se tu vracely souřadnice RELATIVNÍ k výřezu (bez cropBox.x/y). Bez
  // ořezu je cropBox (0,0), takže se to neprojevilo; se zapnutým rámem byl
  // každý bod posunutý o ořez k levo a nahoru — a protože lupa i Dočíslování
  // ten posun pak ještě jednou odečítají, hledaly číslo dvakrát dál
  // (naměřeno na str. 16: klepnutí na číslo 11 skončilo na `pdf 14,487`,
  // skutečné číslo je na `pdf 72,528`, rozdíl = přesně cropBox).
  const rect = svg.getBoundingClientRect();
  const cb = cropBox.value;
  const scale = cb.w / rect.width;
  _lastCoordPath = 'ratio';
  return {
    x: cb.x + (clientX - rect.left) * scale,
    y: unwarp(cb.y + (clientY - rect.top) * scale),
  };
}

// Kolik stupňů je vrstva natočená na obrazovce (kladně = po směru hodin).
function layerAngleDeg() {
  const svg = layerSvgEl.value;
  if (!svg) return 0;
  const m = svg.getScreenCTM();
  if (!m) return 0;
  return Math.atan2(m.b, m.a) * 180 / Math.PI;
}
// Zvýrazňovač se staví ve souřadnicích OBRAZOVKY (noty jsou tam vodorovně),
// ale ukládá se do souřadnic vrstvy, aby zůstal přilepený k notám. Vrstva je
// vůči obrazovce pootočená o -rot, proto se čtyřúhelník počítá v obrazovém
// rámci a teprve výsledné rohy se převedou zpět do vrstvy.
// Vrací 4 rohy [levý-horní, pravý-horní, pravý-dolní, levý-dolní] ve vrstvě.
function hlCorners(pts) {
  if (pts.length < 3) return null;
  const [a, b, c] = pts;
  // Obrazové souřadnice bodů (cx, cy); když chybí (starý zápis), vezmeme vrstvu
  const ax = a.cx != null ? a.cx : a.x, ay = a.cy != null ? a.cy : a.y;
  const bx = b.cx != null ? b.cx : b.x, by = b.cy != null ? b.cy : b.y;
  const cx = c.cx != null ? c.cx : c.x, cy = c.cy != null ? c.cy : c.y;
  // Body 1+2 určují (vodorovnou) výšku pásu, bod 3 pravý okraj.
  const left = ax;
  const top = Math.min(ay, by);
  const bottom = Math.max(ay, by);
  const right = cx;
  const screen = [
    { x: left, y: top }, { x: right, y: top },
    { x: right, y: bottom }, { x: left, y: bottom },
  ];
  return screenQuadToLayer(screen, pts);
}
// Obdélník z TAŽENÍ (dva protilehlé rohy, obrazové souřadnice) → čtyřúhelník
// ve souřadnicích vrstvy. Zarovnaný s displejem (jako u režimu Obdélník), takže
// i na otočené stránce zůstane zvýraznění vodorovně se čtečkou.
function hlDragCorners(a, b) {
  if (!a || !b) return null;
  const ax = a.cx != null ? a.cx : a.x, ay = a.cy != null ? a.cy : a.y;
  const bx = b.cx != null ? b.cx : b.x, by = b.cy != null ? b.cy : b.y;
  if (!(Math.abs(bx - ax) > 2 && Math.abs(by - ay) > 2)) return null;
  const x1 = Math.min(ax, bx), x2 = Math.max(ax, bx);
  const y1 = Math.min(ay, by), y2 = Math.max(ay, by);
  return screenQuadToLayer([
    { x: x1, y: y1 }, { x: x2, y: y1 }, { x: x2, y: y2 }, { x: x1, y: y2 },
  ], [a, b]);
}
// Obdélník ze DVOU bodů a nastavené VÝŠKY (v px obrazovky, proto se staví
// v obrazové soustavě stejně jako tříbodový režim). Body neurčují jen levý a
// pravý okraj — určují i VERTIKÁLNÍ STŘED pásu, takže pás může jít lehce
// z kopce (Jan, Nov 2026: „dva body neurčují jen hrany, ale i vertikální střed.
// Takže obdélník klidně může jít lehce z kopce.“). Osa pásu = spojnice bodů,
// výška = kolmice na ni, pás je na spojnici vycentrovaný.
function hlRectCorners(pts, height) {
  if (!pts || pts.length < 2) return null;
  const [a, b] = pts;
  const ax = a.cx != null ? a.cx : a.x, ay = a.cy != null ? a.cy : a.y;
  const bx = b.cx != null ? b.cx : b.x, by = b.cy != null ? b.cy : b.y;
  const dx = bx - ax, dy = by - ay;
  const len = Math.hypot(dx, dy);
  // Nulová délka = omylem dvojklik na stejné místo → nic se nemá vytvořit.
  if (!(len > 1.5)) return null;
  const ux = dx / len, uy = dy / len;        // směr pásu (i s kopcem)
  const nx = uy, ny = -ux;                   // kolmice (= výška), míří „nahoru“
  const hh = Math.max(2, Number(height) || 0) / 2;
  const screen = [
    { x: ax + nx * hh, y: ay + ny * hh },    // levý horní
    { x: bx + nx * hh, y: by + ny * hh },    // pravý horní
    { x: bx - nx * hh, y: by - ny * hh },    // pravý dolní
    { x: ax - nx * hh, y: ay - ny * hh },    // levý dolní
  ];
  return screenQuadToLayer(screen, pts);
}
// Obrazové rohy → souřadnice vrstvy (inverzí matice vrstvy). pts slouží jen
// jako záložní zdroj, kdyby matice nebyla k dispozici.
function screenQuadToLayer(screen, pts) {
  const svg = layerSvgEl.value;
  const ctm = svg && svg.getScreenCTM();
  if (!ctm || typeof DOMPoint === 'undefined') {
    // bez matice (nemělo by nastat) – vrať aspoň obdélník ve vrstvě
    const a = pts[0], b = pts[1] || pts[0], c = pts[2] || b;
    return [
      { x: a.x, y: Math.min(a.y, b.y) }, { x: c.x, y: Math.min(a.y, b.y) },
      { x: c.x, y: Math.max(a.y, b.y) }, { x: a.x, y: Math.max(a.y, b.y) },
    ];
  }
  const inv = ctm.inverse();
  return screen.map(pt => {
    const q = new DOMPoint(pt.x, pt.y).matrixTransform(inv);
    return { x: q.x, y: q.y };
  });
}
// SVG cesta pro vyplněný čtyřúhelník zvýrazňovače
function hlPathD(it) {
  const p = it.poly;
  if (!p || p.length < 4) return '';
  return 'M' + p.map(q => `${q.x},${q.y}`).join('L') + 'Z';
}
// Střed zvýrazňovače (pro náhled a popisky)
function hlCenter(it) {
  if (it.poly && it.poly.length) {
    const n = it.poly.length;
    return {
      x: it.poly.reduce((s, q) => s + q.x, 0) / n,
      y: it.poly.reduce((s, q) => s + q.y, 0) / n,
    };
  }
  return { x: (it.x1 + it.x2) / 2, y: (it.y1 + it.y2) / 2 };
}

// --- Zvýrazňovač jako UPRAVITELNÝ obdélník (Oct 2026) --------------------
// poly = 4 rohy ve souřadnicích vrstvy, v pořadí TL, TR, BR, BL (cyklicky).
// Starší zvýrazňovače měly jen x1..y2 → dopočítá se z nich obdélník, takže
// ruka je chytí stejně a první úprava je převede na poly.
function hlQuad(it) {
  if (!it) return null;
  if (it.poly && it.poly.length === 4 && it.poly.every(q => q && q.x != null && q.y != null)) {
    return it.poly.map(q => ({ x: q.x, y: q.y }));
  }
  if (it.x1 == null || it.x2 == null || it.y1 == null || it.y2 == null) return null;
  const x1 = Math.min(it.x1, it.x2), x2 = Math.max(it.x1, it.x2);
  const y1 = Math.min(it.y1, it.y2), y2 = Math.max(it.y1, it.y2);
  return [{ x: x1, y: y1 }, { x: x2, y: y1 }, { x: x2, y: y2 }, { x: x1, y: y2 }];
}
// Zapíše rohy ZPĚT do anotace. Zdroj pravdy je poly (drží se not); x1..y2
// zůstává jen jako hrubý bounding box pro gumu a hit-test.
function hlSetQuad(it, quad) {
  it.poly = quad.map(q => ({ x: q.x, y: q.y }));
  const xs = quad.map(q => q.x), ys = quad.map(q => q.y);
  it.x1 = Math.min(...xs); it.y1 = Math.min(...ys);
  it.x2 = Math.max(...xs); it.y2 = Math.max(...ys);
}
const HL_EDGES = [
  { key: 'top', a: 0, b: 1 },
  { key: 'right', a: 1, b: 2 },
  { key: 'bottom', a: 2, b: 3 },
  { key: 'left', a: 3, b: 0 },
];
// Středy stran + vnější normála — z toho se staví úchytky stran a otočné kolečko.
// Úchytky jsou VNĚ pásu (ne na hraně): u tenkého zvýrazňovače by úchytky na
// hraně pokryly celou plochu a pás by už nešel chytit a posunout.
function hlEdgePoints(it) {
  const q = hlQuad(it);
  if (!q) return [];
  const cx = q.reduce((s, p) => s + p.x, 0) / 4;
  const cy = q.reduce((s, p) => s + p.y, 0) / 4;
  return HL_EDGES.map(e => {
    const a = q[e.a], b = q[e.b];
    const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
    let nx = mx - cx, ny = my - cy;
    const n = Math.hypot(nx, ny) || 1;
    return { key: e.key, x: mx, y: my, nx: nx / n, ny: ny / n, a: e.a, b: e.b };
  });
}
// Otočení čtyřúhelníku kolem středu o úhel delta (radiány)
function hlRotateQuad(quad, center, delta) {
  const cos = Math.cos(delta), sin = Math.sin(delta);
  return quad.map(p => {
    const x = p.x - center.x, y = p.y - center.y;
    return { x: center.x + x * cos - y * sin, y: center.y + x * sin + y * cos };
  });
}
// Tažení za stranu: hýbe se JEN ta strana, protější zůstává na místě.
// Počítá se v lokální soustavě čtyřúhelníku (osa šířky u, osa výšky v), takže
// funguje i na otočené stránce a po otočení pásu kolečkem.
// minSide = nejmenší přípustná šířka/výška (v jednotkách vrstvy) — strana se
// nesmí protáhnout přes protější (obdélník by se převrátil).
function hlResizeQuad(quad, edge, dx, dy, minSide) {
  const c0 = quad[0], c1 = quad[1], c3 = quad[3];
  let ux = c1.x - c0.x, uy = c1.y - c0.y;
  const w = Math.hypot(ux, uy) || 1; ux /= w; uy /= w;
  let vx = c3.x - c0.x, vy = c3.y - c0.y;
  const h = Math.hypot(vx, vy) || 1; vx /= h; vy /= h;
  const dU = dx * ux + dy * uy;
  const dV = dx * vx + dy * vy;
  const q = quad.map(p => ({ x: p.x, y: p.y }));
  let t = 0;
  if (edge === 'top') {
    t = Math.min(dV, h - minSide);
    q[0].x += vx * t; q[0].y += vy * t;
    q[1].x += vx * t; q[1].y += vy * t;
  } else if (edge === 'bottom') {
    t = Math.max(dV, minSide - h);
    q[2].x += vx * t; q[2].y += vy * t;
    q[3].x += vx * t; q[3].y += vy * t;
  } else if (edge === 'left') {
    t = Math.min(dU, w - minSide);
    q[0].x += ux * t; q[0].y += uy * t;
    q[3].x += ux * t; q[3].y += uy * t;
  } else if (edge === 'right') {
    t = Math.max(dU, minSide - w);
    q[1].x += ux * t; q[1].y += uy * t;
    q[2].x += ux * t; q[2].y += uy * t;
  }
  return q;
}

function onLayerDown(e) {
  _logEv('down ' + e.pointerType + ' tool=' + tool.value + ' annot=' + annotMode.value);
  // Uživatel klepl do not → hláška „vyber místo“ splnila účel.
  if (placeHint.value) placeHint.value = '';
  // Vybírání místa pro ZNAČKU (písmeno/číslo záchytného bodu): ťuknutí jen
  // určí místo, text se opíše ručně v panelu. Musí být PŘED anotací i skokem.
  if (mkPickMode.value) {
    pickMarkAt(toLayerCoords(e));
    return;
  }
  // Označení CÍLE skoku (kam po skoku začít hrát): jedno ťuknutí = jedno místo.
  // Musí být PŘED kontrolou annotMode — jinak by ťuknutí spadlo do kreslení.
  if (jumpTargetMode.value) {
    commitJumpTarget(toLayerCoords(e));
    return;
  }
  // Umisťování tlačítka skoku: TAŽENÍ obdélníku (rectangle select) — tlačítko
  // bude přesně tak velké, jak velký obdélník uživatel táhne.
  // Musí být PŘED kontrolou annotMode — jinak by tažení spadlo do kreslení.
  if (jumpPlaceMode.value) {
    const p2 = toLayerCoords(e);
    try { e.currentTarget.setPointerCapture(e.pointerId); } catch (_) { /* starší prohlížeč */ }
    _activePointerId = e.pointerId;
    _lastDownDbg = 'jumpPlace drag ' + e.pointerType;
    // `_lastLayerAt` = „tah právě žije“. Bez toho ho `_staleGuard`, který volá
    // `blockedNav()` z touchstartu na .viewer (touchstart dorazí AŽ po
    // pointerdown), vyhodnotí jako mrtvý a celé tažení hned zruší — přesně
    // proto prstem „při tažení nic nedělo“.
    _lastLayerAt = Date.now();
    _jumpDrag = { from: p2, pointerId: e.pointerId };
    jumpPlacePoints.value = [{ x: p2.x, y: p2.y }];
    jumpDragRect.value = { x: p2.x, y: p2.y, w: 0, h: 0 };
    _prev = p2;
    return;
  }
  // Prvek skoku označený z okna Skoky (Tlačítko / Značka cíle): tažení = posun,
  // ťuknutí mimo = zrušit označení. Běží NEZÁVISLE na nástroji, protože okno
  // Skoky zůstává otevřené a uživatel v něm rovnou mění vzhled.
  if (jumpSel.value) {
    const p3 = toLayerCoords(e);
    const cur = jumpSelOnPage();
    const pageBoxHit = cur && p3.x >= cur.g.x - 6 && p3.x <= cur.g.x + cur.g.w + 6
      && p3.y >= cur.g.y - 6 && p3.y <= cur.g.y + cur.g.h + 6;
    // Tlačítko skoku se NAROVNÁVÁ proti otočení papíru (`.jump-on-btn` má
    // rotate(-rot)), takže při 90°/270° jeho VIDITELNÝ obdélník neodpovídá
    // obdélníku v souřadnicích stránky. Když dotyk rovnou trefil tlačítko
    // (má `pointer-events: auto` a `data-jump-id`), ber to jako zásah —
    // jinak by tažení „chytlo“ tlačítko jen v půlce jeho plochy.
    const onBtnEl = e.target && e.target.closest ? e.target.closest('.jump-on-btn') : null;
    const inside = (cur && onBtnEl && cur.part === 'btn'
      && onBtnEl.dataset.jumpId === String(cur.j.id)) || pageBoxHit;
    if (inside) {
      try { e.currentTarget.setPointerCapture(e.pointerId); } catch (_) { /* starší prohlížeč */ }
      _activePointerId = e.pointerId;
      _lastLayerAt = Date.now();
      if (cur.part === 'btn') {
        const b = cur.j.place;
        // Úchop mimo obdélník = posun celého tlačítka (stejné jako ruka)
        _dragJumpPart = { id: cur.j.id, part: 'btn', from: { x: p3.x, y: p3.y }, snap: { ...b } };
      } else {
        _dragJumpPart = {
          id: cur.j.id, part: 'mark', from: { x: p3.x, y: p3.y },
          snap: { x: cur.j.toMark.x, y: cur.j.toMark.y },
        };
      }
      _logEv('  jumpSel: tažení ' + cur.part);
      _prev = p3;
      return;
    }
    jumpSel.value = null;   // ťuknutí mimo označený prvek
    editingId.value = null;
    return;
  }
  // POZOR: úklid mrtvého tahu musí být PŘED větví `penOnly`. Když se dělal až
  // za ní, první dotek prstu s mrtvým pointerem zůstal na `penOnly` větvi
  // (return) a teprve DRUHÝ dotek se dostal k úklidu — přesně Jan: „první
  // gesto je ignorováno a tužka začne psát až při druhém doteku“.
  // Okno je KRÁTKÉ (STALE_POINTER_MS), protože uživatel začíná nový tah —
  // pero, které právě kreslí, se tím neuvolní (píše průběžné pointermove).
  _staleGuard(STALE_POINTER_MS);
  // OKNO ZNAČEK: klepnutí na značku ji ROVNOU označí a přepne na Ruku — uživatel
  // nemá klikat Ruku a teprve pak na značku (Jan, 21. 11. 2026). Vrstva je kvůli
  // tomu aktivní i s otevřeným oknem; ťuk mimo značky jen zavře nic (nekreslí se,
  // dokud se nepřepne nástroj) a krajové listování prochází dál.
  if (mkPanelOpen.value && !mkPickMode.value) {
    const p0 = toLayerCoords(e);
    const mkHit = pageHits(p0);
    if (mkHit && mkHit.mk) pickMarkForEdit(mkHit);
    return;
  }
  if (!annotMode.value) { _logEv('  down: bez anotace'); return; }
  // Nedokončené označení taktu z předchozího nástroje nesmí ovlivnit další tah.
  if (tool.value !== 'barnumber') { _barDrag = null; barDragRect.value = null; }
  // Pero = kreslení (Jan: „anotace se dělají perem“). Zaznamenáme čas, aby
  // opřená ruka, jejíž touchend dorazí až po tahu perem, neotočila stránku.
  if (e.pointerType === 'pen') markPen();
  // Pen-only mód: dotyk prstem/rukou NEKRESLÍ (palm-rejection) — kreslí jen pero.
  // Listování prstem v anotaci řeší touch obsluha na .viewer (onTouchStart/End),
  // která pozná, že pero zrovna kreslí, přes _activePointerId.
  // VÝJIMKA — režim Ruka (Upravit): tam se nic nekreslí, prstem se jen chytá
  // a posouvá hotový objekt. Blokovat dotyk tady znamenalo, že na tabletu
  // nešlo prstem uchopit zvýrazňovač (ani text) a posunout ho; dlaňová
  // ochrana chrání jen psaní, ne přesun. Aby dlaň nemohla omylem odtáhnout
  // objekt, pouští se dotyk jen když (a) není dlaňový (poloměr > 50 px jako
  // v isPalmTouch) a (b) pero právě nepíše (PEN_GUARD_MS od posledního tahu
  // perem). POZOR: nedívat se na `blockedNav()` — ten počítá i poslední
  // DOTYK, takže „klepni na objekt a hned ho táhni" (dvě gesta půl sekundy
  // po sobě) se zahodilo a objekt nešel posunout (naměřeno sondou
  // probe-hl-finger.py).
  if (penOnly.value && e.pointerType !== 'pen') {
    const palm = Math.max(e.width || 0, e.height || 0) > 50;
    const penWriting = Date.now() - _lastPenAt < PEN_GUARD_MS;
    const grabInEdit = tool.value === 'edit' && !palm && !penWriting;
    // DRUHÁ VÝJIMKA — Čísla taktů: tahem se nic nekreslí, jen se označí takt
    // nebo systém a vloží se hotové číslo. Jan (Nov 2026): „Obdélník pro
    // označení by bylo dobré zpřístupnit i pro prst.“ Dlaň (poloměr > 50 px)
    // zůstává zablokovaná, ať se obdélník neudělá omylem opřenou rukou.
    // U čísel taktů se nic nekreslí — prst smí ťuknout i chvíli po peru
    // (jinak by „píšu perem, pak ťuknu prstem na roh systému“ tiše nic nedělalo).
    const barBoxByFinger = (tool.value === 'barnumber' || tool.value === 'barpick') && !palm;
    // TŘETÍ VÝJIMKA — obdélníky TAŽENÉM (startovní tlačítko skoku, zvýrazňovač
    // v režimu „Tažením“): nic se nekonceptualizuje jako psaní, jen se vybere
    // plocha, takže to musí jít i prstem (Jan, Dec 2026: „U Skoku to nefunguje.
    // Při tažení se nic neděje.“ — prst blokoval režim Jen pero).
    // Dlaň zůstává zablokovaná a pero těsně po psaní taky.
    const jumpBoxByFinger = jumpPlaceMode.value && !palm;
    const hlBoxByFinger = tool.value === 'highlighter' && hlMode.value === 'drag' && !palm && !penWriting;
    if (!grabInEdit && !barBoxByFinger && !jumpBoxByFinger && !hlBoxByFinger) { _logEv('  down: penOnly blok'); return; }
  }
  // V ANOTACI se přes okraje LISTUJE TLAČÍTKY, ne klepnutím — kraj tedy patří
  // psaní poznámek i pro prst (Jan: „v anotačním režimu nejsou vidět klikací
  // oblasti, ale poznámky tam psát nejdou“). Dřív se dotyk v okrajovém pruhu
  // zahodil bez toho, aby cokoli udělal.
  // Zaseknutý pointer z tahu, který NIKDY nedostal pointerup (pero odjelo
  // z dosahu tabletu), se pouští UŽ TADY a KRÁTKÝM oknem. `blockedNav()` volá
  // _staleGuard() s dlouhým PEN_GUARD_MS, takže do prvního dotyku prstu byl
  // „ještě živý“ a první dotek se zahodil — Jan: „první gesto je ignorováno
  // a tužka začne psát až při druhém doteku“. Uživatel začal NOVÝ tah, takže
  // ten starý je mrtvý, i když je mu jen 250 ms.
  _staleGuard(STALE_POINTER_MS);
  if (_activePointerId !== null) { _lastDownDbg = 'blok: jiný tah'; return; } // už kreslí jiný tah (např. druhá ruka)
  // Prstem se (s vypnutým „jen pero“) taky kreslí → po takovém tahu chvíli
  // nelistovat, aby dokončení tahu neotočilo stránku.
  if (e.pointerType === 'touch') _lastTouchStrokeAt = Date.now();
  // Pero začíná kreslit. Když v tu chvíli běží dotykový tah (opřená ruka),
  // označíme ho — jeho dokončení NESMÍ otočit stránku (na reálném tabletu
  // může touchend dorazit až po tahu perem).
  if (_touchStart) _penDrewDuringTouch = true;
  _activePointerId = e.pointerId;
  // ČAS STARTU TAHU PRO VŠECHNY NÁSTROJE. `_staleGuard()` posuzuje živý tah
  // podle `_lastLayerAt`, a to se dřív plnilo JEN v `onLayerMove` a v tužkové
  // větvi. U textu/dynamiky/značky se tedy tah, který jen čeká na dialog,
  // tvářil jako mrtvý: první `touchstart` (→ `blockedNav()` → `_staleGuard()`)
  // zavolal `resetGestureState()`, což zahodilo `activeItem` i `_activePointerId`
  // a `pointerup` pak spadl do větve „bez activeItem“ — vstup se vůbec
  // neotevřel (Jan: „při ručním režimu nelze vložit značky ani dynamiku,
  // ani text“). Naměřeno sondou scripts/probe-manual-insert.py.
  _lastLayerAt = Date.now();
  const p = toLayerCoords(e);
  _lastDownDbg = 'start tahu ' + e.pointerType + ' nástroj=' + tool.value;

  // Režim "Upravit": vybrat prvek na daném místě a připravit k přetažení
  if (tool.value === 'edit') {
    // Explicitní pointer capture pro CELÝ režim Ruka. Bez něj prohlížeč při
    // tažení přes plovoucí panel (nástroje, lišta) pošle na vrstvu
    // `pointerleave` a tah se UTRHNE v půlce — naměřeno u tažení za úchytku
    // zvýrazňovače: pás se posunul jen o 7,5 px a dál nic. S capture zůstávají
    // pointermove u vrstvy až do zvednutí prstu/pera.
    try { e.currentTarget.setPointerCapture(e.pointerId); } catch (_) { /* starší prohlížeč */ }
    // Tažení za tlačítko skoku (má uložené umístění) — přesun celého obdélníku
    const jHit = jumpAtPoint(p);
    if (jHit) {
      _dragJump = jHit.j;
      _dragJumpFrom = { x: p.x, y: p.y };
      _dragJumpSnap = { ...jHit.j.place };
      editingId.value = null;
      _prev = p;
      return;
    }
    _dragJump = null;
    // Úchytky zvýrazňovače mají PŘEDNOST před tažením celého pásu — jinak by
    // tažení za okraj posouvalo celý pás a rozměr by nešel změnit.
    const hlHit = hlHandleAt(p);
    if (hlHit && editingAnnot.value) {
      const c = hlQuadCenter(editingAnnot.value) || p;
      _hlEdit = {
        it: editingAnnot.value,
        mode: hlHit.mode,
        edge: hlHit.edge,
        quad: hlQuad(editingAnnot.value),
        center: c,
        from: { x: p.x, y: p.y },
        angle0: Math.atan2(p.y - c.y, p.x - c.x),
        pushed: false,
      };
      _dragAnnot = null; _dragFrom = null; _dragSnap = null;
      _prev = p;
      return;
    }
    const hit = pageHits(p);
    if (hit) {
      editingId.value = hit.id;
      _dragAnnot = hit;
      _dragFrom = { x: p.x, y: p.y };
      // Snapshot geometrie, aby se celý prvek přesunul jedním delta posunem
      _dragSnap = JSON.parse(JSON.stringify(hit));
      _dragMoved = false; _dragOff = false; _dragPushed = false;
    } else if (editingAnnot.value) {
      // NIC pod prstem, ale NĚCO je označené → hýbe se OZNAČENÝM prvkem
      // odkudkoli (Jan, Nov 2026: „kliknu na číslo taktu, uhnu prstem kus
      // vedle, abych na číslo viděl, a tam začnu prstem hýbat“). Bez toho se
      // prst musel trefit přesně na prvek, který pod ním nebyl vidět.
      // Prosté ťuknutí (bez pohybu) označení ZRUŠÍ — viz onLayerUp.
      _dragAnnot = editingAnnot.value;
      _dragFrom = { x: p.x, y: p.y };
      _dragSnap = JSON.parse(JSON.stringify(toRaw(editingAnnot.value)));
      _dragMoved = false; _dragOff = true; _dragPushed = false;
    } else {
      editingId.value = null;
      _dragMoved = false; _dragOff = false; _dragPushed = false;
    }
    _prev = p;
    return;
  }

  const pen = tool.value === 'highlighter';
  const w = pen ? annotSize.value * 2 : annotSize.value;

  // Klín (crescendo / decrescendo): sbírání 3 bodů klepnutím → vygeneruje zobák.
  if (tool.value === 'crescendo' || tool.value === 'decrescendo') {
    // Reset pointeru ZA KAŽDÝ klik — guard na začátku by jinak zablokoval
    // 2. a 3. bod (pointer zůstal „aktivní" z předchozího kliku).
    _activePointerId = null;
    wedgePoints.value.push({ x: p.x, y: p.y });
    if (wedgePoints.value.length === 3) {
      const [a, b, c] = wedgePoints.value;
      // Crescendo: špička = a, dvě ramena = a→b a a→c.
      // Decrescendo: špička = c, dvě ramena = c→a a c→b.
      const tip = tool.value === 'crescendo' ? a : c;
      const r1  = tool.value === 'crescendo' ? b : a;
      const r2  = tool.value === 'crescendo' ? c : b;
      const it = {
        id: crypto.randomUUID(), page: currentPage.value,
        tool: tool.value, color: annotColor.value,
        opacity: annotOpacity.value / 100,
        width: Math.max(1, Math.round(annotSize.value)), // tloušťka zobáčku = vybraná velikost tužky
        x1: tip.x,
        // Hrot vertikálně na střed mezi konci ramen (konce jsou už vodorovně
        // nad sebou z předchozí úpravy → hrot tak sedí přímo doprostřed).
        y1: (r1.y + r2.y) / 2,
        x2: r1.x, y2: r1.y,
        x3: r1.x, y3: r2.y,
      };
      wedgePoints.value = [];
      pushHistory();
      annotations.value.items.push(it);
      saveAnnotations();
    }
    // Reset pointer, aby další klik (další bod/klín) prošel guardem
    // (_activePointerId by jinak zůstal nastavený z prvního kliknutí a blokoval).
    _activePointerId = null;
    _prev = p;
    return;
  }

  // Zvýrazňovač: sběr bodů klepnutím. Způsob 'three' = 3 body (levý spodní, levý
  // horní, vpravo), 'rect' = 2 body (levý a pravý okraj) + nastavená výška,
  // 'free' = volné kreslení (propadne dolů do tahu jako tužka).
  // POZOR: obdélník se počítá v souřadnicích OBRAZOVKY, ne otočené vrstvy.
  // Vrstva se otáčí s papírem, takže obdélník zarovnaný podle vrstvy je na
  // obrazovce nakloněný o úhel rotace — Jan: „zvýrazňovač se po rotaci chová
  // zvláštně, jak kdyby byl z kopce; měl by být stále naprosto vodorovně."
  // Uživatel klepá body vodorovně se čtečkou, proto se obdélník staví tam
  // a do vrstvy se uloží jako čtyřúhelník (aby zůstal přilepený k notám).
  if (tool.value === 'highlighter' && hlMode.value !== 'free') {
    // TAŽENÍ OBDÉLNÍKU (režim 'drag'): prst táhne z rohu do rohu a zvýraznění
    // bude přesně ta plocha. Nahradilo původní sběr tří bodů klepnutím.
    if (hlMode.value === 'drag') {
      try { e.currentTarget.setPointerCapture(e.pointerId); } catch (_) { /* starší prohlížeč */ }
      _activePointerId = e.pointerId;
      _lastLayerAt = Date.now();   // viz poznámka u tažení skoku (touchstart → _staleGuard)
      _hlDrag = { from: { x: p.x, y: p.y, cx: e.clientX, cy: e.clientY }, pointerId: e.pointerId };
      hlPoints.value = [{ x: p.x, y: p.y, cx: e.clientX, cy: e.clientY }];
      _prev = p;
      return;
    }
    _activePointerId = null;   // guard by jinak zablokoval 2. a 3. klik
    hlPoints.value.push({ x: p.x, y: p.y, cx: e.clientX, cy: e.clientY });
    const need = hlMode.value === 'rect' ? 2 : 3;
    if (hlPoints.value.length >= need) {
      const corners = hlMode.value === 'rect'
        ? hlRectCorners(hlPoints.value.slice(0, 2), hlRectHeight.value)
        : hlCorners(hlPoints.value);
      if (corners) {
        const xs = corners.map(c => c.x), ys = corners.map(c => c.y);
        const it = {
          id: crypto.randomUUID(), page: currentPage.value,
          tool: 'highlighter', color: annotColor.value,
          opacity: 1,
          width: Math.max(1, Math.round(annotSize.value)),
          poly: corners,               // čtyřúhelník ve souřadnicích vrstvy
          x1: Math.min(...xs), y1: Math.min(...ys),
          x2: Math.max(...xs), y2: Math.max(...ys),   // bounding box (hledání, guma)
        };
        // POZOR na pořadí: historie se musí uložit PŘED vložením anotace.
        // Dřív to bylo obráceně, takže snapshot už zvýraznění obsahoval a „zpět"
        // nemělo co vrátit — Jan: „je potřeba ho kliknout několikrát, než anotace
        // zmizí. Nebo nezmizí vůbec." Stejné pořadí jako u ostatních nástrojů.
        pushHistory();
        annotations.value.items.push(it);
        saveAnnotations();
      } else if (hlMode.value === 'rect') {
        showToast('Body jsou příliš blízko u sebe — klepni levý a pravý okraj dál od sebe', 3500);
      }
      hlPoints.value = [];
    }
    _activePointerId = null;
    _prev = p;
    return;
  }

  // LUPA na vytištěná čísla: klepnutím se hledá číslo v textové vrstvě PDF —
  // nic se nekreslí, jen se přidá skrytý index pro skok na takt. MUSÍ být PŘED
  // `isTextAnnot(...)`, protože 'barpick' mezi textové nástroje nepatří a jinak
  // by propadl do tužkové větve a vytvořil tah.
  if (barSelArmed.value) {
    _activePointerId = null;
    const hit = pageHits(p);
    if (hit && hit.barNum) {
      editingId.value = hit.id;
      // REŽIM ZŮSTÁVÁ ZAPNUTÝ (Jan, listopad 2026): dřív se po výběru indexu
      // sám vypl a po každém smazaném čísle ho uživatel musel znovu zapínat.
      // Vypíná se jen ručně tlačítkem Výběr, nebo přepnutím jiného nástroje.
      showToast('Vybrán index ' + (hit.text || '?') + ' — lišta dole má Smazat; klepni na další číslo', 4000);
    } else {
      editingId.value = null;
      showToast('Tady žádné číslo taktu není — klepni přímo na číslo', 4000);
    }
    _prev = p;
    return;
  }
  // Režim „Dočíslovat systém“: klepnutí jen změří pás a doplní čísla.
  if (barFillArmed.value) {
    _activePointerId = null;
    barFillArmed.value = false;
    fillSystemAt(p).catch(() => {});
    _prev = p;
    return;
  }
  if (tool.value === 'barpick') {
    _activePointerId = null;
    pickPrintedBarNumber(p, e && e.pointerType, e).catch(() => {});
    _prev = p;
    return;
  }

  // Text / dynamika / značka / nota: umístění na stránku (vytvoří se po uvolnění)
  if (isTextAnnot(tool.value)) {
    // ČÍSLA TAKTŮ: neklade se hned při doteku. Tažením se označí takt/systém
    // a číslo se doplní do jeho levého horního rohu — díky tomu sedí číslo vůči
    // osnově pokaždé stejně (dřív přistálo přesně pod prstem, takže bylo
    // pokaždé jinde). Klepnutí bez tažení položí číslo tam, kam se kleplo.
    if (tool.value === 'barnumber') {
      // VKLÁDÁ SE JEN SE ZAPNUTÝM PŘEPÍNAČEM „Vkládat“ (Jan, listopad 2026).
      // Otevřené okno čísel samo do not nesahá — dřív se číslo vložilo každým
      // dotykem a uživatel o tom ani nevěděl.
      if (!barInsertArmed.value) {
        _activePointerId = null;
        showToast('Vkládání je vypnuté — zapni „Vkládat“ v okně čísel', 4000);
        _prev = p;
        return;
      }
      try { e.currentTarget.setPointerCapture(e.pointerId); } catch (_) { /* starší prohlížeč */ }
      _barDrag = { from: p, pointerId: e.pointerId };
      barDragRect.value = null;
      _prev = p;
      return;
    }
    // Nová nota začíná NEZRCADLENÁ — zrcadlení je vlastnost jedné noty, ne skladby
    // (na rozdíl od velikosti, ta se pamatuje). Drží to `noteFlipX/Y` z dialogu.
    if (tool.value === 'note') {
      noteFlipX.value = false; noteFlipY.value = false; noteDotDraft.value = false;
      // Linky patří jedné notě — nová nota začíná bez nich.
      noteLedgersDraft.value = 0; noteLedgerSideDraft.value = 'down'; noteLedgerGapDraft.value = false;
      // Dialog otevírá s ČTVRŤOVOU notou předvybranou. Dřív začínal na prázdném
      // klíči a „Uložit“ pak narazil na kontrolu neznámé noty, tiše se vrátil
      // a OKNO ZŮSTALO OTEVŘENÉ — vypadalo to, že tlačítko nereaguje
      // (Jan, Nov 2026: „po kliknutí na uložit se nic neděje, okno nezmizí“).
      annotTextDraft.value = notePresetKey.value || 'ctvrt_h';
    }
    activeItem.value = {
      id: crypto.randomUUID(), page: currentPage.value,
      tool: tool.value,
      // Text má vlastní barvu (volenou v dialogu) — pero kreslí jinam, ale barva
      // textu se nastavuje tam, kde i velikost (Jan, Oct 2026).
      color: tool.value === 'text' ? textColor.value : annotColor.value,
      opacity: annotOpacity.value / 100,
      // Text i NOTA si nesou VLASTNÍ velikost (zvolenou před vložením, viz
      // textSize / noteSize); dynamika/značka zůstává na velikosti od voliče tužky.
      // Nota potřebuje vlastní číslo, protože musí sedět na osnovu v notách.
      size: tool.value === 'text' ? textSize.value
          : tool.value === 'note' ? noteSize.value
          : Math.max(14, 20 + annotSize.value * 3),
      // Rámeček kolem textu (hranatý, stejnou barvou, do čtverce) — volba z dialogu.
      border: tool.value === 'text' ? textBorder.value : false,
      borderWidth: tool.value === 'text' ? textBorderWidth.value : undefined,
      borderStyle: tool.value === 'text' ? textBorderStyle.value : undefined,
      // Zrcadlení nese jen nota (viz noteFlipX/Y a toggleFlip).
      flipX: tool.value === 'note' ? noteFlipX.value : undefined,
      flipY: tool.value === 'note' ? noteFlipY.value : undefined,
      dot: tool.value === 'note' ? false : undefined,
      x: p.x, y: p.y, text: '',
      pending: true,   // po uvolnění otevře vstup
    };
    _prev = p;
    return;
  }

  // Guma: jako tah, ale po uvolnění se anotace přes které přejede smažou.
  // Šířka kopíruje vybranou velikost tužky (stejně jako tužka).
  if (tool.value === 'eraser') {
    activeItem.value = {
      id: crypto.randomUUID(), page: currentPage.value,
      tool: 'eraser', color: 'none',
      opacity: 1,
      // `width` je průměr (kreslí se jím kolečko kurzoru, poloměr = width / 2).
      width: Math.max(2, eraserSize.value) * 2,
      points: [p],
    };
    _prev = p;
    return;
  }

  // Tužka / zvýraznění: tah s body
  activeItem.value = {
    id: crypto.randomUUID(), page: currentPage.value,
    tool: tool.value,
    // Zvýrazňovač kreslený volnou rukou se ukládá jako TAH (free), ne jako
    // čtyřúhelník — jinak by ho vykreslování i guma braly jako obdélník.
    ...(tool.value === 'highlighter' ? { free: true } : {}),
    // Zvýrazňovač už není poloprůhledný ('80') — výraznost řeší sytý odstín
    // + mix-blend-mode: multiply, takže noty pod ním zůstanou čitelné.
    color: annotColor.value,
    opacity: pen ? 1 : annotOpacity.value / 100,
    width: w,
    points: [p],
  };
  _prev = p;
}
// Listování prstem během anotačního režimu zajišťuje touch obsluha .viewer —
// pero kreslí (blokuje swipe přes _activePointerId), prst listuje.
// _penDrewDuringTouch: během dotyku pero kreslilo → dotyk nesmí listovat.
let _penDrewDuringTouch = false;
let _prev = null;
let _activePointerId = null;
let _lastLayerAt = 0;   // čas posledního pohybu na anotační vrstvě (viz _staleGuard)
let _dragAnnot = null;
// Tažení tlačítka skoku po notách (režim Ruka) — aby si uživatel doladil umístění
let _dragJump = null, _dragJumpFrom = null, _dragJumpSnap = null;   // prvek přetahovaný v režimu Upravit (ruka)
// Prvek skoku označený z okna Skoky a tažený po notách (bez ohledu na nástroj):
// { id, part:'btn'|'mark', from:{x,y}, snap: {...} }
let _dragJumpPart = null;
let _dragFrom = null;    // výchozí bod přetažení (x,y)
let _dragSnap = null;    // snapshot geometrie prvku na začátku přetažení
// Přesun označeného prvku: rozlišení ťuknutí vs. tah. Ťuknutí (bez pohybu)
// označení ZRUŠÍ, tah prvkem hýbe — i když prst není přímo na prvku.
let _dragMoved = false;  // prst už ušel práh → opravdu se táhne
let _dragOff = false;    // tah začal MIMO prvek (hýbe se vybraným)
let _dragPushed = false; // historie už uložena pro tenhle tah
// Rozpracovaná úprava zvýrazňovače (tažení za úchytku strany / otočným kolečkem).
// Drží snapshot čtyřúhelníku — nové rohy se vždy počítají z něj, ne z minulého
// snímku, aby se zaokrouhlovací chyba nekumulovala.
let _hlEdit = null;
// Diagnostický hook pro sondy (window.__navdbg) — JEN ve vývojovém režimu,
// do produkčního bundle se nedostane (import.meta.env.DEV je při buildu false).
// `lastDown`/`lastUp` = kterou větví se klepnutí na vrstvu rozhodlo. Bez toho
// se „klepnutí nic neudělá“ hledá jen čtením kódu (každá větev má vlastní return).
let _lastDownDbg = '', _lastUpDbg = '';
// ÚPLNÝ log rozhodnutí (jen DEV) — „klepnutí nic neudělá“ se jinak hledá čtením
// kódu, protože každá větev má vlastní `return`.
let _evLog = [];
function _logEv(tag) {
  if (!import.meta.env.DEV) return;
  _evLog.push(tag);
  if (_evLog.length > 60) _evLog.shift();
}
if (import.meta.env.DEV && typeof window !== 'undefined') {
  window.__navdbg = () => ({
    activePointerId: _activePointerId,
    penAgo: _lastPenAt ? Date.now() - _lastPenAt : null,
    touchStrokeAgo: _lastTouchStrokeAt ? Date.now() - _lastTouchStrokeAt : null,
    palmIn: _palmUntil ? _palmUntil - Date.now() : null,
    penDrewDuringTouch: _penDrewDuringTouch,
    annotMode: annotMode.value,
    jumpPlaceMode: jumpPlaceMode.value,
    editingId: editingId.value,
    tool: tool.value,
    touchStart: _touchStart ? { edge: _touchStart.edge, age: Date.now() - _touchStart.t } : null,
    annotCount: annotations.value.items.length,
    refW: refW.value, refH: refH.value,
    activeStroke: !!activeItem.value,
    page: currentPage.value,
    lastDown: _lastDownDbg,
    lastUp: _lastUpDbg,
    evLog: _evLog,
    editingAnnotationId: editingAnnotationId.value,
    blocked: (_activePointerId !== null)
      || (Date.now() - _lastPenAt < PEN_GUARD_MS)
      || (Date.now() - _lastTouchStrokeAt < PEN_GUARD_MS),
  });
  // Stav cache stránek — sonda potřebuje vidět, jestli po listování nezůstala
  // v `preRendered` stránka bez platné bitmapy (přesně to dělalo bílou stránku).
  window.__pageCacheDbg = () => {
    const pages = {};
    for (const [k, v] of cached) {
      const rec = preRendered.get(k);
      pages[k] = {
        w: v.width, h: v.height,
        ready: !!(rec && rec.canvas === v && rec.w === Math.round(v.width / (window.devicePixelRatio || 1))),
        pending: renderPromises.has(k),
        task: renderTasks.has(k),
      };
    }
    return {
      page: currentPage.value,
      sizes: pages,
      pending: [...renderPromises.keys()],
      tasks: [...renderTasks.keys()],
      preRenderedKeys: [...preRendered.keys()],
    };
  };
}
let _eraserHistoryPushed = false; // aby guma uložila history jen jednou za tah

// --- Uklizení stavu gest (listování) --------------------------------------
// PROČ TO EXISTUJE (Jan, Oct 2026: „při anotačním režimu přestane fungovat
// listování stránek. Funguje to, ale po určité době nebo akci se to sekne a pak
// už listovat nejde.“):
//
// `blockedNav()` vypíná listování, dokud je `_activePointerId !== null`.
// Uvolňuje se VÝHRADNĚ v `onLayerUp`, který je navěšený jen na `.annot-layer`
// (`@pointerup` / `@pointercancel`). Ale:
//   * `.annot-layer:not(.active) { pointer-events: none }` → jakmile se vrstva
//     schová (vypnutí anotačního režimu, jiný panel, přechod skladby), `pointerup`
//     na ni NEDORAZÍ a pointer zůstane viset;
//   * totéž při zrušeném tahu (OS si vezme pero, pero opustí obrazovku, dotyk
//     zruší jiný prvek) — vrstva nedostane ani `pointercancel`.
// Naměřeno (scripts/probe-stuck-pointer-proof.py): po jednom nedokončeném tahu
// zůstal `_activePointerId = 4242`, `blocked = true` a listování bylo mrtvé
// natrvalo — dokonce i po vypnutí a znovuzapnutí anotačního režimu.
//
// Řešení: jedna funkce, která stav uklidí, + zapojení na KAŽDOU cestu, kde
// může pero/pointer zmizet. Navíc `_staleGuard()` v `blockedNav()` jako pojistka
// pro cesty, které by na uklizení zapomněly.
function resetGestureState() {
  _activePointerId = null;
  _penDrewDuringTouch = false;
  _touchStart = null;
  _pinch = null;
  _rot3 = null;
  _dragAnnot = null; _dragFrom = null; _dragSnap = null;
  _dragMoved = false; _dragOff = false; _dragPushed = false;
  _hlEdit = null;
  _dragJump = null; _dragJumpFrom = null; _dragJumpSnap = null;
  _dragJumpPart = null;
  _jumpDrag = null; jumpDragRect.value = null;
  _hlDrag = null;
  _prev = null;
  activeItem.value = null;
  _lastLayerAt = 0;
  // POZOR: guardy na ČAS (_lastPenAt, _lastTouchStrokeAt, _palmUntil) se tu
  // záměrně NEnulují — kdyby se nulovaly, opřená ruka se zpožděným touchendem
  // by zase začala listovat (naměřeno jako regrese u dlaňové ochrany).
}
// Mrtvý tah se pozná podle ČASU, ne podle `:hover`.
// POZOR (naměřeno, Jan Oct 2026): `:hover` je na dotykovém zařízení na vrstvě
// PRAVDIVÝ, takže guard „uvolni, jen když není hover“ neuvolnil NIKDY a listování
// bylo mrtvé od prvního dotyku. Proto se aktivní pointer posuzuje oknem: dokud
// od poslední události na vrstvě uplynulo méně než PEN_GUARD_MS, tah žije;
// jinak je to mrtvý tah (nedoručený pointerup) a uvolní se.
function _staleGuard(maxAge = PEN_GUARD_MS) {
  if (_activePointerId === null) return;
  if (Date.now() - _lastLayerAt < maxAge) return;   // tah se nedávno hýbal → žije
  resetGestureState();
}

function isStroke(it) {
  if (!it) return false;
  if (it.tool === 'pencil') return true;
  // Zvýrazňovač kreslený volnou rukou (free) JE tah. Starší uložené zvýrazňovače
  // bez poly a bez x1 byly taky tahy — berou se jako tah i po načtení.
  return it.tool === 'highlighter'
    && (it.free || (Array.isArray(it.points) && it.points.length && !it.poly && it.x1 == null));
}
function isText(it) {
  return it && it.tool === 'text';
}
function isFreehand() {
  return tool.value === 'pencil' || tool.value === 'highlighter';
}
function onLayerMove(e) {
  _lastLayerAt = Date.now();   // viz _staleGuard — živý tah se pozná podle pohybu
  // Tažení obdélníku pro tlačítko skoku (rectangle select)
  if (_jumpDrag && _jumpDrag.pointerId === e.pointerId) {
    const p2 = toLayerCoords(e);
    jumpPlacePoints.value = [_jumpDrag.from, p2];
    jumpDragRect.value = jumpRectBox(_jumpDrag.from, p2);
    _prev = p2;
    return;
  }
  // Tažení obdélníku zvýrazňovače: náhled roste pod prstem
  if (_hlDrag && _hlDrag.pointerId === e.pointerId) {
    const p2 = toLayerCoords(e);
    hlPoints.value = [_hlDrag.from, { x: p2.x, y: p2.y, cx: e.clientX, cy: e.clientY }];
    _prev = p2;
    return;
  }
  // Prvek skoku označený z okna Skoky — posun tlačítka i značky cíle
  if (_dragJumpPart) {
    if (_activePointerId !== null && e.pointerId !== _activePointerId) return;
    const p2 = toLayerCoords(e);
    const d = _dragJumpPart;
    const dx = Math.round(p2.x - d.from.x), dy = Math.round(p2.y - d.from.y);
    const j = jumps.value.find(x => x.id === d.id);
    if (j && d.part === 'btn' && d.snap) {
      j.place = { ...d.snap, x: d.snap.x + dx, y: d.snap.y + dy };
    } else if (j && d.part === 'mark' && j.toMark) {
      j.toMark = { ...j.toMark, x: d.snap.x + dx, y: d.snap.y + dy };
      // náhled v panelu držet v synchronu, ať se po uložení neposune jinam
      if (jumpToMark.value) {
        jumpToMark.value = { page: jumpToMark.value.page, x: j.toMark.x, y: j.toMark.y };
      }
    }
    _prev = p2;
    return;
  }
  // Režim "Upravit": přetahování tlačítka skoku po notách
  if (tool.value === 'edit' && _dragJump && _dragJumpSnap) {
    const p2 = toLayerCoords(e);
    const s = _dragJumpSnap;
    _dragJump.place = {
      x: Math.round(s.x + (p2.x - _dragJumpFrom.x)),
      y: Math.round(s.y + (p2.y - _dragJumpFrom.y)),
      w: s.w, h: s.h,
    };
    _prev = p2;
    return;
  }
  // Režim "Upravit": tažení za úchytku zvýrazňovače = změna rozměru / otočení
  if (tool.value === 'edit' && _hlEdit) {
    if (_activePointerId !== e.pointerId) return;
    const ed = _hlEdit;
    const p = toLayerCoords(e);
    // Historie se ukládá až při PRVNÍM pohybu — klepnutí na úchytku bez tažení
    // tak nezanechá prázdný krok v "zpět".
    if (!ed.pushed) { pushHistory(); ed.pushed = true; }
    if (ed.mode === 'rotate') {
      const a1 = Math.atan2(p.y - ed.center.y, p.x - ed.center.x);
      hlSetQuad(ed.it, hlRotateQuad(ed.quad, ed.center, a1 - ed.angle0));
    } else {
      hlSetQuad(ed.it, hlResizeQuad(ed.quad, ed.edge,
                                    p.x - ed.from.x, p.y - ed.from.y, hlMinSide.value));
    }
    _prev = p;
    return;
  }
  // Režim "Upravit": přetahování vybraného prvku (text, dynamika, tah, klín)
  if (tool.value === 'edit' && _dragAnnot) {
    if (_activePointerId !== e.pointerId) return;
    const p = toLayerCoords(e);
    const dx = p.x - _dragFrom.x;
    const dy = p.y - _dragFrom.y;
    const it = _dragAnnot;
    const s = _dragSnap;
    // Práh: dokud prst neujde ~6 px NA OBRAZOVCE, je to ťuknutí, ne tah —
    // prvek se ani nehne (jinak se „klik“ o půl pixelu posune) a označení
    // se na konci zruší. Teprve za prahem se začne hýbat a uloží se historie
    // (dřív se u přesunu historie neukládala vůbec → „zpět“ nepřesunovalo).
    if (!_dragMoved) {
      if (Math.hypot(dx, dy) * layerPx.value < 6) { _prev = p; return; }
      _dragMoved = true;
      if (!_dragPushed) { pushHistory(); _dragPushed = true; }
    }
    if (isTextAnnot(it)) {
      it.x = s.x + dx; it.y = s.y + dy;
    } else if (isStroke(it)) {
      it.points = s.points.map(pt => ({ x: pt.x + dx, y: pt.y + dy }));
    } else if (it.tool === 'crescendo' || it.tool === 'decrescendo') {
      it.x1 = s.x1 + dx; it.y1 = s.y1 + dy;
      it.x2 = s.x2 + dx; it.y2 = s.y2 + dy;
      it.x3 = s.x3 + dx; it.y3 = s.y3 + dy;
    } else if (it.tool === 'highlighter') {
      // Čtyřúhelník zvýrazňovače se posouvá celý (i jeho bounding box)
      if (it.poly) it.poly = s.poly.map(q => ({ x: q.x + dx, y: q.y + dy }));
      it.x1 = s.x1 + dx; it.y1 = s.y1 + dy;
      it.x2 = s.x2 + dx; it.y2 = s.y2 + dy;
    }
    _prev = p;
    return;
  }
  if (tool.value === 'barnumber' && _barDrag) {
    if (_barDrag.pointerId !== e.pointerId) return;
    const p2 = toLayerCoords(e);
    _barDrag.to = p2;
    barDragRect.value = barDragBox(_barDrag.from, p2);
    _prev = p2;
    return;
  }
  if (!activeItem.value) return;
  if (_activePointerId !== e.pointerId) return; // jiný prvek (druhá ruka) — nekreslit
  const p = toLayerCoords(e);
  const prev = _prev;
  // Text / dynamika / značka / nota: jen sledovat, dokud neuvolníme (pozice se nastaví na up)
  if (isTextAnnot(tool.value)) {
    activeItem.value.x = p.x; activeItem.value.y = p.y;
    _prev = p;
    return;
  }
  // Guma: okamžitá zpětná vazba jako u tužky. Každý snímek maže JEN ten
  // nový úsek dráhy (minulý bod → aktuální), jemně subdividovaný, takže
  // mazání je plynulé a přesně v poloměru kolečka — ne trhané, nepřemazává.
  if (tool.value === 'eraser') {
    const hadPrev = !!prev;
    // NASTAV _prev VŽDY (i když je posun menší než 1px)! Bug: předtím se
    // při posunu<1px _prev NEaktualizoval, ale seg se konstruoval z něj →
    // guma se opakovaně dívala na starý segment a mazala desítky bodů
    // mimo rozsah kolečka.
    let effectivePrev = prev;
    if (!hadPrev || Math.abs(p.x - prev.x) > 1 || Math.abs(p.y - prev.y) > 1) {
      activeItem.value.points.push(p);
      _prev = p;
      effectivePrev = prev;
    } else {
      // posun < 1px — segment je nulový, nemazat
      _prev = p;
      effectivePrev = null;
    }
    // jen poslední segment (effectivePrev → p) = nový kus dráhy pro tento snímek
    const seg = effectivePrev
      ? [{ x: effectivePrev.x, y: effectivePrev.y }, { x: p.x, y: p.y }]
      : [{ x: p.x, y: p.y }];
    // jemně subdividovat, aby rychlý pohyb neroztrhal stopu a nevynechal mezery
    const fine = [];
    for (let i = 0; i < seg.length - 1; i++) {
      const a = seg[i], b = seg[i + 1];
      const d = Math.hypot(b.x - a.x, b.y - a.y);
      const n = Math.max(1, Math.ceil(d / 4));
      for (let s = 0; s < n; s++) fine.push({ x: a.x + (b.x - a.x) * s / n, y: a.y + (b.y - a.y) * s / n });
    }
    fine.push(seg[seg.length - 1]);
    const eraserR = Math.max(2, activeItem.value.width || 4) / 2; // poloměr (width = průměr)
    applyErase(fine, eraserR);
    return;
  }
  // Tužka / zvýraznění: přidat body
  if (!prev || Math.abs(p.x - prev.x) > 1 || Math.abs(p.y - prev.y) > 1) {
    activeItem.value.points.push(p); _prev = p;
  }
}
function onLayerUp(e) {
  _logEv('up ' + (e && e.pointerType) + ' activePtr=' + _activePointerId + ' item=' + !!activeItem.value);
  // `pointerleave` NESMÍ ukončit rozpracované tažení v režimu Ruka — jinak se
  // přesun/změna rozměru utrhne ve chvíli, kdy prst přejede přes plovoucí panel.
  // (Pointer capture v onLayerDown dělá totéž; tohle je pojistka.)
  if (e && e.type === 'pointerleave' && (_hlEdit || _dragAnnot || _dragJump || _dragJumpPart || _jumpDrag || _hlDrag)) return;
  // Pero ukončilo tah → drž krátký ochranný interval, po který dotyk
  // (opřená ruka se zpožděným touchendem) nesmí otočit stránku.
  if (e && e.pointerType === 'pen') markPen();
  // Rectangle select pro tlačítko skoku: obdélník = rozměry tlačítka.
  // Ťuknutí bez tahu (prst se nepohnul) položí tlačítko ve výchozí velikosti
  // pod prst — aby se dalo umístit i bez tažení.
  if (_jumpDrag) {
    const d = _jumpDrag;
    const p2 = e ? toLayerCoords(e) : d.from;
    if (_activePointerId !== null && e && _activePointerId === e.pointerId) { _activePointerId = null; _prev = null; }
    _jumpDrag = null;
    const r = jumpRectBox(d.from, p2);
    const dragged = r.w >= 20 && r.h >= 14;
    if (!dragged) {
      // Ťuknutí (bez tažení) tlačítko NEVKLÁDÁ — dřív vzniklo drobné tlačítko
      // „univerzální velikosti“ na místě klepnutí, což uživatel nechtěl.
      jumpPlacePoints.value = [];
      jumpDragRect.value = null;
      showToast('Táhni obdélník — ťuknutím se tlačítko nevkládá', 3000);
      return;
    }
    commitJumpPlaceRect(r, currentPage.value);
    return;
  }
  // Zvýrazňovač tažením: obdélník = přesně to, co uživatel táhl.
  if (_hlDrag) {
    const d = _hlDrag;
    _hlDrag = null;
    const p2 = e ? toLayerCoords(e) : d.from;
    if (_activePointerId !== null && e && _activePointerId === e.pointerId) { _activePointerId = null; _prev = null; }
    const b = { x: p2.x, y: p2.y, cx: e ? e.clientX : d.from.cx, cy: e ? e.clientY : d.from.cy };
    const corners = hlDragCorners(d.from, b);
    hlPoints.value = [];
    if (!corners) {
      showToast('Táhni obdélník o kousek větší — teď je příliš malý', 3000);
      return;
    }
    const xs = corners.map(c => c.x), ys = corners.map(c => c.y);
    const it = {
      id: crypto.randomUUID(), page: currentPage.value,
      tool: 'highlighter', color: annotColor.value,
      opacity: 1,
      width: Math.max(1, Math.round(annotSize.value)),
      poly: corners,
      x1: Math.min(...xs), y1: Math.min(...ys),
      x2: Math.max(...xs), y2: Math.max(...ys),
    };
    // POZOR na pořadí: historie PŘED vložením (jinak „zpět" nemá co vrátit).
    pushHistory();
    annotations.value.items.push(it);
    saveAnnotations();
    return;
  }
  // Tažení prvku skoku označeného z okna Skoky → uložit novou pozici
  if (_dragJumpPart) {
    dbSaveJumps({ songId: song.id, items: jumps.value });
    _dragJumpPart = null;
    _activePointerId = null;
    _prev = null;
    return;
  }
  // Režim "Upravit": ukončit přetahování, uložit novou pozici
  if (tool.value === 'edit') {
    // Přesun tlačítka skoku → uložit nové umístění do DB
    if (_dragJump) {
      dbSaveJumps({ songId: song.id, items: jumps.value });
      _dragJump = null; _dragJumpFrom = null; _dragJumpSnap = null;
      _activePointerId = null;
      _prev = null;
      return;
    }
    if (_hlEdit) {
      if (_activePointerId === e.pointerId) {
        if (_hlEdit.pushed) saveAnnotations();
        _hlEdit = null;
        _activePointerId = null;
        _prev = null;
      }
      return;
    }
    if (_dragAnnot && _activePointerId === e.pointerId) {
      if (_dragMoved) saveAnnotations();
      // Ťuknutí MIMO prvek (bez pohybu) = zrušit označení (Jan, Nov 2026).
      else if (_dragOff) editingId.value = null;
    }
    _dragAnnot = null; _dragFrom = null; _dragSnap = null;
    _dragMoved = false; _dragOff = false; _dragPushed = false;
    _activePointerId = null;
    _prev = null;
    return;
  }
  // ČÍSLA TAKTŮ: dokončení označení. Obdélník (tažení) → číslo do levého
  // horního rohu NAD oznažený takt/systém; pouhé klepnutí → číslo pod prst.
  if (tool.value === 'barnumber' && _barDrag) {
    const d = _barDrag;
    _barDrag = null;
    barDragRect.value = null;
    if (_activePointerId === e.pointerId) { _activePointerId = null; _prev = null; }
    // Ručně přepsaná čísla polí aplikuj TEĎ — `change` z opuštěného pole dorazí
    // až po vložení, takže by se první číslo posunulo STARÝM krokem (Jan: „změny
    // se projeví vždy až na druhé vložení“).
    syncBarFieldsFromDom();
    const p2 = toLayerCoords(e);
    const r = barDragBox(d.from, p2);
    const dragged = r.width >= BAR_DRAG_MIN && r.height >= BAR_DRAG_MIN;
    _lastUpDbg = dragged ? 'číslo taktu do obdélníku' : 'číslo taktu na klepnutí';
    // Účaří = horní hrana obdélníku + kapitálková výška → číslo sedí v rohu
    // obdélníku (blíž osnově než dřív) a nikdy nevisí nad označenou plochou.
    const size = clampBarSize(barSize.value);
    const src = dragged
      ? { x: r.x + Math.round(size * BAR_INK_LEFT), y: r.y + Math.round(size * BAR_INK_TOP) - BAR_UP }
      : { x: p2.x, y: p2.y - BAR_TAP_GAP };   // ťuknutí: číslo NAD bodem, x zarovno
    placeBarNumber(barClampX(src.x), barClampY(src.y, size));
    return;
  }
  // Pozor: `activeItem` může být mezitím prázdný (dialog textu/značky už tah
  // uzavřel) — pointer se ale musí uvolnit VŽDY, jinak visí `_activePointerId`
  // a `blockedNav()` zabije listování (Jan: „listování nefunguje vůbec“).
  if (!activeItem.value) {
    _logEv('  up: bez activeItem');
    if (_activePointerId === e.pointerId) { _activePointerId = null; _prev = null; _lastUpDbg = 'bez activeItem'; }
    return;
  }
  if (_activePointerId === null) { _logEv('  up: nic neběží'); return; }
  if (_activePointerId !== e.pointerId) { _logEv('  up: jiný pointer'); _lastUpDbg = 'ignorováno: jiný pointer'; return; }
  _activePointerId = null;
  const it = activeItem.value;

  // Guma: okamžité mazání už běží v onLayerMove; tady jen ukončíme tah.
  // Ťuknutí BEZ tahu (jeden bod) musí taky mazat — jinak guma „nic nedělá“,
  // dokud s ní uživatel nepohne (Jan, prosinec 2026).
  if (tool.value === 'eraser') {
    _logEv('  up: guma');
    if ((it.points || []).length < 2) {
      const last = (it.points && it.points[it.points.length - 1]) || toLayerCoords(e);
      applyErase([{ x: last.x, y: last.y }], Math.max(2, it.width || 4) / 2);
    }
    activeItem.value = null;
    _activePointerId = null;
    _prev = null;
    _eraserHistoryPushed = false;   // reset pro další gumovací tah
    return;
  }

  // Text / dynamika / značka / nota: místo uvolnění → otevřít dialog (pending)
  if (isTextAnnot(tool.value)) {
    _logEv('  up: otevírám vstup ' + tool.value);
    it.pending = true;
    editingAnnotationId.value = it.id;
    _lastUpDbg = 'otevírám vstup pro ' + tool.value;
    return; // držet aktivní do uložení textu
  }

  // Tužka / zvýraznění
  // Maličká/rychá poznámka: tah s pouhým 1 bodem je při kreslení prakticky neviditelný
  if (it.points.length < 2) {
    const p = toLayerCoords(e);
    it.points.push(p);
  }
  pushHistory();
  annotations.value.items.push(it);
  activeItem.value = null;
  saveAnnotations();
}

function clearAnnots() {
  if (confirm('Smazat všechny anotace?')) {
    pushHistory();
    annotations.value.items = [];
    saveAnnotations();
  }
}

// Smazat anotace jen na aktuální stránce
function clearPageAnnots() {
  const page = currentPage.value;
  const count = annotations.value.items.filter(x => x.page === page).length;
  if (count === 0) return;
  if (confirm(`Smazat ${count} anotace na této stránce?`)) {
    pushHistory();
    annotations.value.items = annotations.value.items.filter(x => x.page !== page);
    endEdit();   // vybraný prvek mohl být na této stránce — pás úprav nesmí zůstat viset
    saveAnnotations();
  }
}

// --- Text / dynamika — potvrzení vstupu ---
const editingAnnotTool = computed(() => {
  if (!editingAnnotationId.value) return '';
  const it = annotations.value.items.find(x => x.id === editingAnnotationId.value)
         || (activeItem.value && activeItem.value.id === editingAnnotationId.value ? activeItem.value : null);
  return it ? it.tool : '';
});
// Značka z okna Značek (A, B, 7…) je uložená jako textová anotace s `mk`, takže
// sdílí dialog s textem — ale nesmí v něm přepisovat velikost/barvu/rámeček,
// ty patří celé skladbě, ne jedné značce.
const editingAnnotIsMark = computed(() => {
  if (!editingAnnotationId.value) return false;
  const it = annotations.value.items.find(x => x.id === editingAnnotationId.value)
         || (activeItem.value && activeItem.value.id === editingAnnotationId.value ? activeItem.value : null);
  return !!(it && it.mk);
});
// POZOR: je `async` kvůli `await nextTick()` ve větvi, která přepíná na ruku —
// bez toho by `watch(tool)` smazal právě nastavený výběr (viz níže).
// `withHand` je ZÁMĚRNĚ výchozí `true`: po každém vložení se nástroj přepne na
// ruku a vložený prvek se rovnou označí (Jan, Nov 2026) — samostatné tlačítko
// „Uložit a ruka“ proto zrušeno.
async function confirmTextAnnot(withHand = true) {
  const id = editingAnnotationId.value;
  if (!id) return;
  const it = annotations.value.items.find(x => x.id === id) || activeItem.value;
  if (it) {
    it.text = annotTextDraft.value.trim();
    // Velikost + barva + rámeček zvolené v dialogu PŘED vložením; volby se pamatují.
    // Značka (mk) se sem NESMÍ plést: její velikost je jedna pro celou skladbu
    // (S/M/L) a barvu má danou — přepsáním textu by se jedna značka vymkla.
    if (it.tool === 'text' && !it.mk) {
      textSize.value = clampTextSize(textSizeDraft.value);
      it.size = textSize.value;
      textColor.value = textColorDraft.value;
      it.color = textColor.value;
      textBorder.value = textBorderDraft.value;
      it.border = textBorder.value;
      textBorderWidth.value = textBorderWidthDraft.value;
      it.borderWidth = textBorderWidth.value;
      textBorderStyle.value = textBorderStyleDraft.value;
      it.borderStyle = textBorderStyle.value;
      saveTextSize();
      saveTextStyle();
      nextTick(() => measureTexts());   // skutečná šířka textu pro rám (viz textMetrics)
    }
    if (it.tool === 'note') {
      // Neznámý klíč by vložil PRÁZDNÝ glyf (a v notách by po něm zůstalo jen
      // prázdné místo). Okno ale NESMÍ zůstat viset — dřív se tu jen tiše
      // vrátilo a vypadalo to, že „Uložit“ nereaguje (Jan, Nov 2026).
      if (!noteGlyph(it.text).known) {
        activeItem.value = null;
        editingAnnotationId.value = null;
        annotTextDraft.value = '';
        showToast('Vyber notu z nabídky — bez noty se nic nevložilo', 3000);
        return;
      }
      noteSize.value = clampNoteSize(noteSizeDraft.value);
      it.size = noteSize.value;
      it.flipX = noteFlipX.value;
      it.flipY = noteFlipY.value;
      it.dot = !!noteDotDraft.value;
      applyLedgerDraft(it);
      saveNoteSize();
    }
  }
  if (!annotations.value.items.includes(it)) {
    pushHistory();
    annotations.value.items.push(it);
  }
  activeItem.value = null;
  editingAnnotationId.value = null;
  annotTextDraft.value = '';
  saveAnnotations();
  // Po vložení se nástroj přepne na ruku a vložený prvek se ROVNOU označí,
  // takže uživatel s ním hned hýbe (posun prstem/perem, velikost v pásu úprav)
  // a nemusí přepínat nástroj a znovu na prvek klepat.
  if (withHand && it) {
    const keep = it.id;
    setTool('edit');
    // POZOR: `setTool` sám volá `endEdit()` a navíc `watch(tool, () => endEdit())`
    // doběhne až po tomto bloku — nastavit `editingId` hned by ten watch smazal
    // (naměřeno: rámeček ani pás úprav se neobjevily). Proto až po nextTick.
    await nextTick();
    if (annotations.value.items.some(x => x.id === keep)) editingId.value = keep;
  }
}
function cancelTextAnnot() {
  // Odebrat případné pending (neuložené) místo
  const id = editingAnnotationId.value;
  if (id && activeItem.value && activeItem.value.id === id) {
    activeItem.value = null;
  }
  editingAnnotationId.value = null;
  annotTextDraft.value = '';
}

// Jan: „Ke vkládání textu bych přidal možnost dát hranatý Border. Ve stejné
// barvě jako text. Do čtverce." a pak: „Text teď není v rámečku vycentrovaný.
// A velikost a styl rámečku by měl být taky na výběr."
//
// ⚠️ PŮVODNÍ CHYBA: rámeček se počítal z ODHADU (šířka = počet znaků × 0,62 em,
// výška = (0,78 + 0,24) em). Skutečné vykreslení se liší — naměřeno u systémového
// písma: výška písma 12 px místo 12,24 px a šířka znaku 0,553 em místo 0,62 em,
// takže text seděl ~3,8 px VLEVO od středu rámečku. Jan to poznal okamžitě.
// Měření prohlížeče (getComputedTextLength + výška písma z canvasu) je proto
// ZDROJ PRAVDY; odhad slouží jen jako záloha pro první vykreslení po startu.
const TEXT_BORDER_PAD = 6;      // výchozí odstup textu od rámečku (px v souřadnicích vrstvy)
const TEXT_LINE_DESC = 0.24;    // místo pod účařím (hloubka minusek) v em — ZÁLOHA
const TEXT_LINE_ASC  = 0.78;    // výška nad účařím (velká písmena) v em — ZÁLOHA
const TEXT_ADV_EM    = 0.62;    // odhad šířky znaku v em — ZÁLOHA (jen pro první kreslení)
// Na výběr: odstup textu od rámu a styl čáry. Rám se jinak zvětšuje sám podle
// textu — kdyby měl pevný rozměr, delší text by z něj přetekl.
const TEXT_BORDER_WIDTHS = [4, 6, 8, 12, 16];
// Velikosti nabízené v koláči při vkládání textu (rozsah je 10–120, ale
// v prstenci má smysl jen pár použitelných hodnot).
const TEXT_PIE_SIZES = [12, 16, 20, 24, 30, 38, 48];
const TEXT_BORDER_STYLES = [
  { key: 'solid',  label: 'Plná' },
  { key: 'dashed', label: 'Čárky' },
  { key: 'dotted', label: 'Tečky' },
  { key: 'double', label: 'Dvojitá' },
];
// Styl rámu → atributy <rect>. „Dvojitá“ = dvě soustředné linky (SVG na dvojitou
// čáru vlastní atribut nemá, takže se kreslí dvěma obdélníky).
const TEXT_STYLE_MAP = {
  solid:  { dash: null,       double: false },
  dashed: { dash: '7 5',      double: false },
  dotted: { dash: '1.5 4',    double: false },
  double: { dash: null,       double: true  },
};
const textProbeEls = ref([]);   // skryté <text> pro měření (viz measurableTexts)

function textBorderWidthOf(it) {
  const w = it.borderWidth;
  return (typeof w === 'number' && w > 0) ? w : TEXT_BORDER_PAD;
}
function textBorderStyleOf(it) {
  return TEXT_STYLE_MAP[it.borderStyle] ? it.borderStyle : 'solid';
}
// Skutečná šířka a výška textu z prohlížeče, klíčované podle id prvku.
// getComputedTextLength() dá PŘESNĚ to, co prohlížeč vykreslí (včetně kerningu),
// a výška písma se měří přes canvas — v prohlížeči je jinak nedostupná.
const textMetrics = ref({});
function measureTexts() {
  const els = textProbeEls.value || [];
  for (const el of els) {
    if (!el || !el.id) continue;
    const size = Number(el.getAttribute('font-size')) || el.getBoundingClientRect().height || 20;
    const txt = el.textContent || '';
    let w = 0;
    try { w = el.getComputedTextLength(); } catch (e) { w = 0; }
    if (!w) w = Math.max(size, txt.length * size * TEXT_ADV_EM);
    const ink = _inkMetrics(txt, size);
    textMetrics.value[el.id] = { w, size, inkAsc: ink.asc, inkDesc: ink.desc };
  }
}
// ⚠️ Svisle se centruje podle SKUTEČNÉHO OTISKU PÍSMEN, ne podle boxu písma.
// Rozdíl je vidět: text bez descendentů („noty“ má jen vzestupnice) má otisk
// jen po účaří, takže zarovnání podle font-boxu ho posune o ~3 px nad střed
// (naměřeno dy = −3,03 px). Oko hodnotí otisk, proto je otisk zdrojem pravdy.
// `actualBoundingBox*` z canvasu dává přesně hranice vykreslených znaků.
function _inkMetrics(text, size) {
  const fallback = { asc: size * TEXT_LINE_ASC, desc: size * TEXT_LINE_DESC };
  try {
    const c = _fontHeightCache.ctx
      || (_fontHeightCache.ctx = document.createElement('canvas').getContext('2d'));
    c.font = size + 'px system-ui, sans-serif';
    // Prázdný/nedostupný text → měř velké písmeno, ať je z čeho počítat.
    const m = c.measureText(text || 'H');
    if (m.actualBoundingBoxAscent) {
      return { asc: m.actualBoundingBoxAscent, desc: Math.max(0, m.actualBoundingBoxDescent) };
    }
  } catch (e) { /* zůstane záloha */ }
  return fallback;
}
const _fontHeightCache = new Map();
function _fontHeight(size) {
  const key = Math.round(size * 10);
  if (_fontHeightCache.has(key)) return _fontHeightCache.get(key);
  const h = _inkMetrics('H', size).asc;    // výška velkého písmene = vizuální výška písma
  _fontHeightCache.set(key, h);
  return h;
}
// Zjisti, které prvky potřebuje proměřit (uložené texty na stránce + náhled
// aktivního textu) a po vykreslení zavolej měření. Hlídej i pozdější změny
// velikosti — proto se proměřuje i v pásu úprav (viz resizeAnnot).
// ⚠️ `immediate: true` tu NESMÍ být: při setupu ještě `textMetrics` neexistuje
// (je deklarovaný níž) a přístup na něj shodí celý komponent na TDZ chybě —
// projevilo se to jako „stránka se vůbec nevykreslí“ (timeout v sondě).
const measurableTexts = computed(() => {
  const out = pageItems.value.filter(isText);
  const active = activeItem.value;
  if (active && isText(active)) out.push(active);
  return out;
});
watch(measurableTexts, () => {
  nextTick(() => measureTexts());
}, { deep: true });

// Kolik místa si text vyžádá (bez okraje rámečku). Jeden zdroj pravdy pro
// vykreslení rámečku i pro hit-test rukou — jinak by se rám a klikatelná
// plocha rozešly (Jan to pozná: „chytím to jen někde").
// Značky (mk) se kreslí STŘEDEM na bod ťuknutí — vodorovně `text-anchor:
// middle`, svisle posunem účaří tak, aby střed otisku písmen ležel na bodu
// (Jan, 20. 11. 2026). Ostatní texty zůstávají ukotvené vlevo na účaří.
function mkTextInk(it) {
  const s = it.size || 20;
  const m = textMetrics.value[it.id];
  const w = (m && m.w) || (it.text ? Math.max(s, it.text.length * s * TEXT_ADV_EM) : s);
  const inkAsc = (m && m.inkAsc != null) ? m.inkAsc : s * TEXT_LINE_ASC;
  const inkDesc = (m && m.inkDesc != null) ? m.inkDesc : s * TEXT_LINE_DESC;
  return { w, inkAsc, inkDesc };
}
// Y účaří pro <text>: u značky posunuté tak, aby byl střed písma na it.y.
function textRenderY(it) {
  if (!it || !it.mk || it.y == null) return it ? it.y : 0;
  const { inkAsc, inkDesc } = mkTextInk(it);
  return Number(it.y) + (inkAsc - inkDesc) / 2;
}
function textExtents(it) {
  const s = it.size || 20;
  const m = textMetrics.value[it.id];
  const w = (m && m.w) || (it.text ? Math.max(s, it.text.length * s * TEXT_ADV_EM) : s);
  // Svisle se vychází z OTISKU PÍSMEN (viz _inkMetrics) — zarovnání podle boxu
  // písma posouvalo text o ~3 px nad střed rámu (naměřeno dy = −3,03 px).
  // Bez měření je záloha stejně velká jako dřívější odhad, takže se do té doby
  // nic nerozbije (první vykreslení po startu).
  const inkAsc  = (m && m.inkAsc)  != null ? m.inkAsc  : s * TEXT_LINE_ASC;
  const inkDesc = (m && m.inkDesc) != null ? m.inkDesc : s * TEXT_LINE_DESC;
  const h = inkAsc + inkDesc;
  // Účaří je v `it.y`; horní hrana otisku je nad ním o `inkAsc`. U značek je
  // `it.y` STŘED písma (kreslí se středem na bod), takže se box centruje.
  if (it.mk) return { x: it.x - w / 2, y: it.y - h / 2, w, h };
  return { x: it.x, y: it.y - inkAsc, w, h };
}
// Čtvercový rám: hrana = max(šířka, výška) + okraje na obou stranách; středem se
// drží text, aby byl rám kolem něj vždycky stejně „obalený".
function textBorderBox(it) {
  const e = textExtents(it);
  const pad = textBorderWidthOf(it);
  // Značka má rámeček jako označení, takže musí písmeno opravdu obepnout —
  // odhad z metrik bývá o pár px menší než skutečný otisk, proto spodní mez
  // podle velikosti písma (Jan, 20. 11. 2026).
  const minSide = it.mk ? (it.size || 20) * 1.1 : 0;
  const side = Math.max(e.w, e.h, minSide) + pad * 2;
  return {
    x: e.x + e.w / 2 - side / 2,
    y: e.y + e.h / 2 - side / 2,
    w: side, h: side,
  };
}
// Atributy <rect> pro Vue — rámeček kreslí stejnou barvou jako text a nese
// zvolený styl čáry (čárky / tečky / dvojitá).
function textBorderRects(it) {
  const b = textBorderBox(it);
  const st = TEXT_STYLE_MAP[textBorderStyleOf(it)];
  if (st.double) {
    // „Dvojitá“ = dvě soustředné linky; SVG vlastní atribut pro dvojitou čáru nemá.
    const gap = 2.5;
    return [
      { key: 'o', x: b.x, y: b.y, width: b.w, height: b.h, dash: null },
      { key: 'i', x: b.x + gap, y: b.y + gap,
        width: Math.max(1, b.w - gap * 2), height: Math.max(1, b.h - gap * 2), dash: null },
    ];
  }
  return [{ key: 'o', x: b.x, y: b.y, width: b.w, height: b.h, dash: st.dash }];
}

// --- Režim "Upravit" — výběr, přetažení, změna velikosti textu/dynamiky ---
// Vrátí ohraničující box prvku (plocha, kam lze kliknout pro výběr rukou), nebo null
function itemBox(it) {
  let x1 = Infinity, y1 = Infinity, x2 = -Infinity, y2 = -Infinity;
  const pad = 10;
  if (isTextAnnot(it)) {
    if (it.x == null || it.y == null) return null;
    if (it.tool === 'note') {
      // Nota: hit-test ze STEJNÝCH obrysových mezí glyfu jako rámeček (noteInkBox).
      const b = noteInkBox(it);
      if (!b) return null;
      return { x: b.x - pad, y: b.y - pad, w: b.w + pad * 2, h: b.h + pad * 2 };
    }
    if (it.tool === 'text') {
      // Rámeček se počítá JEDNOU funkcí pro vykreslení, výběr rukou i hit-test.
      const r = textBorderBox(it);
      return { x: r.x - pad, y: r.y - pad, w: r.w + pad * 2, h: r.h + pad * 2 };
    }
    const s = it.size || 20;
    // Dynamika/značka = šířka glyfu z metrik fontu; text = odhad podle znaků.
    // Glyfy se kreslí `text-anchor: middle`, takže hit-test musí být vycentrovaný
    // na `it.x` — jinak se chytají jen napravo od skutečného glyfu.
    let w;
    if (it.tool === 'dynamic') w = dynAdvEm(it.text) * s;
    else if (it.tool === 'mark') w = markAdvEm(it.text) * s;
    else w = it.text ? Math.max(s, it.text.length * s * 0.6) : s;
    x1 = it.x - w / 2; y1 = it.y - s;
    x2 = it.x + w / 2; y2 = it.y;
  } else if (isStroke(it)) {
    if (!it.points || !it.points.length) return null;
    for (const p of it.points) {
      if (p.x < x1) x1 = p.x; if (p.y < y1) y1 = p.y;
      if (p.x > x2) x2 = p.x; if (p.y > y2) y2 = p.y;
    }
  } else if (it.tool === 'crescendo' || it.tool === 'decrescendo') {
    if (it.x1 == null) return null;
    const xs = [it.x1, it.x2, it.x3], ys = [it.y1, it.y2, it.y3];
    x1 = Math.min(...xs); x2 = Math.max(...xs);
    y1 = Math.min(...ys); y2 = Math.max(...ys);
  } else if (it.tool === 'highlighter') {
    if (it.poly && it.poly.length) {
      // čtyřúhelník: box z jeho skutečných rohů (x1/x2 je jen hrubý bounding box)
      for (const q of it.poly) {
        if (q.x < x1) x1 = q.x; if (q.y < y1) y1 = q.y;
        if (q.x > x2) x2 = q.x; if (q.y > y2) y2 = q.y;
      }
    } else {
      if (it.x1 == null) return null;
      x1 = Math.min(it.x1, it.x2); x2 = Math.max(it.x1, it.x2);
      y1 = Math.min(it.y1, it.y2); y2 = Math.max(it.y1, it.y2);
    }
  } else {
    return null;
  }
  return { x: x1 - pad, y: y1 - pad, w: (x2 - x1) + pad * 2, h: (y2 - y1) + pad * 2 };
}
// Skok, jehož obdélník je pod daným bodem (pro tažení i pro klepnutí)
function jumpAtPoint(p) {
  for (const j of jumps.value) {
    const b = j.place;
    if (!b) continue;
    // Obdélník se kreslí na stránce, na které ho uživatel naklepal (b.page).
    // Dřív se tu porovnávalo j.fromPage — jenže umístění se dá naklepat i na
    // JINÉ stránce, než odkud skok vede (typicky dopředu na stránce, kde má
    // být tlačítko). Pak tlačítko bylo vidět, ale ruka ho nemohla uchopit.
    const onPage = (b.page != null) ? b.page : j.fromPage;
    if (onPage !== currentPage.value) continue;
    if (p.x >= b.x && p.x <= b.x + b.w && p.y >= b.y && p.y <= b.y + b.h) return { j };
  }
  return null;
}
// Skoky na aktuální stránce rozdělené podle toho, zda mají umístění na notách
const jumpsOnPage = computed(() => jumps.value.filter(j =>
  j.fromPage === currentPage.value
  || (j.place && (j.place.page != null ? j.place.page : j.fromPage) === currentPage.value)
));
const placerJumps = computed(() => jumpsOnPage.value.filter(j => j.place));
const edgeJumps = computed(() => jumpsOnPage.value.filter(j => !j.place));
// Styl obdélníku tlačítka na stránce (v souřadnicích anotační vrstvy = CSS px)
// Barva i písmo jdou ze skoku — tlačítko na notách má být na první pohled
// stejné jako jeho tlačítko na okraji displeje.
function jumpTextOn(bg) {
  const h = String(bg || '').replace('#', '');
  if (h.length < 6) return '#17130f';
  const r = parseInt(h.slice(0, 2), 16), g = parseInt(h.slice(2, 4), 16), b = parseInt(h.slice(4, 6), 16);
  return (0.299 * r + 0.587 * g + 0.114 * b) > 150 ? '#17130f' : '#ffffff';
}
function jumpBoxStyle(j) {
  const b = j.place;
  if (!b) return {};
  // Souřadnice skoku jsou v REFERENČNÍ soustavě celé stránky (jako anotace),
  // zobrazení je ale jen výřez cropBox → převést do displejových px.
  const s = cssW.value / (cropBox.value.w || 1);
  const bg = j.color || JUMP_COLORS[0];
  // Písmo roste s výškou obdélníku (jinak by malé tlačítko mělo text přes okraj)
  const fs = Math.max(10, Math.min(30, b.h * s * 0.42));
  return {
    left: (b.x - cropBox.value.x) * s + 'px',
    top: stretchDyPx(b.y) + (b.y - cropBox.value.y) * s + 'px',
    width: b.w * s + 'px', height: b.h * s + 'px',
    background: bg, borderColor: bg, color: jumpTextOn(bg),
    fontSize: fs + 'px',
  };
}
// Velikost tlačítek na okraji displeje (Malé/Střední/Velké)
function jumpSizeScale(k) { return k === 's' ? 0.82 : k === 'l' ? 1.22 : 1; }
function jumpStripStyle(j) {
  const bg = j.color || JUMP_COLORS[0];
  const f = jumpSizeScale(j.size);
  return {
    background: bg, borderColor: bg, color: jumpTextOn(bg),
    fontSize: (1 * f).toFixed(2) + 'rem',
    padding: (12 * f).toFixed(1) + 'px ' + (22 * f).toFixed(1) + 'px',
  };
}
function pageHits(p) {
  // Najde anotaci na stránce, do jejíž celé plochy (boxu) kliknutí patří.
  // Reaguje tak prakticky všude v oblasti prvku, ne jen na jeho střed.
  const items = pageItems.value;
  let best = null, bestArea = Infinity;
  for (const it of items) {
    let b = itemBox(it);
    if (!b) continue;
    // Číslo taktu je drobné (pár px) — prstem by se trefovalo jen naslepo.
    // V režimu Ruka se mu hit-test zvětší, aby šlo ťuknout a smazat/přesunout.
    if (it.barNum) b = { x: b.x - 10, y: b.y - 10, w: b.w + 20, h: b.h + 20 };
    // Značka (A, B, 7…) je taky drobná — prstem se trefuje naslepo, proto se jí
    // plocha pro ťuk rozšíří stejně jako číslu taktu.
    if (it.mk) b = { x: b.x - 8, y: b.y - 8, w: b.w + 16, h: b.h + 16 };
    if (p.x < b.x || p.y < b.y || p.x > b.x + b.w || p.y > b.y + b.h) continue;
    const area = b.w * b.h;
    if (area < bestArea) { bestArea = area; best = it; }
  }
  return best;
}
function editText(it) {
  annotTextDraft.value = it.text || '';
  // Do dialogu se načte SOUČASNÁ velikost prvku — jinak by přepsání textu
  // rukou tiše přehodilo velikost na tu, co měl uživatel nastavenou pro nový text.
  if (it.tool === 'text' && !it.mk) {
    textSizeDraft.value = clampTextSize(it.size || 20);
    // Totéž pro barvu a rámeček — dialog musí ukazovat, jak prvek VYPADÁ TEĎ,
    // ne jak je nastavený „další text“.
    textColorDraft.value = it.color || textColor.value;
    textBorderDraft.value = !!it.border;
    textBorderWidthDraft.value = textBorderWidthOf(it);
    textBorderStyleDraft.value = textBorderStyleOf(it);
  }
  // Stejná logika pro OTEVŘENÍ dialogu klepnutím na noty (pero i prst): dialog
  // musí ukazovat velikost, se kterou se prvek skutečně kreslí (viz itemBox —
  // text má vlastní `size`, ne hodnotu z voliče tužky).
  // Nota: dialog musí ukázat velikost TOHOTO prvku, ne tu připravenou pro novou
  // notu — jinak by přepsání noty rukou tiše přehodilo velikost.
  if (it.tool === 'note') {
    noteSizeDraft.value = clampNoteSize(it.size || noteSize.value);
    noteFlipX.value = !!it.flipX;
    noteFlipY.value = !!it.flipY;
    noteDotDraft.value = !!it.dot;
    loadLedgerDraft(it);
  }
  editingTextSize.value = it.tool === 'text' ? clampTextSize(it.size || 20) : null;
  editingAnnotationId.value = it.id;
  // Aktivní (ještě nevložený) prvek: dialog otevírá sám textSizeDraft.
}
function resizeAnnot(it, dir) {
  if (!it) return;
  // Stejný krok jako v dialogu před vložením — Jan: velikost se musí měnit
  // KONZISTENTNĚ. Dřív tu byl pevný krok 4, takže stejná akce („+“) ubírala jinde
  // jiný počet bodů než v dialogu. Noty mají vlastní krok (NOTE_SIZE_STEP = 1 px),
  // protože se musí trefit do velikosti osnovy; text zůstává na 3 px.
  const step = it.tool === 'note' ? NOTE_SIZE_STEP : TEXT_SIZE_STEP;
  it.size = clampTextSize((it.size || 20) + dir * step);
  saveAnnotations();
  // Rámeček se počítá ze SKUTEČNÉ šířky textu — po změně velikosti se musí přeměřit,
  // jinak by rám u nové velikosti neseděl (viz textMetrics).
  nextTick(() => measureTexts());
}
// Rámeček u už vloženého textu — ať se dá zapnout i zpět, bez mazání a vkládání znovu.
// Bere i šířku a styl rámu; volba se propíše do „dalšího textu“ (jako velikost).
function toggleTextBorder(it) {
  if (!it) return;
  it.border = !it.border;
  textBorder.value = it.border;
  textBorderDraft.value = it.border;
  if (it.border) {
    // Prvek může mít rámeček z dřívějška bez volby šířky/stylu — doplň z dialogu.
    it.borderWidth = it.borderWidth || textBorderWidth.value;
    it.borderStyle = it.borderStyle || textBorderStyle.value;
  }
  saveTextStyle();
  saveAnnotations();
}
// Změna šířky / stylu rámu u VLOŽENÉHO textu (pás úprav).
function setTextBorderWidth(it, w) {
  if (!it) return;
  it.borderWidth = w;
  textBorderWidth.value = w;
  textBorderWidthDraft.value = w;
  saveTextStyle();
  saveAnnotations();
}
function setTextBorderStyle(it, key) {
  if (!it || !TEXT_STYLE_MAP[key]) return;
  it.borderStyle = key;
  textBorderStyle.value = key;
  textBorderStyleDraft.value = key;
  saveTextStyle();
  saveAnnotations();
}
function endEdit() {
  _hlEdit = null;
  editingId.value = null;
}
function deleteEditing() {
  const id = editingId.value;
  if (!id) return;
  pushHistory();
  annotations.value.items = annotations.value.items.filter(x => x.id !== id);
  editingId.value = null;
  saveAnnotations();
}

// History (undo/redo)
function pushHistory() {
  history.value.push(JSON.parse(JSON.stringify(annotations.value.items)));
  if (history.value.length > 50) history.value.shift();
  redoStack.value = []; // nový tah vymaže redo
}

// Vzdálenost bodu od úsečky
function distToSeg(px, py, x1, y1, x2, y2) {
  const dx = x2 - x1, dy = y2 - y1;
  const len2 = dx * dx + dy * dy;
  if (len2 === 0) return Math.hypot(px - x1, py - y1);
  let t = ((px - x1) * dx + (py - y1) * dy) / len2;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(px - (x1 + t * dx), py - (y1 + t * dy));
}

// Je guma (polyčára pts o šířce w) v kontaktu s anotací it?
function strokeUnder(pts, w, it) {
  // Tah / klín: body či ramena anotace
  const seg = [];
  if (it.points && it.points.length) seg.push(...it.points);
  if (it.x1 != null) seg.push({ x: it.x1, y: it.y1 }, { x: it.x2, y: it.y2 }, { x: it.x3, y: it.y3 });
  if (seg.length) {
    for (const pt of seg) {
      for (let i = 0; i < pts.length - 1; i++) {
        if (distToSeg(pt.x, pt.y, pts[i].x, pts[i].y, pts[i + 1].x, pts[i + 1].y) < w) return true;
      }
    }
    return false;
  }
  // Text / dynamika: střed (x,y)
  if (it.x != null) {
    // Text s rámečkem: guma musí brát i JEHO HRANY — u velkého čtverce by se
    // jinak muselo trefit přesně na střed textu, což je pro uživatele hádanka.
    if (it.tool === 'text' && it.border) {
      const b = textBorderBox(it);
      const corners = [
        { x: b.x, y: b.y }, { x: b.x + b.w, y: b.y },
        { x: b.x + b.w, y: b.y + b.h }, { x: b.x, y: b.y + b.h }, { x: b.x, y: b.y },
      ];
      for (const pt of pts) {
        for (let i = 0; i < corners.length - 1; i++) {
          if (distToSeg(pt.x, pt.y, corners[i].x, corners[i].y, corners[i + 1].x, corners[i + 1].y) < w) return true;
        }
      }
    }
    for (let i = 0; i < pts.length - 1; i++) {
      if (distToSeg(it.x, it.y, pts[i].x, pts[i].y, pts[i + 1].x, pts[i + 1].y) < w) return true;
    }
  }
  return false;
}

// Vzdálenost bodu od lomené čáry poly (fine segment) = minimum přes úsečky
function distToPoly(px, py, poly) {
  if (!poly || !poly.length) return Infinity;
  if (poly.length === 1) return Math.hypot(px - poly[0].x, py - poly[0].y);
  let best = Infinity;
  for (let i = 0; i < poly.length - 1; i++) {
    const d = distToSeg(px, py, poly[i].x, poly[i].y, poly[i + 1].x, poly[i + 1].y);
    if (d < best) best = d;
  }
  return best;
}

// Vzdálenost dvou úseček (segment-segment distance)
function distSegSeg(a1x, a1y, a2x, a2y, b1x, b1y, b2x, b2y) {
  // minimum ze 4 distToSeg (bod na jedné úsečce k druhé) stačí pro náš účel
  const d1 = distToSeg(a1x, a1y, b1x, b1y, b2x, b2y);
  const d2 = distToSeg(a2x, a2y, b1x, b1y, b2x, b2y);
  const d3 = distToSeg(b1x, b1y, a1x, a1y, a2x, a2y);
  const d4 = distToSeg(b2x, b2y, a1x, a1y, a2x, a2y);
  return Math.min(d1, d2, d3, d4);
}

// Dotkne se guma (fine-segment o poloměru r) prvku it? (klín/text/dynamika/zvýrazňovač)
function segOnUnder(fine, r, it) {
  const pts = [];
  if (it.tool === 'highlighter' && (it.poly || it.x1 != null)) {
    // zvýrazňovač = čtyřúhelník/obdélník: smaže se, když guma protne jeho plochu
    const fineSeg = fine;
    if (it.poly && it.poly.length >= 3) {
      // protne guma mnohoúhelník? (test hran + bod uvnitř)
      for (let j = 0; j < fineSeg.length - 1; j++) {
        const a = fineSeg[j], b = fineSeg[j + 1];
        for (let k = 0; k < it.poly.length; k++) {
          const p1 = it.poly[k], p2 = it.poly[(k + 1) % it.poly.length];
          if (distSegSeg(a.x, a.y, b.x, b.y, p1.x, p1.y, p2.x, p2.y) < 1.5) return true;
        }
      }
      // guma začala uvnitř pásu
      const c = hlCenter(it);
      return distToPoly(c.x, c.y, fineSeg) < 12;
    }
    const x1 = Math.min(it.x1, it.x2), y1 = Math.min(it.y1, it.y2);
    const x2 = Math.max(it.x1, it.x2), y2 = Math.max(it.y1, it.y2);
    // Ťuknutí gumou (jediný bod): rozhoduje vzdálenost bodu od obdélníku.
    if (fine.length === 1) {
      const f = fine[0];
      const dx = Math.max(x1 - f.x, 0, f.x - x2);
      const dy = Math.max(y1 - f.y, 0, f.y - y2);
      return Math.hypot(dx, dy) <= r;
    }
    // zkontroluj, jestli guma přejela přes obdélník (segment protne box)
    for (let j = 0; j < fine.length - 1; j++) {
      const a = fine[j], b = fine[j + 1];
      if (segCrossRect(a.x, a.y, b.x, b.y, x1, y1, x2, y2)) return true;
    }
    return false;
  }
  if (it.x1 != null) pts.push({ x: it.x1, y: it.y1 }, { x: it.x2, y: it.y2 }, { x: it.x3, y: it.y3 });
  else if (it.x != null) pts.push({ x: it.x, y: it.y });
  for (const pt of pts) {
    if (distToPoly(pt.x, pt.y, fine) < r) return true;
  }
  return false;
}
// Protne úsečka (a→b) obdélník (x1,y1,x2,y2)?
function segCrossRect(ax, ay, bx, by, rx1, ry1, rx2, ry2) {
  // rychlá bounding-box odmítnutí
  if (Math.max(ax, bx) < rx1 || Math.min(ax, bx) > rx2 || Math.max(ay, by) < ry1 || Math.min(ay, by) > ry2) return false;
  // kontrola každé hrany obdélníku pro průnik s úsečkou
  const edges = [[rx1,ry1,rx2,ry1],[rx2,ry1,rx2,ry2],[rx2,ry2,rx1,ry2],[rx1,ry2,rx1,ry1]];
  for (const [e1x,e1y,e2x,e2y] of edges) {
    if (distSegSeg(ax,ay,bx,by,e1x,e1y,e2x,e2y) === 0) return true;
  }
  return false;
}

// Guma: jedno místo, kde se skutečně maže — používají ho tah (každý snímek
// maže nový úsek dráhy) i ťuknutí bez tahu (guma smaže, co je pod kolečkem).
// History se ukládá JEDNOU za tah, a to PŘED přiřazením nové podoby.
function applyErase(fine, eraserR) {
  let changed = false;
  const items = annotations.value.items;
  const next = [];
  for (const x of items) {
    if (x.page !== currentPage.value) { next.push(x); continue; }
    // Tah (tužka/zvýrazňovač): rozdělit jen podle nového úseku
    if (isStroke(x)) {
      const parts = eraseStrokeOnSeg(x, fine, eraserR);
      if (parts === null) { next.push(x); continue; }
      changed = true;
      next.push(...parts);
      continue;
    }
    // Klín / text / dynamika: smazat, když se dotkneš
    if (segOnUnder(fine, eraserR, x)) { changed = true; continue; }
    next.push(x);
  }
  if (!changed) return false;
  if (!_eraserHistoryPushed) { pushHistory(); _eraserHistoryPushed = true; }
  annotations.value.items = next;
  saveAnnotations();
  return true;
}

function eraseStrokeOnSeg(it, fine, r) {
  const orig = (it.points || []);
  const n = orig.length;
  if (!n) return null;
  // Meze gumy (kruhy o poloměru r kolem bodů dráhy) jako obdélník — úsečky
  // mimo něj se vůbec nepočítají (jinak by guma projížděla stovky bodů).
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (const f of fine) {
    if (f.x < minX) minX = f.x; if (f.x > maxX) maxX = f.x;
    if (f.y < minY) minY = f.y; if (f.y > maxY) maxY = f.y;
  }
  minX -= r; minY -= r; maxX += r; maxY += r;
  const segHitsBox = (ax, ay, bx, by) => !(Math.max(ax, bx) < minX || Math.min(ax, bx) > maxX
    || Math.max(ay, by) < minY || Math.min(ay, by) > maxY);
  if (n === 1) {
    const p = orig[0];
    return segHitsBox(p.x, p.y, p.x, p.y) && distToPoly(p.x, p.y, fine) <= r ? [] : null;
  }
  // ⚠️ Guma musí CELÝ ÚSEK OŘÍZNOUT PŘESNĚ NA KRUŽNICI, ne jen zahodit vrcholy,
  // které do ní spadly. Dřív se mazaly celé vzorky (body tahu) → v místě řezu
  // zůstávaly pahýly a osamocené body, které se kreslí jako PUNTÍK. Uživatel to
  // vidí jako „podivné body“ (Jan, prosinec 2026). Teď se spočítá, kde úsečka
  // do kruhu vstoupí a kde z něj vyjde, a čára se přeruší přesně tam — stejně
  // jako guma v klasickém kreslicím programu.
  const ptAt = (a, b, t) => ({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t });
  // Intervaly parametru t (0..1) úsečky a→b, které leží uvnitř některého kruhu gumy.
  const erasedSpans = (a, b) => {
    const dx = b.x - a.x, dy = b.y - a.y;
    const A = dx * dx + dy * dy;
    const ivs = [];
    for (const f of fine) {
      const fx = a.x - f.x, fy = a.y - f.y;
      if (A === 0) {
        if (fx * fx + fy * fy <= r * r) ivs.push([0, 1]);
        continue;
      }
      const B = 2 * (fx * dx + fy * dy);
      const C = fx * fx + fy * fy - r * r;
      const disc = B * B - 4 * A * C;
      if (disc <= 0) continue;
      const sq = Math.sqrt(disc);
      let t0 = (-B - sq) / (2 * A), t1 = (-B + sq) / (2 * A);
      if (t1 < 0 || t0 > 1) continue;
      t0 = Math.max(0, t0); t1 = Math.min(1, t1);
      if (t1 > t0) ivs.push([t0, t1]);
    }
    if (!ivs.length) return null;
    ivs.sort((p, q) => p[0] - q[0]);
    const merged = [ivs[0]];
    for (let i = 1; i < ivs.length; i++) {
      const last = merged[merged.length - 1];
      if (ivs[i][0] <= last[1] + 1e-9) last[1] = Math.max(last[1], ivs[i][1]);
      else merged.push(ivs[i]);
    }
    return merged;
  };
  const out = [];
  let cur = [];
  let any = false;
  const flush = () => {
    // Kus musí být aspoň 1,5 px dlouhý — kratší „čára“ je jen zbytek po řezu
    // a vykreslila by se jako puntík.
    if (cur.length >= 2) {
      let len = 0;
      for (let i = 1; i < cur.length; i++) len += Math.hypot(cur[i].x - cur[i - 1].x, cur[i].y - cur[i - 1].y);
      if (len >= 1.5) out.push(mkStroke(it, cur));
    }
    cur = [];
  };
  for (let i = 0; i < n - 1; i++) {
    const a = orig[i], b = orig[i + 1];
    if (!segHitsBox(a.x, a.y, b.x, b.y)) {
      if (!cur.length) cur.push(a);
      cur.push(b);
      continue;
    }
    const ivs = erasedSpans(a, b);
    if (!ivs) {           // guma se této úsečky nedotkla
      if (!cur.length) cur.push(a);
      cur.push(b);
      continue;
    }
    any = true;
    let t = 0;
    for (const [t0, t1] of ivs) {
      if (t0 > t) {       // část před vstupem do gumy zůstává
        if (!cur.length) cur.push(ptAt(a, b, t));
        cur.push(ptAt(a, b, t0));
        flush();
      }
      t = Math.max(t, t1);
    }
    if (t < 1) {          // část za výstupem z gumy zůstává
      if (!cur.length) cur.push(ptAt(a, b, t));
      cur.push(b);
    } else {
      flush();            // úsečka celá pod gumou → kus končí
    }
  }
  flush();
  if (!any) return null;   // nedotklo se
  return out;
}
function mkStroke(it, pts) {
  return {
    id: crypto.randomUUID(), page: it.page,
    tool: it.tool, color: it.color, opacity: it.opacity, width: it.width,
    ...(it.free ? { free: true } : {}),
    points: pts.map(pt => ({ x: pt.x, y: pt.y })),
  };
}
function undoAnnot() {
  if (history.value.length === 0) return;
  redoStack.value.push(JSON.parse(JSON.stringify(annotations.value.items)));
  annotations.value.items = history.value.pop();
  saveAnnotations();
}
function redoAnnot() {
  if (redoStack.value.length === 0) return;
  history.value.push(JSON.parse(JSON.stringify(annotations.value.items)));
  annotations.value.items = redoStack.value.pop();
  saveAnnotations();
}

// zoom — vždy po 5 % (sčítání, ne násobení → pravidelné a symetrické kroky)
// ZOOM_MIN = 0,25 → stránku lze oddálit POD 100 % (Jan: „abych mohl oddálit
// stránku, když je originál moc velký“). 100 % zůstává výchozí stav (fit na šířku).
const ZOOM_MIN = 0.25;
const ZOOM_MAX = 2.5;
function clampZoom(v) {
  return Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, Math.round(v * 100) / 100));
}
function zoomIn() { zoom.value = clampZoom(zoom.value + 0.05); }
function zoomOut() { zoom.value = clampZoom(zoom.value - 0.05); }
function zoomInBig() { zoom.value = clampZoom(zoom.value + 0.10); }
function zoomOutBig() { zoom.value = clampZoom(zoom.value - 0.10); }
// Zpět na 100 % = výchozí fit na šířku (bez posunu a rotace).
function zoomFit() { zoom.value = 1.0; panX.value = 0; panY.value = 0; }
// Vycentrovat = vrátit se na uložené výchozí zobrazení; uložené nastavení
// KONKRÉTNÍ stránky má přednost před globálním nastavením skladby.
// Ruční vycentrování zároveň VYPNE automatický rám — jinak by tlačítko
// „nešlo přemazat“ (stránka by zůstala oříznutá a zbytečně malá).
function resetView() { applyPageView(); }

// save
let saveTimer = null;
// --- SOUTAVA SOURADNIC ANOTACÍ (razítko `ref`) -----------------------------
// Anotace jsou uložené v REFERENČNÍCH px celé stránky (šířka = šířka čtecí
// plochy, `pageReference()`). Dokud se ta šířka nemění, sedí poznámky na noty
// přesně. Když se ale mezi verzemi (nebo zařízeními) změní, uložené souřadnice
// znamenají JINÉ místo na papíře: noty se posunou/změní měřítko a poznámky
// zůstanou na svém — Jan (Oct 2026): „poznámky zůstaly na stejné pozici,
// odsazení je uprostřed prázdna“.
// Řešení: ke každému uložení se přidá razítko `ref = {w, h}` a při načtení se
// souřadnice přepočítají do AKTUÁLNÍ soustavy. Tím je jakákoli budoucí změna
// šířky plochy (layout, jiné zařízení, jiná verze) pro anotace neviditelná.
function annotRefStamp() {
  return { w: Math.round(refW.value), h: Math.round(refH.value) };
}
function annotationsForDb(items) {
  // mkOrder = ruční pořadí značek (null = výchozí řazení čísla/písmena).
  return {
    songId: song.id, items, ref: annotRefStamp(),
    mkOrder: Array.isArray(mkOrder.value) ? mkOrder.value : null,
    mkVisible: !!mkVisible.value,
    mkSize: mkSize.value,
  };
}
// Přepočet všech druhů anotací jedním měřítkem (ref je vždy stejný poměr stran,
// takže x i y se škálují stejně — jinak by se poznámky rozjely po ose).
function scaleAnnotItems(items, k) {
  if (!(k > 0) || Math.abs(k - 1) < 1e-9) return;
  const sc = (v) => (typeof v === 'number' ? v * k : v);
  for (const it of items) {
    if (!it) continue;
    if (typeof it.x === 'number') it.x = sc(it.x);
    if (typeof it.y === 'number') it.y = sc(it.y);
    if (Array.isArray(it.points)) it.points = it.points.map(p => ({ x: sc(p.x), y: sc(p.y) }));
    if (Array.isArray(it.poly)) it.poly = it.poly.map(q => ({ x: sc(q.x), y: sc(q.y) }));
    for (const key of ['x1', 'y1', 'x2', 'y2', 'x3', 'y3']) {
      if (typeof it[key] === 'number') it[key] = sc(it[key]);
    }
    // Vizuální velikosti jsou taky v ref px, jinak by písmo/čára po přepočtu
    // pozic měly jinou tloušťku než při vzniku.
    for (const key of ['size', 'width', 'borderWidth']) {
      if (typeof it[key] === 'number') it[key] = sc(it[key]);
    }
  }
}
// Po načtení skladby: přepočítat anotace (i umístění skoků) do aktuální soustavy.
// Starý záznam bez razítka: historickou šířku plochy zpětně zjistit nelze, takže
// se jen orazítkuje — od té chvíle je ale chráněný.
async function rebaseAnnotationRef() {
  const savedRef = annotRefOnLoad;
  const curW = refW.value;
  if (!(curW > 0)) return;
  if (savedRef && savedRef.w > 0) {
    const k = curW / savedRef.w;
    if (Math.abs(k - 1) >= 0.005) {
      scaleAnnotItems(annotations.value.items, k);
      for (const j of jumps.value) {
        const p = j && j.place;
        if (!p) continue;
        p.x *= k; p.y *= k; p.w *= k; p.h *= k;
      }
      jumpsRebased = true;
      await flushAnnotations();
      await dbSaveJumps({ songId: song.id, items: jumps.value });
    }
  } else {
    await flushAnnotations();   // jen razítko, pozice se nemění
  }
  annotRefOnLoad = annotRefStamp();
}
function saveAnnotations() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => flushAnnotations(), 200);
}
// Okamžité uložení (bez debounce) — volá se před přepnutím skladby
async function flushAnnotations() {
  clearTimeout(saveTimer);
  saveTimer = null;
  await dbSaveAnnotations(annotationsForDb(annotations.value.items));
}

// --- SDÍLENÍ NOT S POZNÁMKAMI (export) --------------------------------
// Dvě cesty, protože je to pokaždé jiný příjemce (Jan, Oct 2026):
//   • „Vypálit do PDF" — poznámky se nakreslí do stránek, takže to otevře
//     kdokoli. Overlay se navíc přibalí dovnitř PDF jako skrytá příloha, aby
//     si uživatel naší aplikace mohl poznámky načíst zpět a dál je upravovat.
//   • „PDF + JSON" — čisté (nepopsané) PDF a k tomu overlay.json v jednom
//     .zip. Pro tisk, nebo pro kolegu, který si noty chce popsat sám.
const exporting = ref(null);          // null | 'burn' | 'bundle'
// Pojistka: ať se nikdy nestane, že tlačítka zůstanou šedá bez konce (dřív se
// zasekl `canvas.toBlob` na Androidu a uživatel nedostal ani hlášku).
function withTimeout(promise, ms, msg) {
  return Promise.race([
    promise,
    new Promise((_, reject) => setTimeout(() => reject(new Error(msg)), ms)),
  ]);
}
const shareHelpers = {
  displayText: annotDisplayText,
  borderRects: textBorderRects,
  noteStroke,
  noteFlipY: noteMirrorY,
  noteLedgers,
  // NEzrcadlená tečka — zrcadlení řeší canvas sám (jako u noty).
  noteDot: noteDotRaw,
};
async function exportPdf(kind) {
  if (exporting.value) return;
  // Nabídka se zavře hned — průběh hlásí toast, ne panel s mrtvými tlačítky.
  sharePanelOpen.value = false;
  exporting.value = kind;
  try {
    await flushAnnotations();                       // exportuj přesně to, co je uložené
    const share = await import('../share.js');
    const bytes = new Uint8Array(await toRaw(song.data).arrayBuffer());
    const base = share.safeBaseName(song.name);
    const payload = share.buildOverlayPayload({
      song: {
        name: song.name, composer: song.composer,
        pages: song.pages, hiddenPages: hiddenPages.value, frame: songFrame.value,
      },
      annotations: { ref: annotRefStamp(), items: annotations.value.items },
      jumps: jumps.value,
      bookmarks: bookmarks.value,
      bmManualOrder: bmManualOrder.value,
    });
    if (kind === 'burn') {
      // Vypalování je na mobilu dlouhé (canvas + PNG + přepis PDF). Bez hlášky
      // o průběhu to vypadá, že se nic neděje — a když se dřív zasekl `toBlob`,
      // tlačítko zůstalo šedé bez jakékoli zprávy.
      const out = await withTimeout(share.exportBurnedPdf(bytes, {
        // Skrytá čísla taktů se do PDF nevypalují — v notách už vytištěná
        // čísla jsou a zdvojila by se (index pro skok je drží dál). Rozhoduje
        // jen přepínač v okně číslování, ne stav při vkládání.
        items: barNumsHidden.value
          ? annotations.value.items.filter(it => !it.barNum)
          : annotations.value.items,
        ref: annotRefStamp(),
        helpers: shareHelpers,
        payload,
        onProgress: (done, total) => showToast(`Vypaluji poznámky… ${done}/${total}`),
      }), 300000, 'Vypalování trvalo příliš dlouho — zkus to na menší části not');
      share.downloadBytes(out, `${base} (s poznámkami).pdf`, 'application/pdf');
      showToast('Vypálené PDF staženo');
    } else {
      share.downloadBytes(share.buildShareZip(bytes, payload, base), `${base}.zip`, 'application/zip');
      showToast('PDF + poznámky (JSON) staženo');
    }
  } catch (e) {
    console.error('Export se nepovedl', e);
    showToast('Export se nepovedl: ' + (e && e.message ? e.message : e));
  } finally {
    exporting.value = null;
  }
}

// --- PŘETAHOVÁNÍ PANELŮ (Jan, Oct 2026) -----------------------------------
// „Přidáme možnost Drag And drop ke všem dropdown oknům v menu." Panely se
// kotví pod horní lištu a na malém displeji zakrývají noty, proto si je
// uživatel může odtáhnout. Posun se pamatuje (localStorage), aby panel zůstal
// tam, kam si ho kdo dal — a klepnutí na úchyt (bez tažení) ho vrátí zpátky,
// jinak by se odtažený panel nedal rozumně vrátit.
const PANEL_POS_KEY = 'noty-panel-pos';
const panelOffsets = ref({});   // { jméno panelu: { x, y } }
let _panelDrag = null;
let _panelMoved = 0;
const PANEL_SNAP_PX = 6;        // pod tuhle vzdálenost je to klepnutí, ne tažení
function loadPanelOffsets() {
  try {
    const raw = localStorage.getItem(PANEL_POS_KEY);
    panelOffsets.value = raw ? (JSON.parse(raw) || {}) : {};
  } catch (e) { panelOffsets.value = {}; }
}
function savePanelOffsets() {
  try { localStorage.setItem(PANEL_POS_KEY, JSON.stringify(panelOffsets.value)); } catch (e) { /* nevadí */ }
}
// Posun panelu jde přes CSS proměnné — transform panelů zůstává v CSS, protože
// ho potřebuje centrování (.zoom-panel je na středu lišty přes translateX(-50%)).
function panelStyle(name) {
  const o = panelOffsets.value[name];
  return { '--pd-x': (o ? o.x : 0) + 'px', '--pd-y': (o ? o.y : 0) + 'px' };
}
// Horní mez posunu panelu: panel se NESMÍ dostat pod hlavní lištu, jinak jeho
// úchyt (jediná cesta, jak ho vrátit / odtáhnout) zmizí pod lištou a panel
// zůstane viset vysoko a nepohyblivý (Jan, prosinec 2026). Když je lišta
// schovaná, platí jen rezerva od okraje displeje.
function panelTopLimit() {
  const bar = document.querySelector('.top-bar');
  if (!bar || barHidden.value) return 8;
  const r = bar.getBoundingClientRect();
  return Math.max(8, Math.round(r.bottom) + 6);
}
// Gesto patří panelu, ne listování stránek: `.viewer` poslouchá dotyky PASIVNĚ,
// takže tah po úchytu by jinak zároveň obracel stránky (stejná pojistka jako
// u přetahování záložek — touch-action: none na úchytu + stop u pointerdown).
// Záchrana pozic: když panel po uložené pozici vyjede mimo displej (změna
// orientace, jiná velikost okna, pozice z doby před omezením tahu), vrátíme
// posun tak, aby úchyt zůstal na displeji. Úchyt je jediná cesta, jak panel
// dostat klepnutím zpět na výchozí místo — mimo displej by se ztratil.
function rescuePanelOffsets() {
  const M = 8;
  const topLimit = panelTopLimit();
  const out = { ...panelOffsets.value };
  let changed = false;
  for (const name of Object.keys(out)) {
    const grip = document.querySelector('[data-panel="' + name + '"] .panel-grip');
    if (!grip) continue;   // panel zrovna není otevřený, nemá co měřit
    const r = grip.getBoundingClientRect();
    const o = out[name] || { x: 0, y: 0 };
    let dx = 0, dy = 0;
    if (r.left < 0) dx = -r.left + M;
    else if (r.right > window.innerWidth) dx = window.innerWidth - M - r.right;
    if (r.top < topLimit) dy = topLimit - r.top;
    else if (r.bottom > window.innerHeight) dy = window.innerHeight - M - r.bottom;
    if (dx || dy) { out[name] = { x: o.x + dx, y: o.y + dy }; changed = true; }
  }
  if (changed) { panelOffsets.value = out; savePanelOffsets(); }
}
// Otevření kteréhokoli panelu zkontroluje, že jeho úchyt je na displeji.
watch([zoomPanelOpen, rotPanelOpen, pagesPanelOpen, sharePanelOpen, jumpMode, bookmarkMode, annotMode, tool, barHidden],
  () => { nextTick(rescuePanelOffsets); });

function panelDragStart(e, name) {
  e.stopPropagation();
  const o = panelOffsets.value[name] || { x: 0, y: 0 };
  _panelMoved = 0;
  // Rozměry úchytu v době uchopení — podle nich se tah OMEZÍ (clamp) tak, aby
  // úchyt zůstal na displeji. Bez toho se panel dá odtáhnout mimo obrazovku
  // a úchyt (jediná cesta k vrácení klepnutím) zmizí — naměřeno: panel na
  // x = −74 px a úchyt mimo displej, takže se nedal vrátit.
  const gr = e.currentTarget.getBoundingClientRect();
  _panelDrag = {
    name, x0: e.clientX, y0: e.clientY, bx: o.x, by: o.y,
    grip: { left: gr.left, right: gr.right, top: gr.top, bottom: gr.bottom },
  };
  window.addEventListener('pointermove', panelDragMove);
  window.addEventListener('pointerup', panelDragEnd);
  window.addEventListener('pointercancel', panelDragEnd);
}
function panelDragMove(e) {
  if (!_panelDrag) return;
  const M = 8;   // rezerva od okraje displeje, aby byl úchyt pořád chytatelný
  const gp = _panelDrag.grip;
  // Posun se OMEZÍ (clamp): úchyt musí zůstat na displeji a NIKDY ne pod horní
  // lištou — tam by ho lišta zakryla a panel by se už nedal odtáhnout (Jan,
  // prosinec 2026: „nemělo by být možné okna takhle vysoko posunout“).
  const topMin = panelTopLimit();
  const dx = Math.min(Math.max(e.clientX - _panelDrag.x0, M - gp.left),
                      window.innerWidth - M - gp.right);
  const dy = Math.min(Math.max(e.clientY - _panelDrag.y0, topMin - gp.top),
                      window.innerHeight - M - gp.bottom);
  _panelMoved = Math.max(_panelMoved, Math.abs(e.clientX - _panelDrag.x0) + Math.abs(e.clientY - _panelDrag.y0));
  panelOffsets.value = {
    ...panelOffsets.value,
    [_panelDrag.name]: { x: _panelDrag.bx + dx, y: _panelDrag.by + dy },
  };
}
function panelDragEnd() {
  if (!_panelDrag) return;
  const name = _panelDrag.name;
  const moved = _panelMoved >= PANEL_SNAP_PX;
  _panelDrag = null;
  window.removeEventListener('pointermove', panelDragMove);
  window.removeEventListener('pointerup', panelDragEnd);
  window.removeEventListener('pointercancel', panelDragEnd);
  if (!moved) panelOffsets.value = { ...panelOffsets.value, [name]: { x: 0, y: 0 } };
  savePanelOffsets();
}
// Prázdný cíl pro touch listenery úchytu (`.prevent` = NEPASIVNÍ listener,
// který skutečně zabrání posunu/listování; v pasivním by jen hlásil chybu).
function noopTouch() {}

// --- Obrana proti systémovému gestu zpět (swipe od okraje displeje) --------
// Appka sama do knihovny NIKDY neskočí — sonda scripts/probe-nav-jump-to-library.py
// projela 40 listovacích gest (čtení, anotace, odebraná stránka, skok
// v číslování, sestava) a historie zůstala netknutá. „Vyskočení do seznamu
// skladeb" tedy dělá prohlížeč/OS gestem zpět: historie je [knihovna, čtečka],
// takže gesto zpět = knihovna — a gesto se chytá právě od okraje displeje
// (na některých tabletech až do poloviny šířky), tedy přesně v zóně listování.
// Řešení: dotyk v notách ozbrojí krátké okno; dorazí-li v něm navigace zpět,
// zrušíme ji a vrátíme adresu i záznam do not. Tlačítko Zpět v liště je vždy
// úmysl a projde okamžitě.
const BACK_GUARD_MS = 1500;
let _backGuardUntil = 0;
let _exitByButton = false;
let _unhookBackGuard = null;
function armBackGuard() { _backGuardUntil = Date.now() + BACK_GUARD_MS; }
function backGuard(to, from) {
  if (to.path !== '/' || !from.path.startsWith('/prohlizec')) return true;
  if (_exitByButton) { _exitByButton = false; return true; }
  if (Date.now() >= _backGuardUntil) return true;
  _backGuardUntil = 0;
  // Záznam v historii je už spolknutý prohlížečem — vrátíme adresu zpět do not.
  history.pushState(history.state, '', from.fullPath);
  return false;
}
function installBackGuard() {
  if (!_unhookBackGuard) _unhookBackGuard = router.beforeEach(backGuard);
}
function uninstallBackGuard() {
  if (_unhookBackGuard) { _unhookBackGuard(); _unhookBackGuard = null; }
}

// Tlačítko Zpět v liště = úmysl odejít (obrana proti gestu zpět ho nechá projít).
function goBack() { _exitByButton = true; router.push('/'); }

// --- Skoky (Da Capo / VIDE) ---
// Uklidí rozpracovaný skok (nový i úprava). Volá se při otevření i zavření
// panelu, aby po „Zavřít“ nezůstaly viset barvy z minule.
function resetJumpDraft() {
  jumpEditId.value = null;
  jumpStart.value = null; jumpEnd.value = null; jumpLabel.value = '';
  jumpColor.value = JUMP_COLORS[0]; jumpSize.value = 'm';
  jumpPlace.value = null; jumpPlaceMode.value = false; jumpPlacePoints.value = [];
  jumpToMark.value = null; jumpTargetMode.value = false;
  // vzhled značky cíle zpět na výchozí
  jumpMarkW.value = JUMP_MARK_W; jumpMarkH.value = JUMP_MARK_H;
  jumpMarkShape.value = 'rect'; jumpMarkBorder.value = 2;
  jumpMarkFill.value = true; jumpMarkColor.value = '';
  jumpSel.value = null;
}
function toggleJumpMode() {
  if (jumpMode.value) { jumpMode.value = false; resetJumpDraft(); return; }
  annotMode.value = false; mkPanelOpen.value = false; endEdit();
  zoomPanelOpen.value = false; rotPanelOpen.value = false;
  pagesPanelOpen.value = false; pagesListOpen.value = false; sliderOpen.value = false;
  bookmarkMode.value = false; sharePanelOpen.value = false; prefsPanelOpen.value = false;
  resetJumpDraft();
  jumpMode.value = true;
}
// Krok 1: označit výchozí stránku (kde skok začíná)
function setJumpStart() {
  jumpStart.value = currentPage.value;
  jumpEnd.value = null;
}
// Krok 2: označit cílovou stránku (kam skok vede)
function setJumpEnd() {
  if (jumpStart.value === null) return;
  jumpEnd.value = currentPage.value;
}
// Načte existující skok do panelu k úpravě (text, barva, velikost, umístění, cíl)
function editJump(j) {
  annotMode.value = false; endEdit(); mkPanelOpen.value = false;
  zoomPanelOpen.value = false; rotPanelOpen.value = false;
  pagesPanelOpen.value = false; pagesListOpen.value = false; sliderOpen.value = false;
  bookmarkMode.value = false; sharePanelOpen.value = false; prefsPanelOpen.value = false;
  jumpEditId.value = j.id;
  jumpStart.value = j.fromPage;
  jumpEnd.value = j.toPage;
  jumpLabel.value = j.label;
  jumpColor.value = j.color || JUMP_COLORS[0];
  jumpSize.value = j.size || 'm';
  jumpPlace.value = j.place ? { ...j.place } : null;
  jumpPlaceMode.value = false; jumpPlacePoints.value = [];
  jumpToMark.value = j.toMark ? { page: j.toMark.page, x: j.toMark.x, y: j.toMark.y } : null;
  // vzhled značky cíle z dat skoku (starší skoky bez polí → výchozí hodnoty)
  const mg = jumpMarkGeom(j.toMark);
  jumpMarkW.value = mg.w; jumpMarkH.value = mg.h;
  jumpMarkShape.value = mg.shape; jumpMarkBorder.value = mg.border;
  jumpMarkFill.value = j.toMark ? !!j.toMark.fill : true;
  jumpMarkColor.value = (j.toMark && j.toMark.color) || '';
  jumpTargetMode.value = false;
  jumpMode.value = true;
  showToast('Úprava skoku — změň a ulož');
}
// Krok 3: uložit skok (nový nebo upravený) pod tlačítko s textem
async function saveJump() {
  if (jumpStart.value === null || jumpEnd.value === null) return;
  const label = jumpLabel.value.trim() || `Skok ${jumps.value.length + 1}`;
  const item = {
    fromPage: jumpStart.value, toPage: jumpEnd.value, label,
    // Vzhled tlačítka a cíl na cílové stránce (obojí nepovinné)
    color: jumpColor.value, size: jumpSize.value,
    // Umístění na stránce (nepovinné) — kde přesně má tlačítko na notách stát
    place: jumpPlace.value ? { ...jumpPlace.value } : null,
    // Cíl = pozice + CELÝ vzhled značky (velikost, tvar, barva, tloušťka, výplň).
    // Bez cíle skok jen otevře cílovou stránku — to je platný stav.
    toMark: jumpToMark.value ? {
      page: jumpToMark.value.page,
      x: Math.round(jumpToMark.value.x), y: Math.round(jumpToMark.value.y),
      w: Math.round(jumpMarkW.value), h: Math.round(jumpMarkH.value),
      shape: jumpMarkShape.value,
      border: jumpMarkBorder.value,
      fill: !!jumpMarkFill.value,
      color: jumpMarkColor.value || '',
    } : null,
  };
  const i = jumpEditId.value ? jumps.value.findIndex(x => x.id === jumpEditId.value) : -1;
  if (i >= 0) jumps.value[i] = { ...jumps.value[i], ...item };   // id zůstává
  else jumps.value.push({ id: crypto.randomUUID(), ...item });
  await dbSaveJumps({ songId: song.id, items: jumps.value });
  resetJumpDraft();
  jumpMode.value = false;
}
// Kliknutí na tlačítko skoku → skočit na cílovou stránku (+ rozsvítit cíl)
async function goJump(j) {
  await gotoPage(j.toPage);
  const t = j.toMark;
  if (t && t.page === j.toPage) {
    // Rozsvítí se STEJNÝ tvar/velikost/barva, jakou má značka uložená
    jumpFlash.value = {
      page: j.toPage, x: t.x, y: t.y,
      w: t.w, h: t.h, shape: t.shape, border: t.border, fill: t.fill,
      color: t.color || j.color || JUMP_COLORS[0],
    };
    if (jumpFlashTimer) clearTimeout(jumpFlashTimer);
    jumpFlashTimer = setTimeout(() => { jumpFlash.value = null; }, 4000);
  }
}
async function deleteJump(j) {
  if (confirm(`Smazat skok „${j.label}"?`)) {
    jumps.value = jumps.value.filter(x => x.id !== j.id);
    if (jumpSel.value && jumpSel.value.id === j.id) jumpSel.value = null;
    await dbSaveJumps({ songId: song.id, items: jumps.value });
  }
}

// --- Prvky skoku jako samostatné objekty v okně Skoky (Jan, 18. 11. 2026) ----
// Pod každým skokem jsou dva zanořené řádky: „Tlačítko“ a „Značka cíle“.
// Klepnutí na ně = appka skočí na stránku, kde prvek leží, a ROVNOU ho označí
// (rámeček + lze ho táhnout po notách). Když prvek ještě neexistuje, nabídne
// se jeho vytvoření — tři body pro tlačítko, ťuknutí pro značku.
function jumpPartGeom(j, part) {
  if (!j) return null;
  if (part === 'btn') return j.place ? { ...j.place } : null;
  if (!j.toMark) return null;
  const g = jumpMarkGeom(j.toMark);
  return { x: j.toMark.x - g.w / 2, y: j.toMark.y - g.h / 2, w: g.w, h: g.h, page: j.toMark.page };
}
// Označený prvek, pokud opravdu leží na PRÁVĚ zobrazené stránce
function jumpSelOnPage() {
  const sel = jumpSel.value;
  if (!sel) return null;
  const j = jumps.value.find(x => x.id === sel.id);
  if (!j) return null;
  const g = jumpPartGeom(j, sel.part);
  if (!g) return null;
  const pg = g.page != null ? g.page : (sel.part === 'btn' ? j.fromPage : j.toPage);
  if (pg !== currentPage.value) return null;
  return { j, g, part: sel.part, page: pg };
}
async function selectJumpPart(j, part) {
  resetJumpDraft();
  editJump(j);                 // panel = úprava TOHOTO skoku (včetně vzhledu cíle)
  const g = jumpPartGeom(j, part);
  if (!g) {
    // prvek ještě není umístěný → nabídni rovnou jeho vytvoření
    if (part === 'btn') {
      jumpStart.value = j.fromPage; jumpEnd.value = j.toPage;
      startJumpPlace();
      showToast('Tlačítko leží na okraji displeje — naklepej 3 body, kam ho chceš');
    } else {
      jumpStart.value = j.fromPage; jumpEnd.value = j.toPage;
      if (j.toPage !== currentPage.value) await gotoPage(j.toPage);
      startJumpTarget();
    }
    return;
  }
  const pg = g.page != null ? g.page : (part === 'btn' ? j.fromPage : j.toPage);
  jumpSel.value = { id: j.id, part };
  if (pg !== currentPage.value) await gotoPage(pg);
  showToast(part === 'btn'
    ? 'Tlačítko označeno — tažením ho přesuň'
    : 'Značka cíle označena — tažením ji přesuň');
}

// --- Ruční zadání čísla stránky (indikátor nahoře) ---
// Jan: "dalo by se ručně zadat číslo stránky, na kterou chci skočit" — klik na číslo
// v indikátoru stránky otevře zadání; 1-based vstup, uvnitř se pracuje s 0-based currentPage.
const pageGoOpen = ref(false);
const pageGoValue = ref('');
const firstPageValue = ref('');   // „první stránka" pro posun číslování
const thisPageValue = ref('');    // „tato stránka má číslo" pro skok v číslování
const pageGoInputEl = ref(null);
let _pageGoPrevPage = null;   // stránka, ze které jsme zadání otevřeli (Esc = zpět na ni)

function openPageGo() {
  _pageGoPrevPage = currentPage.value;
  // Předvyplní se číslo, které uživatel VIDÍ v notách (tedy včetně posunu).
  pageGoValue.value = String(withOffset(dispPage(currentPage.value)));
  firstPageValue.value = '';
  // Prázdné schválně: předvyplněné číslo by se dalo omylem potvrdit a zrušilo
  // by skok, který na stránce už je. Aktuální číslo je vidět v počítadle.
  thisPageValue.value = '';
  pageGoOpen.value = true;
  // panel se otevře i mimo anotační režim; ostatní mody zavřít, aby se nepřekrývaly
  annotMode.value = false; jumpMode.value = false; bookmarkMode.value = false; sliderOpen.value = false;
  zoomPanelOpen.value = false; rotPanelOpen.value = false;
  pagesPanelOpen.value = false; pagesListOpen.value = false;
  ensurePdfBars();   // čísla taktů z textové vrstvy PDF (u skenů nic nenajde)
  endEdit(); // zrušit výběr prvku — jinak by rámeček zůstal viset přes dialog
  nextTick(() => {
    const el = pageGoInputEl.value;
    if (el) { el.focus(); el.select(); }
  });
}
function closePageGo() {
  pageGoOpen.value = false;
}
// Zadej číslo → skoč na stránku; prázdný/neplatný vstup nebo Esc → zpět na výchozí stránku
function goToTypedPage() {
  const raw = String(pageGoValue.value).trim();
  const n = parseInt(raw, 10);
  pageGoOpen.value = false;
  if (!raw || !Number.isFinite(n)) return;
  // Uživatel píše POŘADÍ ZOBRAZENÝCH stránek (to vidí v počítadle), ne index do PDF.
  // S posunem číslování a skoky se zadané číslo překládá zpět na pořadí.
  const slot = slotForDisplayed(n);
  const target = visiblePages.value[slot];
  if (target == null) return;
  // gotoPage je synchronní fire-and-forget (token v renderCurrent vykreslí jen poslední stránku)
  if (target === currentPage.value && _pageGoPrevPage === target) return;
  gotoPage(target);
}

// --- SKOK NA TAKT (Nov 2026) -----------------------------------------------
// Jan: „Šlo by udělat, že by uživatel mohl skákat na libovolný takt? … v rámci
// dané části skladby, ve které se nachází, by se přemístil na stránku, kde se
// hledaný takt nachází. Pokud tam tento konkrétní takt není, tak to skočí na
// ten nejbližší známý.“
// Zdroj pravdy jsou ČÍSLA TAKTŮ VLOŽENÁ NÁSTROJEM (anotace s `barNum`) — ta
// jsou přesná a uživatel je vidí na papíře. Automatická detekce z osnov se
// záměrně nepoužívá (u skenů nefunguje, u vektorových PDF dělá chyby; špatný
// skok při koncertě je horší než žádný), viz references/pdf-score-geometry.md.
const barGoValue = ref('');
// Čísla taktů PŘEČTENÁ Z PDF (textová vrstva) — u not z notačních programů
// tam čísla taktů opravdu jsou jako text, takže se nemusí nic doťukávat.
// U skenů je seznam prázdný a platí jen ručně vložená čísla.
const pdfBars = ref([]);
const barScanning = ref(false);
const _barScanned = new Set();      // song.id, u kterých už pokus proběhl
let _barScanToken = 0;              // ochrana proti dopsání indexu z jiné skladby
async function ensurePdfBars() {
  const s = song;
  if (!s || !s.id || !s.data) return;
  if (_barScanned.has(s.id) || barScanning.value) return;
  const token = ++_barScanToken;
  barScanning.value = true;
  try {
    const found = await readBarNumbers(s);
    if (token !== _barScanToken) return;      // mezitím jiná skladba
    pdfBars.value = found;
    _barScanned.add(s.id);
  } catch (e) {
    if (token === _barScanToken) { pdfBars.value = []; _barScanned.add(s.id); }
  } finally {
    if (token === _barScanToken) barScanning.value = false;
  }
}
// Nová skladba = index z PDF je neplatný (ať se nescannuje dvakrát).
function resetBarScan() {
  _barScanToken++;
  pdfBars.value = [];
  barScanning.value = false;
  _pageNumsCache.clear();     // čísla z textové vrstvy staré skladby neplatí
  _layerScaleCache.clear();
}
// Index známých taktů: číslo → stránka. Řazeno podle stránky a svislé polohy,
// takže stejné číslo na dvou místech (repetice) drží pořadí, v jakém jde hudba.
// Ruční anotace mají PŘEDNOST před číslem z PDF (uživatel je vidí na papíře
// a může je opravit, kdežto automatika se může splést).
const barIndex = computed(() => {
  const byKey = new Map();
  const add = (e, manual) => {
    const key = e.page + '@' + e.n;
    const prev = byKey.get(key);
    if (prev && (prev.manual || !manual)) return;
    byKey.set(key, { ...e, manual });
  };
  for (const it of annotations.value.items) {
    if (!it || !it.barNum) continue;
    const n = parseInt(String(it.text == null ? '' : it.text).trim(), 10);
    if (!Number.isFinite(n)) continue;
    add({ n, page: it.page, y: Number(it.y) || 0, x: Number(it.x) || 0, src: 'annot' }, true);
  }
  for (const e of pdfBars.value) add({ ...e }, false);
  const out = [...byKey.values()];
  out.sort((a, b) => (a.page - b.page) || (a.y - b.y) || (a.x || 0) - (b.x || 0));
  return out;
});
// Poslední známý index taktu PŘED danou stránkou = odkud má navazovat
// číslování, když systém sám vytištěné číslo nemá (Jan, listopad 2026:
// „ne podle pole Další, ale podle posledního indexu předchozí stránky“).
// Bere se v pořadí, v jakém jde hudba (stránka → y → x), takže poslední
// záznam je skutečně poslední takt před touhle stránkou.
function lastBarIndexBefore(page) {
  let best = null;
  for (const e of barIndex.value) {
    if (!e || !(e.page < page)) continue;
    if (!best || e.page > best.page
        || (e.page === best.page && (e.y > best.y || (e.y === best.y && e.x > best.x)))) best = e;
  }
  return best ? best.n : null;
}
// Známé takty jen v části, kde právě stojíme (část = od záložky k záložce).
// Bez záložek nebo mimo ně = celá skladba.
function barScope() {
  const all = barIndex.value;
  const vi = visibleIndex.value;
  const sec = bmSections.value.length ? bmSectionAt(vi) : null;
  if (!sec) return all;
  const pages = new Set(visiblePages.value.slice(sec.start, sec.end + 1));
  return all.filter(e => pages.has(e.page));
}
// Najdi cíl: přesné číslo, jinak NEJBLIŽŠÍ známý (při stejné vzdálenosti ten
// nižší — noty jdou dopředu, dozadu se vrací jen výjimečně).
// ZVÝRAZNĚNÍ TAKTU PO SKOKU: rámeček kolem taktu, do kterého se skočilo, aby
// ho uživatel hned našel (Jan, listopad 2026). Šířka = do dalšího čísla taktu
// na téže stránce; výška = do dalšího systému (číslo dalšího systému je níž).
// Sám zmizí po 4 s, aby nepřekážel při hraní.
const barJumpMark = ref(null);
let barJumpTimer = null;
function markBarJump(t) {
  if (!t || t.x == null || t.y == null) return;
  const items = annotations.value.items
    .filter(it => it && it.barNum && it.page === t.page && it.x != null && it.y != null);
  // Čísla TÉHOŽ systému (číslo dalšího taktu je na stejné výšce, jiný systém
  // je o desítky bodů níž) — bez toho se šířka brala z jiného systému a rámeček
  // končil uprostřed taktu.
  const sameSys = items.filter(it => Math.abs(it.y - t.y) < 80).sort((a, b) => a.x - b.x);
  const right = sameSys.filter(it => it.x > t.x + 4)[0];
  const below = items.filter(it => it.y > t.y + 8).sort((a, b) => a.y - b.y)[0];
  let w = right ? right.x - t.x : 0;
  if (!w && sameSys.length >= 2) {
    const gaps = [];
    for (let i = 1; i < sameSys.length; i++) gaps.push(sameSys[i].x - sameSys[i - 1].x);
    gaps.sort((a, b) => a - b);
    w = gaps[Math.floor((gaps.length - 1) / 2)] || 0;
  }
  w = Math.max(30, w || 90);
  // Výška = k dalšímu systému (rámeček tak obejme i klavírní osnovy), max 620 px.
  const h = Math.max(40, Math.min(below ? below.y - t.y - 8 : 260, 620));
  barJumpMark.value = { page: t.page, x: t.x, y: t.y, w, h };
  if (barJumpTimer) clearTimeout(barJumpTimer);
  barJumpTimer = setTimeout(() => { barJumpMark.value = null; }, 4000);
}
function findBarTarget(n) {
  const list = barScope();
  if (!list.length) return null;
  const exact = list.filter(e => e.n === n);
  if (exact.length) {
    // Víc výskytů (repetice): ber první, který není před aktuální stránkou.
    const ahead = exact.find(e => e.page >= currentPage.value);
    return { ...(ahead || exact[0]), exact: true };
  }
  let best = null;
  for (const e of list) {
    const d = Math.abs(e.n - n);
    if (!best || d < best.d || (d === best.d && e.n < best.n)) best = { ...e, d };
  }
  return best ? { ...best, exact: false } : null;
}
function goToTypedBar() {
  const raw = String(barGoValue.value).trim();
  const n = parseInt(raw, 10);
  if (!raw || !Number.isFinite(n)) return;
  const t = findBarTarget(n);
  if (!t) {
    showToast('Žádná čísla taktů — očísluj je nástrojem 1');
    return;
  }
  pageGoOpen.value = false;
  // Stejné číslo taktu na víc stránkách: vždy ber stránku, kde hudba pokračuje.
  if (t.page === currentPage.value) {
    showToast(t.exact ? 'Už jsi na taktu ' + n : 'Nejbližší známý takt ' + t.n);
    markBarJump(t);
    return;
  }
  gotoPage(t.page);
  markBarJump(t);
  showToast(t.exact
    ? 'Takt ' + n + ' — stránka ' + withOffset(dispPage(t.page))
    : 'Takt ' + n + ' tu není — nejbližší známý ' + t.n + ' (stránka ' + withOffset(dispPage(t.page)) + ')');
}

// --- ZNAČKY (písmena / čísla záchytných bodů) — Jan, listopad 2026 ---
// Záchytné body v notách se značí různě: písmeny (A, B, C…), čísly v rámečcích
// nebo velkými čísly. Nástroj na skoky na takty je na čísla taktů, tohle je
// jeho obdoba pro ZNAČKY — ale BEZ automatické indexace: uživatel ťukne na
// místo značky a opíše, co tam stojí (appka značky nečte).
//
// Ukládá se jako anotace s příznakem `mk` (nikdy se nekreslí do not, jsou to
// jen indexy pro skok) — díky tomu s ní projde historie i export.
//
// Skoky platí v rozsahu AKTUÁLNÍ ZÁLOŽKY (záložky dělí dílo na ucelené části);
// když žádné záložky nejsou, hledá se v celém díle. Když přesná značka není,
// skočí na nejbližší — u čísel číselně, u písmen abecedně.
const mkPanelOpen = ref(false);
const mkPickMode = ref(false);       // čeká na ťuknutí do not
const mkInsertAt = ref(null);        // { page, x, y } — kam se značka vloží
const mkLabel = ref('');             // co uživatel opsal
const mkJumpValue = ref('');
const mkInputEl = ref(null);
// Správa značek = stejné ovládání jako u záložek (Jan, Nov 2026):
// pořadí tažením (mkOrder), přejmenování na řádku, smazání.
const mkOrder = ref(null);           // pole id v ručním pořadí (null = výchozí řazení)
// Zobrazit značky v notách jako text (výchozí NE — jsou jen neviditelný index).
// Ukládá se k anotacím skladby, takže si každá skladba drží svůj stav.
const mkVisible = ref(false);
// Velikost písma značek (Jan, 20. 11. 2026) — jedno nastavení pro celou skladbu,
// stejné tlačítko S/M/L jako u vzhledu skoků. Ukládá se k anotacím (`mkSize`).
const MARK_SIZES = [{ k: 12, t: 'S' }, { k: 18, t: 'M' }, { k: 26, t: 'L' }];
const mkSize = ref(12);
// Po načtení skladby se přepínač nastaví podle skutečné velikosti značek, aby
// svítilo to, co je v notách (starší data mohla mít jinou velikost).
function syncMkSizeFromItems() {
  const m = annotations.value.items.find(i => i && i.mk && Number.isFinite(i.size));
  if (m) mkSize.value = m.size;
}
const mkEditingId = ref(null);
const mkEditText = ref('');
const mkEditInput = ref(null);
const mkDragId = ref(null);
const mkGapIndex = ref(-1);
const mkRowH = ref(0);
let _mkDrag = null;

const marks = computed(() => (annotations.value.items || [])
  .filter(it => it && it.mk && Number.isFinite(Number(it.x)) && Number.isFinite(Number(it.y)))
  .map(it => ({ id: it.id, page: it.page, x: Number(it.x), y: Number(it.y),
                text: String(it.text == null ? '' : it.text).trim() }))
  .filter(m => m.text));

// Záložka, ve které právě stojíme (null = žádné záložky / mimo ně).
const marksSection = computed(() => {
  const vi = visibleIndex.value;
  return bmSections.value.length ? bmSectionAt(vi) : null;
});
const marksScoped = computed(() => {
  const sec = marksSection.value;
  if (!sec) return marks.value;
  const pages = new Set(visiblePages.value.slice(sec.start, sec.end + 1));
  return marks.value.filter(m => pages.has(m.page));
});
const isMarkNumber = (t) => /^-?\d+$/.test(String(t).trim());
// VÝCHOZÍ pořadí v seznamu: VZESTUPNĚ PODLE STRÁNEK (Jan, 20. 11. 2026:
// „značky se nesmí řadit podle abecedy, musí se řadit vzestupně podle stránek“).
// U značek na stejné stránce rozhoduje jejich výška v notách (y) — tedy to,
// co je na papíře výš. Ruční přerovnání tažením (`mkOrder`) má přednost a drží
// se i po reloadu.
const marksDefaultOrdered = computed(() => [...marks.value]
  .sort((a, b) => a.page - b.page || a.y - b.y));
const marksOrdered = computed(() => {
  const byId = new Map(marks.value.map(m => [m.id, m]));
  const ids = [];
  const seen = new Set();
  for (const id of (Array.isArray(mkOrder.value) ? mkOrder.value : [])) {
    if (byId.has(id) && !seen.has(id)) { seen.add(id); ids.push(id); }
  }
  for (const m of marksDefaultOrdered.value) {
    if (!seen.has(m.id)) { seen.add(m.id); ids.push(m.id); }
  }
  return ids.map(id => byId.get(id)).filter(Boolean);
});
const mkScopeHint = computed(() => {
  const sec = marksSection.value;
  const n = marks.value.length;
  if (!sec) return 'Bez záložek se skok hledá v celém díle · značek celkem ' + n + '.';
  return 'Skok hledá v této záložce (od str. ' + withOffset(dispPage(visiblePages.value[sec.start]))
    + ' do ' + withOffset(dispPage(visiblePages.value[sec.end])) + ') · značek celkem ' + n + '.';
});

function openMarks() {
  if (mkPanelOpen.value) { closeMarks(); return; }
  mkPanelOpen.value = true;
  annotMode.value = false;
  barnumMode.value = false;
  jumpMode.value = false;
  bookmarkMode.value = false;
  zoomPanelOpen.value = false; rotPanelOpen.value = false;
  pagesPanelOpen.value = false; pagesListOpen.value = false;
  sliderOpen.value = false; sharePanelOpen.value = false;
  endEdit();
  _mkPanelHiddenForPick = false;
  cancelMarkPick();
  cancelMarkInsert();
  cancelMarkEdit();
}
async function closeMarks() {
  // Rozepsané přejmenování se při zavření uloží (zavření panelu = potvrzení),
  // stejně jako u záložek.
  if (mkEditingId.value) await commitMarkEdit();
  _mkPanelHiddenForPick = false;   // zavíráme schválně → nesmí se vrátit
  mkPanelOpen.value = false;
  cancelMarkPick();
  cancelMarkInsert();
}
// Okno Značek při výběru místa PŘEKÁŽÍ (přes noty se pak nedá trefit, kam
// značka patří) — Jan, 27. 11. 2026: „po kliknutí na Přidat značku by mělo
// zmizet okno se značkami, po vložení se může zase zobrazit“. Skrytí si
// pamatujeme, aby se po ťuknutí do not okno vrátilo i s polem pro text.
let _mkPanelHiddenForPick = false;
function hideMarksPanelForPick() {
  _mkPanelHiddenForPick = mkPanelOpen.value;
  if (_mkPanelHiddenForPick) mkPanelOpen.value = false;
}
function showMarksPanelAfterPick() {
  const was = _mkPanelHiddenForPick;
  _mkPanelHiddenForPick = false;
  if (was) mkPanelOpen.value = true;
}
// HORNÍ LIŠTA při vkládání také překáží (Jan, 27. 11. 2026: „a stejně tak by
// měla zmizet i horní lišta. Při každém vkládání.“) — na dobu, kdy appka čeká
// na ťuknutí do not, ji schováme a hned po ťuknutí (nebo zrušení) vrátíme.
// Kdo ji měl schovanou sám, tomu ji nevracíme. Řídí se to STAVEM režimů, takže
// pokrývá i všechny cesty zrušení (✕, jiný nástroj, zavření panelu).
let _barHiddenForPick = false;
function hideTopBarForPick() {
  if (barHidden.value) return;          // uživatel ji má schovanou sám
  _barHiddenForPick = true;
  barHidden.value = true;
  try { localStorage.setItem('topbarHidden', '1'); } catch (e) { /* nic */ }
}
function showTopBarAfterPick() {
  if (!_barHiddenForPick) return;
  _barHiddenForPick = false;
  barHidden.value = false;
  try { localStorage.setItem('topbarHidden', '0'); } catch (e) { /* nic */ }
}
watch([mkPickMode, jumpPlaceMode, jumpTargetMode], (now) => {
  if (now.some(Boolean)) hideTopBarForPick();
  else showTopBarAfterPick();
});
function startMarkPick() {
  if (mkPickMode.value) { cancelMarkPick(); showMarksPanelAfterPick(); return; }
  mkPickMode.value = true;
  mkInsertAt.value = null;
  hideMarksPanelForPick();
  // Vrstva musí ťuknutí přijmout, ale BEZ anotačního módu (Jan: „při vkládání
  // značky se zapíná anotační mód, to bych nedělal“). `.annot-layer` dostane
  // `active` (pointer-events: auto) přímo přes mkPickMode — viz :class výše.
  showToast('Ťukni na místo značky v notách', 4000);
}
function cancelMarkPick() {
  if (!mkPickMode.value) return;
  mkPickMode.value = false;
}
function cancelMarkInsert() {
  mkInsertAt.value = null;
  mkLabel.value = '';
}
// Ťuknutí do not ve režimu výběru značky (volá se z onLayerDown).
function pickMarkAt(p) {
  if (!p) return;
  _mkPickedAt = Date.now();
  mkInsertAt.value = { page: currentPage.value, x: Math.round(p.x), y: Math.round(p.y) };
  mkPickMode.value = false;
  mkLabel.value = '';
  // Okno Značek se vrací — v něm je pole „Co je v notách?“ i tlačítko Uložit.
  showMarksPanelAfterPick();
  showToast('Opis, co v notách stojí, a ulož', 4000);
  nextTick(() => { const el = mkInputEl.value; if (el) { el.focus(); el.select(); } });
}
function pickMarkForEdit(it) {
  // setTool('edit') sám zavře okno Značek a `watch(tool)` po něm zavolá endEdit —
  // nastavit výběr hned by ho ten watch smazal (stejná past jako po vložení textu).
  const id = it.id;
  setTool('edit');
  nextTick(() => {
    if (annotations.value.items.some(x => x.id === id)) editingId.value = id;
  });
}
async function saveMark() {
  const text = String(mkLabel.value || '').trim();
  const at = mkInsertAt.value;
  if (!text) { showToast('Napiš, co v notách stojí (A, B, 7…)', 4000); return; }
  if (!at) { showToast('Nejdřív ťukni na místo značky', 4000); return; }
  pushHistory();
  const items = annotations.value.items;
  const dup = items.find(it => it && it.mk && it.page === at.page
    && Math.abs(Number(it.x) - at.x) < 40 && Math.abs(Number(it.y) - at.y) < 40);
  if (dup) {
    dup.text = text;
  } else {
    items.push({
      id: crypto.randomUUID(), page: at.page,
      tool: 'text', mk: true, hidden: true,
      text, size: mkSize.value, color: '#0b6bff', opacity: 1, border: false,
      x: at.x, y: at.y,
    });
    // Ruční pořadí: nová značka jde na konec seznamu (nikdy nepřeskočí
    // značky, které si uživatel přerovnal).
    if (Array.isArray(mkOrder.value)) mkOrder.value = [...mkOrder.value, items[items.length - 1].id];
  }
  saveAnnotations();
  cancelMarkInsert();
  showToast('Značka „' + text + '“ ' + (dup ? 'přepsána' : 'přidána')
    + ' — str. ' + withOffset(dispPage(at.page)));
}
// Velikost písma všech značek skladby (i pro nově přidané).
async function setMarkSize(k) {
  if (mkSize.value === k) return;
  pushHistory();
  mkSize.value = k;
  for (const it of annotations.value.items) {
    if (it && it.mk) it.size = k;
  }
  await flushAnnotations();
  showToast('Velikost značek: ' + (MARK_SIZES.find(s => s.k === k) || {}).t);
}

// Přepínač „v notách jako text" — ploché tlačítko, stav jen při klepnutí.
async function toggleMarkVisible() {
  mkVisible.value = !mkVisible.value;
  await flushAnnotations();
  showToast(mkVisible.value
    ? 'Značky se v notách zobrazují jako text'
    : 'Značky jsou jen neviditelný index');
}

function deleteMark(m) {
  if (!m) return;
  pushHistory();
  annotations.value.items = annotations.value.items.filter(it => !(it && it.id === m.id));
  // Pořadí drží jen existující značky (mrtvé id by se jinak hromadily).
  if (Array.isArray(mkOrder.value)) mkOrder.value = mkOrder.value.filter(id => id !== m.id);
  if (mkEditingId.value === m.id) cancelMarkEdit();
  saveAnnotations();
  showToast('Značka „' + m.text + '“ smazána');
}
// Najdi cíl skoku: přesná značka, jinak NEJBLIŽŠÍ (číslo číselně, písmeno
// abecedně). Při stejné vzdálenosti vyhrává dřívější (abecedně/číselně níž).
function findMarkTarget(raw) {
  const q = String(raw || '').trim();
  if (!q) return null;
  const list = marksScoped.value.length ? marksScoped.value : marks.value;
  if (!list.length) return null;
  const exact = list.filter(m => m.text.toLocaleLowerCase('cs') === q.toLocaleLowerCase('cs'));
  if (exact.length) {
    const ahead = exact.find(m => m.page >= currentPage.value);
    return { ...(ahead || exact[0]), exact: true };
  }
  const isNum = isMarkNumber(q);
  const pool = list.filter(m => isMarkNumber(m.text) === isNum);
  const use = pool.length ? pool : list;
  if (isNum) {
    const n = Number(q);
    let best = null;
    for (const m of use) {
      const d = Math.abs(Number(m.text) - n);
      if (!best || d < best.d || (d === best.d && Number(m.text) < Number(best.text))) {
        best = { ...m, d };
      }
    }
    return best ? { ...best, exact: false } : null;
  }
  const key = q.toLocaleUpperCase('cs');
  let best = null;
  for (const m of use) {
    const t = m.text.toLocaleUpperCase('cs');
    const d = Math.abs(t.charCodeAt(0) - key.charCodeAt(0));
    if (!best || d < best.d || (d === best.d && t < best.text.toLocaleUpperCase('cs'))) {
      best = { ...m, d };
    }
  }
  return best ? { ...best, exact: false } : null;
}
// Zvýraznění značky po skoku — stejný rámeček jako u taktů, jen kolem značky.
function markMarkJump(t) {
  if (!t || t.x == null || t.y == null) return;
  const same = marks.value
    .filter(m => m.page === t.page && Math.abs(m.y - t.y) < 30 && m.x > t.x + 4)
    .sort((a, b) => a.x - b.x)[0];
  const w = Math.max(34, Math.min(same ? same.x - t.x : 46, 160));
  barJumpMark.value = { page: t.page, x: t.x - 8, y: t.y - 24, w: w + 16, h: 48 };
  if (barJumpTimer) clearTimeout(barJumpTimer);
  barJumpTimer = setTimeout(() => { barJumpMark.value = null; }, 4000);
}
function goToTypedMark() {
  const raw = String(mkJumpValue.value || '').trim();
  if (!raw) return;
  const t = findMarkTarget(raw);
  if (!t) {
    showToast('Žádné značky — přidej je tlačítkem „Přidat značku“', 5000);
    return;
  }
  if (t.page !== currentPage.value) gotoPage(t.page);
  markMarkJump(t);
  showToast(t.exact
    ? 'Značka ' + t.text + ' — str. ' + withOffset(dispPage(t.page))
    : 'Značka ' + raw + ' tu není — nejbližší ' + t.text
      + ' (str. ' + withOffset(dispPage(t.page)) + ')');
  mkJumpValue.value = '';
}
function goMark(m) {
  if (!m) return;
  if (m.page !== currentPage.value) gotoPage(m.page);
  markMarkJump(m);
  showToast('Značka ' + m.text + ' — str. ' + withOffset(dispPage(m.page)));
}

// --- Správa značek: stejné ovládání jako u záložek ---
// (táhlo pro pořadí, přejmenování přímo na řádku, koš). Záměrně zkopírovaná
// logika bm* (ne sdílená abstrakce) — seznam záložek je odladěný a nemá se
// čeho dotknout; tady jde jen o jiná data.
function mkNoop() {}

// Skupiny seznamu = ZÁLOŽKY (Jan, 20. 11. 2026: „statické názvy záložek a pod
// nimi jednotlivé značky“). Nadpis je jen text záložky, needituje se tu.
// Bez záložek je jeden seznam bez nadpisu; prázdné skupiny se nevykreslují.
const mkGroups = computed(() => {
  const ordered = marksOrdered.value;
  const secs = bmSections.value;
  if (!secs.length) return [{ key: 'all', title: '', marks: ordered }];
  const groups = [];
  const used = new Set();
  for (const sec of secs) {
    const pages = new Set(visiblePages.value.slice(sec.start, sec.end + 1));
    const ms = ordered.filter(m => pages.has(m.page));
    for (const m of ms) used.add(m.id);
    if (!ms.length) continue;                      // prázdná záložka = jen šum
    const b = (bookmarks.value || []).find(x => x && x.page === sec.page);
    const label = b && b.label ? String(b.label).trim() : '';
    groups.push({
      key: 'sec-' + sec.page,
      title: label || 'str. ' + withOffset(dispPage(sec.page)),
      marks: ms,
    });
  }
  const rest = ordered.filter(m => !used.has(m.id));   // značky před 1. záložkou
  if (rest.length) groups.push({ key: 'rest', title: 'Mimo záložky', marks: rest });
  return groups;
});
// Řádky pro vykreslení — prázdný slot (gap) patří do skupiny tažené značky.
const mkGroupsView = computed(() => mkGroups.value.map((g) => {
  const dragId = mkDragId.value;
  const di = dragId ? g.marks.findIndex(m => m.id === dragId) : -1;
  const rows = g.marks.map(m => ({ k: m.id, m, gap: false }));
  if (di < 0 || mkGapIndex.value < 0) return { ...g, rows };
  const rest = rows.filter((_, i) => i !== di);
  const gi = Math.max(0, Math.min(rest.length, mkGapIndex.value));
  rest.splice(gi, 0, { k: '__mk_gap__', m: null, gap: true });
  return { ...g, rows: rest };
}));

function setMkEditInput(el) { mkEditInput.value = el; }
function startMarkEdit(m) {
  if (!m) return;
  mkEditingId.value = m.id;
  mkEditText.value = m.text || '';
  nextTick(() => {
    const el = mkEditInput.value;
    if (el) { el.focus(); el.select?.(); }
  });
}
function cancelMarkEdit() {
  mkEditingId.value = null;
  mkEditText.value = '';
}
async function commitMarkEdit() {
  const id = mkEditingId.value;
  if (!id) return;
  const it = annotations.value.items.find(x => x && x.id === id);
  const text = String(mkEditText.value || '').trim();
  // Prázdný text by značku z rejstříku vyhodil (nemá co hledat) — zahodit.
  if (it && text && String(it.text == null ? '' : it.text).trim() !== text) {
    pushHistory();
    it.text = text;
    await flushAnnotations();
    showToast('Značka přejmenována na „' + text + '“');
  }
  cancelMarkEdit();
}

function mkDetach() {
  window.removeEventListener('pointermove', mkDragMove, true);
  window.removeEventListener('pointerup', mkDragEnd, true);
  window.removeEventListener('pointercancel', mkDragCancel, true);
}
function mkCleanup() {
  const d = _mkDrag;
  _mkDrag = null;
  mkDetach();
  if (d) {
    if (d.ghost && d.ghost.parentNode) d.ghost.parentNode.removeChild(d.ghost);
    if (d.handle && d.pointerId != null) {
      try { d.handle.releasePointerCapture(d.pointerId); } catch (err) { /* ignorovat */ }
    }
  }
  mkDragId.value = null;
  mkGapIndex.value = -1;
}
function mkMakeGhost(d) {
  const g = d.row.cloneNode(true);
  g.classList.add('jp-ghost');
  g.style.position = 'fixed';
  g.style.left = d.rect.left + 'px';
  g.style.top = d.rect.top + 'px';
  g.style.width = d.rect.width + 'px';
  g.style.height = d.rect.height + 'px';
  g.style.margin = '0';
  g.style.pointerEvents = 'none';
  g.style.zIndex = '9999';
  g.style.transform = 'translate3d(0, 0, 0)';
  document.body.appendChild(g);
  return g;
}
function mkDragStart(e, m) {
  if (_mkDrag) return;
  if (e.pointerType === 'mouse' && e.button !== 0) return;
  const handle = e.currentTarget;
  const row = handle.closest('.jp-item');
  // Pořadí se přerovnává JEN UVNITŘ skupiny (záložky) — přetažení do cizí
  // záložky by značku posunulo jinam, než kde v notách opravdu je.
  const list = handle.closest('.mk-group');
  if (!row || !list) return;
  const els = Array.from(list.querySelectorAll('.jp-item'));
  const rect = row.getBoundingClientRect();
  _mkDrag = {
    id: m.id, handle, row, list, pointerId: e.pointerId,
    startY: e.clientY, rect, grab: e.clientY - rect.top,
    from: els.indexOf(row),
    groupIds: els.map(el => el.getAttribute('data-mk-id')).filter(Boolean),
    rows: els.map(el => { const r = el.getBoundingClientRect(); return { top: r.top, h: r.height }; }),
    moved: false, ghost: null,
  };
  try { handle.setPointerCapture(e.pointerId); } catch (err) { /* ignorovat */ }
  window.addEventListener('pointermove', mkDragMove, { capture: true, passive: false });
  window.addEventListener('pointerup', mkDragEnd, true);
  window.addEventListener('pointercancel', mkDragCancel, true);
  e.stopPropagation();
  e.preventDefault();
}
function mkDragMove(e) {
  const d = _mkDrag;
  if (!d) return;
  if (d.pointerId != null && e.pointerId != null && e.pointerId !== d.pointerId) return;
  if (e.cancelable) e.preventDefault();
  if (!d.moved) {
    if (Math.abs(e.clientY - d.startY) < 6) return;
    d.moved = true;
    mkRowH.value = d.rect.height;
    d.ghost = mkMakeGhost(d);
    mkDragId.value = d.id;
    mkGapIndex.value = d.from;
  }
  if (d.ghost) d.ghost.style.transform = `translate3d(0, ${e.clientY - d.startY}px, 0)`;
  const center = e.clientY - d.grab + d.rect.height / 2;
  let target = 0;
  for (let k = 0; k < d.rows.length; k++) {
    if (k === d.from) continue;
    if (d.rows[k].top + d.rows[k].h / 2 < center) target++;
  }
  if (target !== mkGapIndex.value) mkGapIndex.value = target;
}
async function mkDragEnd(e) {
  const d = _mkDrag;
  if (!d) return;
  if (e && d.pointerId != null && e.pointerId != null && e.pointerId !== d.pointerId) return;
  const moved = d.moved;
  const id = d.id;
  const target = mkGapIndex.value;
  const groupIds = d.groupIds.slice();
  mkCleanup();
  if (!moved) return;
  const from = groupIds.indexOf(id);
  if (from < 0) return;
  const [item] = groupIds.splice(from, 1);
  const to = Math.max(0, Math.min(groupIds.length, target));
  groupIds.splice(to, 0, item);
  if (to === from) return;
  // Nové pořadí skupiny se vloží na místa, kde ty značky v globálním pořadí
  // stojí — ostatní záložky si tím drží svoje.
  const full = marksOrdered.value.map(m => m.id);
  const set = new Set(groupIds);
  const pos = [];
  full.forEach((x, i) => { if (set.has(x)) pos.push(i); });
  pos.forEach((p, i) => { full[p] = groupIds[i]; });
  mkOrder.value = full;     // ruční pořadí → drží se i po reloadu
  await flushAnnotations();
}
function mkDragCancel() { mkCleanup(); }

// --- Záložky (konkrétní stránky) ---
function resetBookmarkEdit() {
  bookmarkEditingId.value = null;
  bmEditLabel.value = '';
  bmEditPage.value = '';
}
async function closeBookmarkPanel() {
  // Rozepsaný název na řádku se při zavření uloží (uzavření panelu = potvrzení).
  if (bookmarkEditingId.value) await commitBookmarkEdit();
  bookmarkMode.value = false;
  bookmarkLabel.value = '';
}
function openBookmark() {
  // Opětovný tap na tlačítko záložek panel ZAVŘE (jinak se dal jen otevřít
  // a ven se šlo přes "Zavřít" v panelu).
  if (bookmarkMode.value) {
    closeBookmarkPanel();
    return;
  }
  bookmarkMode.value = true;
  mkPanelOpen.value = false;   // jiný panel → Značky zavřít
  annotMode.value = false;  // jiný panel → vypnout anotaci
  zoomPanelOpen.value = false;
  rotPanelOpen.value = false;
  pagesPanelOpen.value = false; pagesListOpen.value = false;
  sliderOpen.value = false;
  endEdit();               // a zrušit výběr prvku (rámeček by zůstal viset)
  bookmarkLabel.value = '';
  resetBookmarkEdit();
}
async function saveBookmark() {
  // Horní pole zakládá VÝHRADNĚ novou záložku na aktuální stránce.
  const label = bookmarkLabel.value.trim();
  if (bookmarks.value.some(x => x.page === currentPage.value)) { openBookmark(); return; }
  bookmarks.value.push({ id: crypto.randomUUID(), page: currentPage.value, label });
  // Nová záložka se zařadí vzestupně podle stránky — ale jen dokud si uživatel
  // pořadí nepřerovnal ručně (od té chvíle si drží své pořadí, Janovo rozhodnutí).
  // POZOR: v <script setup> se ref v JS NEODVÍJÍ sám — musí se přes .value,
  // jinak je `!bmManualOrder` vždy false a řazení se nikdy neprovede.
  if (!bmManualOrder.value) {
    bookmarks.value.sort((a, b) => a.page - b.page);
  }
  await dbSaveBookmarks({ songId: song.id, items: bookmarks.value, manualOrder: bmManualOrder.value }); // ruční pořadí
  bookmarkMode.value = false;
  bookmarkLabel.value = '';
  resetBookmarkEdit();
}
// Úprava názvu PŘÍMO NA ŘÁDKU (Jan, Oct 2026): tužka otevře input v tomtéž
// řádku, kde záložka je. Horní pole pro novou záložku se NEPOUŽÍVÁ — dřív se
// název přesouval nahoru a nebylo poznat, kterou záložku uživatel mění.
function startBookmarkEdit(b) {
  bookmarkEditingId.value = b.id;
  bmEditLabel.value = b.label || '';
  // Stránka se předvyplní ČÍSLEM, které uživatel vidí v notách (včetně posunu
  // číslování), aby se do pole psalo stejné číslo jako do „Přejít na stránku“.
  bmEditPage.value = String(withOffset(dispPage(b.page)));
  nextTick(() => {
    const el = bmEditInput.value;
    if (el) { el.focus(); el.select?.(); }
  });
}
function cancelBookmarkEdit() {
  resetBookmarkEdit();
}
// Přepnutí mezi dvěma poli na řádku (stránka ↔ název) nesmí uložit a zavřít
// úpravu: tapem na druhé pole vyhodí to první `blur`, který by jinak commitl
// a input zmizel. Krátké okno po stisku pole proto commit ignoruje.
let _bmFieldDownUntil = 0;
function bmEditFieldDown() { _bmFieldDownUntil = Date.now() + 300; }
async function commitBookmarkEdit() {
  if (Date.now() < _bmFieldDownUntil) return;   // jen přesun fokusu, ne uložení
  const id = bookmarkEditingId.value;
  if (!id) return;
  const b = bookmarks.value.find(x => x.id === id);
  if (!b) { resetBookmarkEdit(); return; }
  const label = bmEditLabel.value.trim();
  // STRÁNKA: uživatel píše číslo, které vidí (počítadlo / přejít na stránku).
  // Překládá se zpět na index do PDF přes slotForDisplayed, aby fungovalo
  // i s posunem číslování a skoky v číslech. Neplatné číslo = stránka se nemění.
  let page = b.page;
  const rawPage = String(bmEditPage.value).trim();
  const n = parseInt(rawPage, 10);
  if (rawPage && Number.isFinite(n)) {
    const target = visiblePages.value[slotForDisplayed(n)];
    if (target != null && target !== b.page) page = target;
  }
  if (b.label !== label || b.page !== page) {
    b.label = label;
    b.page = page;
    // Ruční pořadí: po změně stránky by záložka zůstala na místě podle starého
    // čísla — když si uživatel pořadí nepřerovnal, srovná se podle stránky.
    if (!bmManualOrder.value) bookmarks.value.sort((x, y) => x.page - y.page);
    await dbSaveBookmarks({ songId: song.id, items: bookmarks.value, manualOrder: bmManualOrder.value });
  }
  resetBookmarkEdit();
}
// --- Řazení záložek tažením za táhlo (drag & drop) ---
// Jan: v úpravě záložek chce měnit pořadí tažením, ne šipkami.
// Jan (Nov 2026): „při pohybu ducha musí být přesně vidět, kde se pohybuje“
// a „po přemístění občas zůstane označená a pak se přemístí jinam“.
// Proto se seznam během tažení NIKDY nemutuje: tažený řádek se z výpisu vyjme,
// na jeho cílové místo se kreslí prázdný slot (bmGapIndex) a pod prstem plave
// klon řádku („duch“). Pořadí se přepíše jediným splice až při puštění a do
// IndexedDB jde jeden zápis. Posluchače visí na window (capture), takže i když
// prohlížeč při dotyku ztratí pointer capture, stav se vždy uklidí.
const bmDragId = ref(null);       // id záložky, která se právě táhne (jen vizuální stav)
const bmGapIndex = ref(-1);       // index slotu, kam položka spadne
const bmRowH = ref(0);            // výška řádku pro prázdný slot
const bmManualOrder = ref(false); // uživatel si pořadí přerovnal ručně → už needit podle stránky
let _bmDrag = null;
let _bmSaveTimer = null;

const bmRowsView = computed(() => {
  const arr = bookmarks.value || [];
  const dragId = bmDragId.value;
  const plain = () => arr.map(b => ({ k: b.id, b, gap: false }));
  if (!dragId || bmGapIndex.value < 0) return plain();
  const di = arr.findIndex(x => x.id === dragId);
  if (di < 0) return plain();
  const rest = arr.filter((_, i) => i !== di).map(b => ({ k: b.id, b, gap: false }));
  const gi = Math.max(0, Math.min(rest.length, bmGapIndex.value));
  rest.splice(gi, 0, { k: '__bm_gap__', b: null, gap: true });
  return rest;
});

function bmNoop() {}   // dlaždicové touch eventy jen pohlcujeme, ať je .viewer nebere jako swipe

function bmDetach() {
  window.removeEventListener('pointermove', bmDragMove, true);
  window.removeEventListener('pointerup', bmDragEnd, true);
  window.removeEventListener('pointercancel', bmDragCancel, true);
}

// Jediné místo, kde se tažení uklízí — proto nemůže zůstat viset „označený“ řádek.
function bmCleanup() {
  const d = _bmDrag;
  _bmDrag = null;
  bmDetach();
  if (d) {
    if (d.ghost && d.ghost.parentNode) d.ghost.parentNode.removeChild(d.ghost);
    if (d.handle && d.pointerId != null) {
      try { d.handle.releasePointerCapture(d.pointerId); } catch (err) { /* ignorovat */ }
    }
  }
  bmDragId.value = null;
  bmGapIndex.value = -1;
}

function bmMakeGhost(d) {
  const g = d.row.cloneNode(true);
  g.classList.add('bm-ghost');
  g.style.position = 'fixed';
  g.style.left = d.rect.left + 'px';
  g.style.top = d.rect.top + 'px';
  g.style.width = d.rect.width + 'px';
  g.style.height = d.rect.height + 'px';
  g.style.margin = '0';
  g.style.pointerEvents = 'none';
  g.style.zIndex = '9999';
  g.style.transform = 'translate3d(0, 0, 0)';
  document.body.appendChild(g);
  return g;
}

function bmDragStart(e, b) {
  if (_bmDrag) return;
  if (e.pointerType === 'mouse' && e.button !== 0) return;
  const handle = e.currentTarget;
  const row = handle.closest('.jp-item');
  const list = handle.closest('.jp-list');
  if (!row || !list) return;
  const els = Array.from(list.querySelectorAll('.jp-item'));
  const rect = row.getBoundingClientRect();
  _bmDrag = {
    id: b.id, handle, row, list, pointerId: e.pointerId,
    startY: e.clientY, rect, grab: e.clientY - rect.top,
    from: els.indexOf(row),
    // geometrie se zamrazí při startu — během tažení se mění jen slot, ne řádky
    rows: els.map(el => { const r = el.getBoundingClientRect(); return { top: r.top, h: r.height }; }),
    moved: false, ghost: null,
  };
  try { handle.setPointerCapture(e.pointerId); } catch (err) { /* ignorovat */ }
  window.addEventListener('pointermove', bmDragMove, { capture: true, passive: false });
  window.addEventListener('pointerup', bmDragEnd, true);
  window.addEventListener('pointercancel', bmDragCancel, true);
  e.stopPropagation();
  e.preventDefault();
}

function bmDragMove(e) {
  const d = _bmDrag;
  if (!d) return;
  if (d.pointerId != null && e.pointerId != null && e.pointerId !== d.pointerId) return;
  if (e.cancelable) e.preventDefault();
  if (!d.moved) {
    if (Math.abs(e.clientY - d.startY) < 6) return;  // tolerance: tap na táhlo nic neposouvá
    d.moved = true;
    bmRowH.value = d.rect.height;
    d.ghost = bmMakeGhost(d);
    bmDragId.value = d.id;
    bmGapIndex.value = d.from;
  }
  if (d.ghost) {
    d.ghost.style.transform = `translate3d(0, ${e.clientY - d.startY}px, 0)`;
  }
  // Střed ducha proti středům řádků ze startu → slot, který uživatel vidí, je
  // přesně ten, kam položka spadne (žádné půlřádkové překvapení).
  const center = e.clientY - d.grab + d.rect.height / 2;
  let target = 0;
  for (let k = 0; k < d.rows.length; k++) {
    if (k === d.from) continue;
    if (d.rows[k].top + d.rows[k].h / 2 < center) target++;
  }
  if (target !== bmGapIndex.value) bmGapIndex.value = target;
}

function bmDragEnd(e) {
  const d = _bmDrag;
  if (!d) return;
  if (e && d.pointerId != null && e.pointerId != null && e.pointerId !== d.pointerId) return;
  const moved = d.moved;
  const id = d.id;
  const target = bmGapIndex.value;
  bmCleanup();
  if (!moved) return;
  const arr = (bookmarks.value || []).slice();
  const from = arr.findIndex(x => x.id === id);
  if (from < 0) return;
  const [item] = arr.splice(from, 1);
  const to = Math.max(0, Math.min(arr.length, target));
  arr.splice(to, 0, item);
  bookmarks.value = arr;
  if (to !== from) {
    bmManualOrder.value = true;                       // ruční přerovnání → držet toto pořadí
    bmSaveNow();                                      // jeden zápis po dokončení tažení
  }
}
function bmDragCancel() {
  bmCleanup();   // systémové gesto/přerušení: pořadí necháme, jen uklidit stav
}
function bmSaveNow() {
  clearTimeout(_bmSaveTimer);
  _bmSaveTimer = null;
  return dbSaveBookmarks({ songId: song.id, items: bookmarks.value, manualOrder: bmManualOrder.value });
}

// Aktivní záložka v dolní liště (Jan, Nov 2026): svítí po CELOU dobu, co se
// uživatel pohybuje v její části — od stránky záložky až do stránky té
// následující. Dřív se zvýrazňovala jen přesná stránka záložky (`b.page ===
// currentPage`), takže při listování nebylo vidět, ve které části skladby jsme.
// Počítá se podle stránek (nejvyšší záložka, jejíž stránka <= aktuální), ne
// podle pořadí v seznamu — ruční přerovnání lišty se tak nerozbije.
const bmStripEl = ref(null);
const bmActiveId = computed(() => {
  const cp = currentPage.value;
  let best = null;
  for (const b of bookmarks.value || []) {
    if (!b || b.page == null || b.page > cp) continue;
    if (!best || b.page >= best.page) best = b;
  }
  return best ? best.id : null;
});

// --- Přepínač dole: ZÁLOŽKY ↔ ZNAČKY -------------------------------------
// Jan (27. 11. 2026): značky byly jen v panelu, což je na přesun po score moc
// hluboko. Lišta u spodní hrany umí obojí; volba se pamatuje mezi skladbami.
// Značky se v liště kreslí STEJNĚ jako záložky (odznak s číslem stránky + text),
// klepnutí skočí na značku a zvýrazní ji (`goMark`). Přepínač se ukazuje jen
// když má smysl — tj. když jsou v notách záložky I značky.
const STRIP_MODE_KEY = 'noty.stripMode';
const stripModeRaw = ref(localStorage.getItem(STRIP_MODE_KEY) === 'mk' ? 'mk' : 'bm');
const stripMode = computed(() => {
  // Zvolený režim drž, jen když v něm je co zobrazit — jinak přepni na druhý.
  if (stripModeRaw.value === 'mk') return marks.value.length ? 'mk' : 'bm';
  if (bookmarks.value.length) return 'bm';
  return marks.value.length ? 'mk' : 'bm';
});
const stripHasSwitch = computed(() => bookmarks.value.length > 0 && marks.value.length > 0);
const stripVisible = computed(() => !!(bookmarks.value.length || marks.value.length)
  && !editingId.value && !barHidden.value);
// Aktivní značka v liště = poslední značka, kterou jsme v notách minuli
// (nejvyšší stránka <= aktuální; u stejné stránky rozhoduje pořadí v liště).
// Stejná logika jako u záložek, aby se uživatel nemusel učit nic nového.
const mkActiveId = computed(() => {
  const cp = currentPage.value;
  let best = null;
  for (const m of marksOrdered.value) {
    if (m.page == null || m.page > cp) continue;
    if (!best || m.page >= best.page) best = m;
  }
  return best ? best.id : null;
});
const stripActiveId = computed(() => (stripMode.value === 'mk' ? mkActiveId.value : bmActiveId.value));

// Značky v liště jsou POD ZÁLOŽKAMI (Jan, 27. 11. 2026): místo jednoho dlouhého
// seznamu rozbalovací tlačítka s názvem záložky — otevřená je vždy JEN ta,
// ve které právě stojíš, ostatní jsou sbalené. Skupiny se berou z `mkGroups`
// (stejné dělení jako v panelu, včetně „Mimo záložky“), takže lišta i panel
// ukazují totéž. Bez záložek je `null` → plochý seznam všech značek.
const mkStripGroups = computed(() => {
  if (!bookmarks.value.length) return null;
  const secs = bmSections.value;
  return mkGroups.value.map((g) => {
    const first = g.marks[0];
    let page = first ? first.page : null;
    if (g.key.startsWith('sec-')) {
      const sec = secs.find(s => 'sec-' + s.page === g.key);
      if (sec) page = visiblePages.value[sec.start];   // začátek části záložky
    }
    return { ...g, page };
  });
});
// Ruční řízení otevřené skupiny (Jan, 27. 11. 2026): když má záložka hodně
// značek, vytlačí otevřená skupina ostatní záložky z lišty a hledají se blbě.
// Proto jde otevřenou skupinu ZAVŘÍT (ťuknutím na její název) a zůstane
// zavřená, dokud uživatel nějakou jinou neotevře — `mkStripManual` drží, že
// si řízení vzal uživatel; do té doby se otevírá ta, ve které právě stojí.
const mkStripManual = ref(false);
const mkStripPickKey = ref(null);
function resetStripGroupPick() {
  mkStripManual.value = false;
  mkStripPickKey.value = null;
}
const mkStripCurrentKey = computed(() => {
  const groups = mkStripGroups.value;
  if (!groups || !groups.length) return null;
  const sec = marksSection.value;
  if (sec) {
    const key = 'sec-' + sec.page;
    if (groups.some(g => g.key === key)) return key;
  }
  if (!sec) {
    const rest = groups.find(g => g.key === 'rest');   // značky před 1. záložkou
    if (rest) return rest.key;
  }
  // Záložka bez značek (nebo mimo záložky) → žádná není aktuální.
  return null;
});
const mkStripOpenKey = computed(() => {
  const groups = mkStripGroups.value;
  if (!groups || !groups.length) return null;
  if (mkStripManual.value) {
    const key = mkStripPickKey.value;
    return key && groups.some(g => g.key === key) ? key : null;   // null = vše sbalené
  }
  return mkStripCurrentKey.value;
});
async function goStripGroup(g) {
  if (!g) return;
  // Ťuknutí na OTEVŘENOU skupinu = zabalit (aby byly vidět ostatní záložky).
  if (mkStripOpenKey.value === g.key) {
    mkStripManual.value = true;
    mkStripPickKey.value = null;
    return;
  }
  // Ťuknutí na jinou = otevřít ji (a skočit na začátek její části).
  mkStripManual.value = true;
  mkStripPickKey.value = g.key;
  if (g.page != null && g.page !== currentPage.value) await gotoPage(g.page);
}
function setStripMode(mode) {
  if (stripModeRaw.value === mode) return;
  stripModeRaw.value = mode;
  try { localStorage.setItem(STRIP_MODE_KEY, mode); } catch (e) { /* privátní režim */ }
  // Jiný seznam = jiná šířka i jiné položky → začni na začátku a nech
  // aktivní prvek vycentrovat (níže to dělá watch(stripActiveId) po přepnutí).
  _bmStripScroll = 0;
  _bmCenterOnShow = true;
  nextTick(() => {
    const el = bmStripEl.value;
    if (!el || !el.isConnected) return;
    el.scrollLeft = 0;
    requestAnimationFrame(() => { if (bmCenterActive(el, false)) _bmStripScroll = el.scrollLeft; });
  });
}

// Lišta se při skrytí (tap na střed not) z DOM vyhodí a znovu vytvoří —
// scroll pozice by se tím ztratila. Držíme proto poslední scrollLeft a po
// znovuobjevení ho vrátíme. Pokud se ale zatím listovalo (lišta schovaná =
// nemohla se vycentrovat), po zobrazení se AKTIVNÍ záložka vycentruje —
// Jan, Nov 2026: „aktivní záložka by měla být na středu, pokud je to možné“.
let _bmStripScroll = 0;
let _bmCenterOnShow = true;   // první vložení lišty → hned vycentrovat
function bmStripOnScroll() {
  const el = bmStripEl.value;
  // Odpojený element hlásí scrollLeft 0 — z takového čtení by se pozice
  // „resetovala“ přesně ve chvíli, kdy lištu schováváme.
  if (el && el.isConnected) _bmStripScroll = el.scrollLeft;
}
// Vycentrovat aktivní záložku v liště; na krajích se posun zastaví o doraz.
// false = není co centrovat (vše se vejde / .on ještě v DOM není / bez layoutu).
function bmCenterActive(strip, smooth, sel = '.bookmark-btn.on') {
  if (!strip || !strip.isConnected) return false;
  const el = strip.querySelector(sel);
  if (!el) return false;
  const max = strip.scrollWidth - strip.clientWidth;
  if (max <= 0) return false;
  const s = strip.getBoundingClientRect();
  const r = el.getBoundingClientRect();
  const delta = (r.left + r.width / 2) - (s.left + strip.clientWidth / 2);
  const target = Math.min(max, Math.max(0, strip.scrollLeft + delta));
  if (Math.abs(target - strip.scrollLeft) < 2) return true;
  if (smooth) strip.scrollTo({ left: target, behavior: 'smooth' });
  else strip.scrollLeft = target;
  return true;
}
watch(bmStripEl, (el) => {
  if (!el) return;                          // mizí → pozice už je uložená
  let tries = 0;
  const restore = () => {
    if (!el.isConnected) return;
    // První frame po vložení do DOM ještě nemusí mít layout (scrollWidth = 0) —
    // bez pár pokusů by se pozice „vrátila“ na 0.
    if (el.scrollWidth === 0 && tries < 12) { tries++; requestAnimationFrame(restore); return; }
    const max = Math.max(0, el.scrollWidth - el.clientWidth);
    if (_bmCenterOnShow && max > 0) {
      if (bmCenterActive(el, false)) { _bmCenterOnShow = false; _bmStripScroll = el.scrollLeft; return; }
      if (tries < 12) { tries++; requestAnimationFrame(restore); return; }  // .on ještě není v DOM
    }
    _bmCenterOnShow = false;
    el.scrollLeft = Math.max(0, Math.min(max, _bmStripScroll));
    if (Math.abs(el.scrollLeft - _bmStripScroll) > 1 && tries < 12) { tries++; requestAnimationFrame(restore); }
  };
  nextTick(() => requestAnimationFrame(restore));
});

// Když se položky nevejdou, lišta aktivní prvek podrží na STŘEDU (ne jen
// „nějak viditelný“) — Jan, Nov 2026. Platí pro záložky i značky, proto se
// hlídá `stripActiveId` (podle přepínače dole), ne jen `bmActiveId`.
watch(stripActiveId, async (id) => {
  if (!id) return;
  await nextTick();
  const strip = bmStripEl.value;
  // Lišta je schovaná → vycentrujeme až ve chvíli, kdy se zase objeví.
  if (!strip) { _bmCenterOnShow = true; return; }
  if (bmCenterActive(strip, true)) _bmCenterOnShow = false;
  else _bmCenterOnShow = true;
});

// Otevřená skupina značek se posouvá podle toho, kde v notách stojíš — po
// přechodu do jiné záložky se lišta změní (jiná skupina se rozbalí), takže se
// musí znovu vycentrovat. Cíl je tlačítko záložky, ne značka (značka uvnitř
// může být až za okrajem).
watch(mkStripOpenKey, async (key) => {
  if (!key || stripMode.value !== 'mk') return;
  await nextTick();
  const strip = bmStripEl.value;
  if (!strip) { _bmCenterOnShow = true; return; }
  requestAnimationFrame(() => bmCenterActive(strip, true, '.strip-group.on'));
});

// --- Listování podle záložek (koncertní pořadí) ---
// Jan (Nov 2026): jeden velký sešit = mnoho skladeb, které na koncertě nejdou
// v předepsaném pořadí. Záložky dělí sešit na ČÁSTI (část = od stránky záložky
// do stránky před další záložkou, v pořadí stránek); kterou částí se pokračuje,
// určuje POŘADÍ ZÁLOŽEK V LIŠTĚ. Po přetažení záložek se tak sešit prolistuje
// v koncertním pořadí. Když je pořadí záložek stejné jako pořadí stránek,
// chování je totožné s běžným listováním (žádná změna pro staré noty).
const BM_NAV_STOP = 'stop';   // na konci/začátku programu se dál nechodí
const bmSections = computed(() => {
  const vis = visiblePages.value;
  const items = (bookmarks.value || []).filter(b => b && b.page != null);
  if (!items.length || !vis.length) return [];
  const startsAsc = [...new Set(items.map(b => b.page))].sort((a, b) => a - b);
  const byPage = new Map();
  startsAsc.forEach((p, k) => {
    const next = k + 1 < startsAsc.length ? startsAsc[k + 1] : Infinity;
    let start = -1;
    let end = -1;
    for (let i = 0; i < vis.length; i++) {
      if (vis[i] < p || vis[i] >= next) continue;
      if (start < 0) start = i;
      end = i;
    }
    if (start >= 0) byPage.set(p, { page: p, start, end });
  });
  const out = [];
  const seen = new Set();
  for (const b of items) {          // pořadí = pořadí v liště (i po přetažení)
    if (seen.has(b.page)) continue;
    seen.add(b.page);
    const s = byPage.get(b.page);
    if (s) out.push(s);
  }
  return out;
});
function bmSectionAt(vi) {
  for (const s of bmSections.value) if (vi >= s.start && vi <= s.end) return s;
  return null;
}
// undefined -> listuj normálně po stránkách, BM_NAV_STOP -> nic, číslo -> skoč na stránku
function bmNextSectionTarget(vi) {
  const sec = bmSectionAt(vi);
  if (!sec || vi !== sec.end) return undefined;      // uvnitř části → další stránka
  const secs = bmSections.value;
  const pos = secs.indexOf(sec);
  if (pos >= 0 && pos < secs.length - 1) return visiblePages.value[secs[pos + 1].start];
  const nv = vi + 1;                                  // konec poslední části programu
  if (nv < visiblePages.value.length) return bmSectionAt(nv) ? BM_NAV_STOP : undefined;
  return undefined;                                   // konec sešitu → další skladba ve skupině
}
function bmPrevSectionTarget(vi) {
  const sec = bmSectionAt(vi);
  if (!sec || vi !== sec.start) return undefined;      // uvnitř části → předchozí stránka
  const secs = bmSections.value;
  const pos = secs.indexOf(sec);
  if (pos > 0) return visiblePages.value[secs[pos - 1].end];
  const pv = vi - 1;                                   // začátek první části programu
  if (pv >= 0) return bmSectionAt(pv) ? BM_NAV_STOP : undefined;
  return undefined;
}
async function goBookmark(b) {
  await gotoPage(b.page);
}
// Číslo stránky záložky pro UŽIVATELE — stejná cesta jako počítadlo stránek
// a seznam skoků: index do PDF → pořadí ZOBRAZENÝCH stránek → + posun číslování.
// POZOR (Jan, Oct 2026): dřív tu stálo `withOffset(b.page + 1)` — tedy index do
// PDF bez ohledu na odebrané stránky, takže lišta záložek si držela PŮVODNÍ
// čísla a po odebrání stránky se s počítadlem rozešla. `bookmarkPageNo` je
// jediná cesta, kterou se číslo záložky smí počítat (používá ji lišta i mazání).
function bookmarkPageNo(b) {
  return withOffset(dispPage(b && b.page != null ? b.page : null));
}
async function deleteBookmark(b) {
  if (confirm(`Smazat záložku „${b.label || 'str. ' + bookmarkPageNo(b)}"?`)) {
    bookmarks.value = bookmarks.value.filter(x => x.id !== b.id);
    await dbSaveBookmarks({ songId: song.id, items: bookmarks.value, manualOrder: bmManualOrder.value });
  }
}
</script>

<style scoped>
.viewer {
  flex: 1; position: relative; overflow: hidden;
  height: 100dvh; /* přesně výška obrazovky → overlay kotvy (lišta nahoře, záložky dole) kotví proti viewportu */
  min-height: 0;
  /* Bílé pozadí: čtecí plocha je jedno nekonečné bílé plátno, nad nímž už
     nesmí nikde prosvítat tmavý podklad (Jan: tmavý proužek nad notami). */
  background: #fff; display: flex; flex-direction: column;
  /* touch-action: none — VŠECHNA gesta si bere naše JS obsluha.
     Tohle je jediná spolehlivá obrana proti SYSTÉMOVÉMU GESTU ZPĚT: s 'pan-x pan-y'
     si Chrome horizontální swipe vyložil jako "panování" a když nebylo kam
     scrollovat, udělal z něj gesto zpět a vyhodil aplikaci do knihovny (ověřeno
     na 11 startovacích pozicích, chytalo se to až do poloviny šířky displeje).
     Scrollovací lišty (záložky, miniatury) si posun povolují vlastním
     touch-action: pan-x níže — jinak by se přestaly posouvat. */
  touch-action: none;
  overscroll-behavior-x: none;
}

/* ===== JEDINÁ HORNÍ LIŠTA =====
   Jeden řádek, absolutně pozicovaná (neodtlačuje dokument dolů — noty mají
   vlastní plochu s odpovídajícím paddingem). Lehce průhledná, ať není těžká.
   Plochá, bez hover/focus efektů (Jan: mobilní PWA) — feedback jen :active / .on. */
.top-bar {
  position: absolute; top: 0; left: 0; right: 0;
  display: flex; flex-direction: row; align-items: center;
  padding: 3px 8px;
  padding-top: calc(3px + env(safe-area-inset-top, 0px));
  /* Velikost prvků roste s šířkou displeje. Dřív jsem je zmenšila napevno, aby se
     "vešly" — jenže na širším displeji pak zůstaly malé v levém rohu a zbytek lišty
     byl prázdný. Pružná velikost + space-between vyplní lištu na každé šířce. */
  /* --tb = velikost hlavního tlačítka. 9.2vw dá na 412px displeji ~38 px
     (pohodlný dotyk), na malém telefonu se zastaví na 33 px, na tabletu na 50 px.
     Dřív tu bylo 4.6vw, což vyšlo na ~19 px — clamp vždy skončil na minimu
     a tlačítka zůstala malá bez ohledu na šířku displeje. */
  --tb: clamp(34px, 10vw, 48px);
  /* Lehká průhlednost + jemný rozostření pozadí — noty pod lištou neprosvítají rušivě */
  /* Plná barva místo poloprůhledné: lišta teď leží na bílém plátně, takže by
     přes ni bílá prosvítala a lišta by zbělala. Odstín zůstává stejný jako dřív. */
  background: #262220;
  border-bottom: 1px solid var(--border);
  /* Když je displej úzký (telefon na výšku), méně důležité prvky se odsunou
     do strany — scrollbar skrytý, ať lišta zůstane čistá. */
  overflow-x: auto; overflow-y: hidden;
  scrollbar-width: none; -ms-overflow-style: none;
  touch-action: pan-x;
  /* Vlastní vrstva NAD podkladem modalu (41) — podklad je zkrácený pod lištu,
     takže lišta zůstává čitelná a klikatelná i s otevřeným modalem. */
  z-index: 45;
  /* Skrytí/ukázání tapem na střed stránky — plynulý, ale krátký přesun. */
  transition: transform 0.18s cubic-bezier(0.2, 0.7, 0.3, 1), opacity 0.15s linear;
}
/* Schovaná lišta: pryč z obrazu i z dosahu dotyku, aby tap prošel na noty. */
.top-bar.hidden {
  transform: translateY(-105%);
  opacity: 0;
  pointer-events: none;
}
.top-bar::-webkit-scrollbar { display: none; }
.tb-row {
  display: flex; align-items: center; justify-content: space-between;
  gap: clamp(3px, 1.2vw, 12px);
  min-height: 38px; width: 100%;
}
/* Levá a pravá skupina tlačítek */
/* Obě skupiny stejně široké (1 1 0) — tím je počítadlo mezi nimi PŘESNĚ
   uprostřed a tlačítka se drží u okrajů. Dřív měla levá jen tlačítko zpět,
   takže byla prázdná a počítadlo se překrývalo s tlačítky. */
/* Skupiny NEROSTOU (0 1 auto) — jinak by se jejich obsah tlačil do středu
   a tlačítka by zajela pod počítadlo (ověřeno: 28 px překryv). */
.tb-side { display: flex; align-items: center; gap: clamp(3px, 1.2vw, 12px);
           flex: 0 1 auto; min-width: 0; }
.tb-side.left { justify-content: flex-start; }
.tb-side.right { justify-content: flex-end; }
.tb-mid-space { flex: 1 1 auto; min-width: clamp(16px, 4vw, 40px); }
.tb-btn {
  width: var(--tb, 38px); height: var(--tb, 38px); flex: 0 0 auto; padding: 0;
  border-radius: 50%; border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text); font-size: 1.05rem; cursor: pointer;
  display: flex; align-items: center; justify-content: center;
  touch-action: manipulation;
}
.tb-btn.sm { width: var(--tb, 38px); height: var(--tb, 38px); font-size: 1rem; }
.tb-btn.sm svg { width: calc(var(--tb, 38px) * 0.46); height: calc(var(--tb, 38px) * 0.46); }
/* Glyf „1" pro tlačítko číslování taktů — stejná optická velikost jako ✏️ */
.tb-glyph-1 { font-size: 1.15rem; font-weight: 700; line-height: 1; }
/* Tlačítko zvětšení má místo ikony text s procenty — potřebuje víc šířky */
.tb-btn.zoom-btn { width: auto; min-width: calc(var(--tb, 38px) + 8px); padding: 0 7px;
  font-size: clamp(0.75rem, 1.9vw, 0.9rem); font-weight: 600; border-radius: 16px;
  gap: 4px; }
/* Tlačítko ROTACE: ikona + aktuální úhel. Úhel musí být vidět i se zavřenou
   nabídkou — jinak uživatel nepozná, že je stránka pootočená. */
.tb-rot-deg { font-size: clamp(0.7rem, 1.7vw, 0.84rem); font-weight: 600; }
.tb-btn.on { background: var(--accent); color: #17130f; border-color: var(--accent); }
.tb-btn:disabled { opacity: 0.3; pointer-events: none; }
.tb-btn:active { background: var(--bg-elev); }

/* Název skladby — zabírá zbylé místo, zkracuje se třemi tečkami */
.tb-song {
  /* POZOR: nesmí mít flex-grow. Prázdný (bez skupiny) si jinak bere všechno
     volné místo a odtlačí tlačítka doleva — lišta pak byla zaplněná z 40 %. */
  flex: 0 1 auto; min-width: 0; max-width: 24vw;
  font-weight: 600; font-size: clamp(0.8rem, 1.7vw, 1rem); color: var(--text);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
/* Počítadlo stránek — na PŘESNÉM středu lišty (nezávisle na šířce skupin).
   Klik otevře ruční zadání stránky. Je to absolutní prvek UVNITŘ .tb-row
   (statický), takže se pozicuje proti .top-bar — stejně jako dřív. */
.tb-page-center {
  position: absolute; left: 50%; top: 50%;
  transform: translate(-50%, -50%);
  z-index: 1;
}
/* TLAČÍTKOVÝ REŽIM má 14 tlačítek (oproti 9 se skupinami v animovaném).
   Při pevné velikosti se na středních šířkách skupiny zmáčknou a počítadlo
   přejede přes tlačítka — naměřeno na 800 px: počítadlo 268–325 přes
   „Číslování taktů" 238–286 a „Zpět" 263–311, takže ťuk na Zpět chytlo
   počítadlo. Velikost tlačítek se proto v tlačítkovém režimu počítá z šířky
   displeje, aby se celá lišta vešla. */
.viewer.mode-button .top-bar { --tb: clamp(26px, calc((100vw - 140px) / 17.5), 48px); }
@media (max-width: 620px) {
  .viewer.mode-button .top-bar { --tb: clamp(24px, calc((100vw - 100px) / 15), 36px); }
}
/* Na úzkém telefonu se 14 tlačítek do řádku nevejde. Skupiny se NESMÍ
   zmenšit (jinak se tlačítka překryjí) — lišta se posune prstem do strany. */
@media (max-width: 480px) {
  .viewer.mode-button .tb-side { flex: 0 0 auto; }
  .viewer.mode-button .tb-mid-space { flex: 0 0 auto; min-width: 4px; }
}

/* ÚZKÝ DISPLEJ: absolutní střed přestane být bezpečný — lišta má po vytažení
   ukládacích tlačítek 10 tlačítek a pravá skupina se dostane POD počítadlo.
   Naměřeno (probe-breakpoint.py): volné místo mezi počítadlem a skupinami
   108,9 px na 1100, 16,2 px na 900, ale UŽ −0,9 px na 860 a −26,6 px na 800.
   Proto se od 960 px dolů počítadlo přesune do TOKU (mezi obě skupiny): pak
   tlačítka nemají kam zajet a nic se nepřekryje. Nad 960 zůstává na přesném
   středu — to je vzhled, který Jan odsouhlasil.
   ⚠️ Breakpoint NEstanovuj odhadem: hranice je daná skutečnou šířkou 10 tlačítek,
   mezer a počítadla, a posouvá se s každým dalším tlačítkem v liště.
   S počítadlem v toku musí ubrat i tlačítka — proto se tu zmenší `--tb` a mezery. */
@media (max-width: 960px) {
  .tb-page-center {
    position: static; transform: none;
    margin-left: auto; margin-right: auto;
  }
  .tb-mid-space { min-width: 0; }
}
@media (max-width: 620px) {
  .top-bar { --tb: clamp(30px, 7.8vw, 44px); }
  .tb-side { gap: 2px; }
  .tb-btn.zoom-btn { padding: 0 4px; min-width: calc(var(--tb, 38px) + 2px); }
  .tb-page { padding: 3px 5px; font-size: 0.78rem; }
}
/* Ještě užší telefon: úhel u rotace se schová (je vidět v nabídce rotace) —
   jinak by tlačítko bylo širší než ostatní a lišta by přetekla.
   ⚠️ S 11. tlačítkem („Odebrat stránky“) na 390 px počítadlo kolidovalo
   s tlačítky (naměřeno probe-counter-overlap.py: překryv 23 px s Anotací),
   proto se tu zmenší i `--tb` a mezery — ne jen skrytí úhlu. */
@media (max-width: 430px) {
  .top-bar { --tb: clamp(26px, 6.8vw, 40px); }
  .tb-rot-deg { display: none; }
  .tb-side { gap: 1px; }
  .tb-row { gap: 2px; }
  .tb-page { padding: 3px 6px; font-size: 0.74rem; }
  .tb-btn.zoom-btn { padding: 0 3px; min-width: calc(var(--tb, 38px) + 0px); }
}
/* Počítadlo stránek viditelné i při SCHOVANÉ liště — malý plochý štítek nahoře
   uprostřed, ať uživatel ví, kde v notách je, i když čte naplno (Jan, 27. 11.
   2026). Ať zabírá co nejméně místa: 11,5 px, bez stínu a bez efektů, jen
   tlumený obrys. */
.tb-page-float {
  position: fixed; left: 50%; transform: translateX(-50%);
  top: calc(4px + env(safe-area-inset-top, 0px));
  z-index: 44;
  padding: 1px 8px; border-radius: 11px;
  background: rgba(20, 18, 16, 0.72);
  border: 1px solid rgba(255, 255, 255, 0.14);
  color: var(--text-dim); font: inherit;
  font-size: 11.5px; font-weight: 700; line-height: 1.55;
  letter-spacing: 0.02em;
  touch-action: manipulation; -webkit-tap-highlight-color: transparent;
  box-shadow: none;
}
.tb-page-float:active { background: rgba(40, 36, 32, 0.9); color: var(--text); }

/* Počítadlo stránek — klik otevře ruční zadání stránky */
.tb-page {
  flex: 0 0 auto; background: transparent; border: 1px solid var(--border);
  border-radius: 14px; padding: 4px 9px; font: inherit;
  font-size: clamp(0.8rem, 2vw, 0.95rem);
  font-weight: 600; color: var(--text-dim); cursor: pointer;
  touch-action: manipulation; white-space: nowrap;
}
.tb-page:active { background: var(--bg-elev2); }
.tb-zoom {
  flex: 0 0 auto; min-width: 34px; text-align: center;
  font-size: clamp(0.74rem, 1.5vw, 0.9rem); color: var(--text-dim); font-weight: 600;
}
/* Úzký displej (telefon na výšku): lišta má 10 tlačítek (po vytažení ukládacích
   na lištu) a s absolutním počítadlem se pravá skupina dostala POD něj
   (naměřeno na 390 px: Anotace 216,6 vs počítadlo do 217,7 — klepnutí na
   počítadlo by trefilo Anotaci). Zúžení je proto součástí breakpointu 620 px
   výše (počítadlo do toku + menší --tb); tady se už jen schová úhel u rotace,
   aby tlačítko nebylo širší než ostatní. Ověřuje probe-topbar-rotation.py
   a probe-counter-overlap.py. */
.tb-sep { display: none; }
.tb-nav { display: flex; align-items: center; gap: 3px; }
.tb-grp {
  font-size: 0.8rem; font-weight: 600; color: var(--text);
  min-width: 32px; text-align: center;
}
/* (Duplikát breakpointu 430 px byl odstraněn — zúžení lišty drží JEDEN
   breakpoint 620 px výše, tady zůstává jen skrytí úhlu u rotace.) */

/* Panel zvětšení — otevírá se z tlačítka s procenty, kotví se POD lištu */
.prefs-panel {
  flex-direction: row; flex-wrap: wrap; align-items: center; gap: 7px;
  width: max-content; max-width: 92vw; border-radius: 22px; padding: 8px 10px;
}
/* Řada ikon — stejné tvary jako dřívější ukládací tlačítka na liště.
   Zarovnaná DOLEVA (Jan: „taky bych to vše zarovnal doleva“), žádné
   roztahování na plnou šířku panelu. */
.prefs-row { display: flex; align-items: center; gap: 7px; }
.prefs-panel .prefs-icon { width: 40px; height: 40px; }
.prefs-panel .prefs-icon svg { display: block; }
/* Koš = malá ikona v ROHU té které ukládací ikony. Je to ikona (žádný text),
   ale je zřejmé, kterou preferenci maže (Jan). */
.prefs-slot { position: relative; }
.prefs-trash-badge {
  position: absolute; right: -3px; bottom: -3px; width: 18px; height: 18px;
  padding: 0; border-radius: 50%; display: flex; align-items: center; justify-content: center;
  background: var(--bg-elev); border: 1px solid rgba(224, 131, 111, 0.65);
  color: #e0836f; z-index: 1; touch-action: manipulation;
}
/* Tovární reset: „nabité“ tlačítko svítí výstražně, druhé klepnutí maže. */
.prefs-reset.armed { background: #e0836f; border-color: #e0836f; color: #17130f; }
/* Na úzkém telefonu se musí řada pěti ikon vejít bez přetečení — mírně menší
   tlačítka i mezery (jinak panel zabírá 92 % šířky displeje). */
@media (max-width: 430px) {
  .prefs-panel { gap: 5px; padding: 7px 8px; }
  .prefs-panel .prefs-icon { width: 36px; height: 36px; }
  .prefs-panel .prefs-icon svg { width: 16px; height: 16px; }
}
@media (max-width: 340px) {
  .prefs-panel .prefs-icon { width: 32px; height: 32px; }
  .prefs-panel .prefs-icon svg { width: 14px; height: 14px; }
}
.zp-btn.danger { color: #e0836f; border-color: rgba(224, 131, 111, 0.45); }
.zp-btn:disabled { opacity: 0.3; }
.zoom-panel {
  position: absolute; top: calc(var(--topbar-h, 96px) + 6px); left: 50%;
  /* Centrování i posun přetažením v jednom transformu — posun drží
     --pd-x/--pd-y z panelStyle(). */
  transform: translateX(-50%) translate(var(--pd-x, 0px), var(--pd-y, 0px));
  display: flex; align-items: center; gap: 8px;
  background: var(--bg-elev); border: 1px solid var(--border); border-radius: 26px;
  padding: 8px 12px; box-shadow: 0 4px 18px rgba(0,0,0,0.6); z-index: 30;
}
.zp-btn {
  width: 44px; height: 44px; flex: 0 0 auto; padding: 0;
  border-radius: 50%; border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text); font-size: 1.3rem; cursor: pointer;
  display: flex; align-items: center; justify-content: center; touch-action: manipulation;
}
.zp-btn.on { background: var(--accent); color: #17130f; border-color: var(--accent); }
/* Číselné a procentové akce (100 %, −10, +10) — je to POPISEK, ne symbol.
   Dřív dědily 1.3rem určené pro „−“ a „+“, takže v panelu křičely
   (Jan: „hrozně velký text“). Symboly − / + zůstávají velké. */
.zp-btn.num { font-size: 0.85rem; font-weight: 600; white-space: nowrap; }
/* „100 %“ je delší popisek než „−10“ — do 44px kruhu se s jednotnou
   velikostí nevejde na jeden řádek, proto vlastní (širší) tvar. */
.zp-btn.wide { width: 56px; }
/* Jemné otáčení (0,1°) — menší tlačítko, ať se řada vejde a je vidět,
   že jde o jemnější krok než sousední 1°. */
.zp-btn.fine { width: 38px; height: 38px; font-size: 1.1rem; }
.zp-val { min-width: 56px; text-align: center; font-size: 0.85rem; font-weight: 600; color: var(--text); }
.zp-sep { width: 1px; height: 26px; background: var(--border); }
/* Úhel otočení — klepnutím se zruší (ploché, jen :active feedback) */
.zp-rot {
  min-width: 48px; padding: 4px 6px; text-align: center;
  background: transparent; border: 1px solid var(--border); border-radius: 14px;
  font: inherit; font-size: 0.92rem; font-weight: 600; color: var(--text-dim);
  cursor: pointer; touch-action: manipulation;
}
.zp-rot:active { background: var(--bg-elev2); }

/* Panel rotace — na užším displeji se řada tlačítek musí vejít, proto povolíme
   zalomení (zoom panel má prvků málo a zůstává v jednom řádku). */
.rot-panel { flex-wrap: wrap; justify-content: center; max-width: min(96vw, 620px);
  /* Šířku urči obsahem, ne zbytkem do pravého okraje: absolutně umístěný box
     s left:50% má „available width“ jen 400 px na 800px displeji, takže se
     rotační tlačítka zbytečně lámala do tří řádků. */
  width: max-content; }
/* Řada ukládacích ikon POD otočením (Jan, Dec 2026) — vlastní řádek na plnou
   šířku panelu, vycentrovaný, stejné ikony jako v menu preferencí. */
.rot-panel .rot-prefs-row { flex-basis: 100%; justify-content: center; }
.rot-panel .rot-prefs-row .prefs-icon { width: 40px; height: 40px; }
/* Stejná řada je i v panelu zvětšení (Jan, Dec 2026) — po zoomu a posunu
   musí být uložení po ruce. Panel proto smí zalomit na druhý řádek. */
/* Šířku urči OBSAHEM, ne zbytkem do pravého okraje: absolutní box s left:50%
   má k dispozici jen polovinu displeje, takže se zoom tlačítka zbytečně
   lámala („+10“ samo na druhém řádku). Ukládací řada pak drží vlastní řádek. */
.zoom-panel.zoom-panel-prefs { flex-wrap: wrap; width: max-content; max-width: 96vw; }
.zoom-panel .zoom-prefs-row { flex-basis: 100%; justify-content: center; }
.zoom-panel .zoom-prefs-row .prefs-icon { width: 40px; height: 40px; }
/* Úzký telefon: zoom tlačítka se MUSÍ vejít na jeden řádek i s úchytem,
   jinak se „+10“ samo zalomí nad ukládací řadu. Menší kruhy, menší mezery. */
@media (max-width: 480px) {
  .zoom-panel.zoom-panel-prefs { gap: 6px; padding: 7px 8px; }
  .zoom-panel.zoom-panel-prefs .zp-btn { width: 40px; height: 40px; font-size: 1.15rem; }
  .zoom-panel.zoom-panel-prefs .zp-btn.num.wide { width: 50px; }
  .zoom-panel.zoom-panel-prefs .zp-val { min-width: 44px; }
}
/* Nabídka uložení (tlačítko diskety) — dvě plochá tlačítka s popisem. */
.share-panel { flex-wrap: wrap; justify-content: center; max-width: min(96vw, 420px); }
.share-panel .ap-share-btn { min-height: 40px; }

/* Hláška o uložení — plochá, teplá, bez glow (Jan: mobilní PWA, žádné efekty).
   Sedí dole nad lištou záložek, aby nepřekážela v čtení not. */
.viewer-toast {
  position: fixed; left: 50%; bottom: calc(112px + var(--sab));
  transform: translateX(-50%);
  z-index: 34;
  background: var(--bg-elev2);
  border: 1px solid var(--accent-dim);
  color: var(--text);
  border-radius: 20px;
  padding: 8px 16px;
  font-size: 0.88rem; font-weight: 600;
  white-space: nowrap; pointer-events: none;
  box-shadow: 0 3px 14px rgba(0,0,0,0.5);
}

/* Referenční mřížka při ladění rotace. Kreslí se PŘES CELÝ DISPLEJ (fixed), ne
   přes papír — je to pomůcka pro oko, aby uživatel viděl, co je na obrazovce
   vodorovně a co svisle, a mohl podle toho srovnat noty. Linky jsou jemné,
   teplé a poloprůhledné (Jan: ploché, bez křiklavých barev), nesmí chytat dotyk. */
.rot-grid {
  position: fixed; inset: 0;
  pointer-events: none;
  z-index: 26;
  opacity: 0.5;
  background-image:
    /* svislé linky */
    linear-gradient(to right, rgba(201, 168, 124, 0.34) 1px, transparent 1px),
    /* vodorovné linky */
    linear-gradient(to bottom, rgba(201, 168, 124, 0.34) 1px, transparent 1px),
    /* zdůrazněné osy středu */
    linear-gradient(to right, rgba(201, 168, 124, 0.6) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(201, 168, 124, 0.6) 1px, transparent 1px);
  background-size: 40px 40px, 40px 40px, 100% 100%, 100% 100%;
  background-position: 0 0, 0 0, 50% 0, 0 50%;
}

/* Oblast stránky pod lištou — z její velikosti se počítá fit not */
.page-area {
  flex: 1 1 auto; min-height: 0; position: relative;
  /* Lišta je jen OVERLAY — stránku nikdy neposouvá (Jan: „lišta se musí
     objevit jako overlay, nesmí posunout zbytek stránky“). Plocha má proto
     stálý malý odstup + safe-area, ať noty nelezou pod notche; když se lišta
     ukáže, prostě se překryje přes horní pruh not. */
  /* Odsazení je SYMETRICKÉ (nahoře i dole stejně). Jednostranný padding
     posouval střed plochy dolů — stránka pak seděla níž, „jakoby pořád
     počítala s horní lištou“ (Jan). Se symetrickým odsazením je papír
     vycentrovaný na displeji a zároveň neleze pod notch ani pod gesture bar. */
  /* 20 px z každé strany = rezerva, aby osnovy nebyly nalepené na hraně
     displeje (Jan: „od kraje vždy alespoň 20 px“). Drží se v paddingu, takže
     platí i po otočení. Odsazení je symetrické (max z notch/home baru), aby
     papír seděl přesně ve středu displeje a neuhýbal kvůli liště. */
  padding: var(--page-pad, 8px) 20px var(--page-pad-b, 8px);
  display: flex; align-items: center; justify-content: center;
  /* overflow: hidden má DVA důvody:
     1) Stránka nesmí přetéct nad horní lištu ani pod displej. V krajině je
        fit-na-šířku vyšší než plocha (noty se ořezávají výškou — to je záměr),
        takže bez ořezu canvas zalézal pod lištu (ověřeno: top: -383 px).
     2) Z plochy se tím stane scroll kontejner, a teprve pak se na ni uplatní
        touch-action: none. Chrome bere touch-action z nejbližšího SCROLL
        kontejneru — s overflow: visible se .page-area přeskočila, použil se
        .viewer (pan-x pan-y) a ze swipu vpravo vzniklo SYSTÉMOVÉ GESTO ZPĚT
        (aplikace se vyhodila do knihovny). V portraitu to prošlo jen náhodou,
        protože se stránka vešla a nebylo co panovat. */
  overflow: hidden;
  touch-action: none;
  overscroll-behavior-x: none;
}
.stage { position: relative; touch-action: none; z-index: 1; }
/* Bílé plátno POD stránkou — svítí VŽDY, i pro neupravenou stránku.
   Kotví se na displej pod horní lištu, takže kryje celou čtecí plochu — ať je
   papír posunutý nebo přiblížený jakkoli. Jeden vzhled pro všechny stránky,
   aby neupravená stránka nevypadala menší než upravená (Jan, Sep 2026).
   DŮLEŽITÉ: musí zůstat POD papírem. .stage má z-index auto (0), takže plátno
   s nižším z-indexem sedí pod ním — kdyby mělo vyšší, překrylo by noty a nešlo
   by je odstranit (Jan). Proto z-index: 0 a .stage dostává z-index: 1. */
.sheet-backdrop {
  position: fixed; left: 0; right: 0; bottom: 0;
  /* Od samého horního okraje displeje: dřív začínalo až pod lištou
     (top: var(--topbar-h)), takže při skryté liště zůstal nahoře 10px tmavý
     proužek, který Jan viděl jako „černý pruh pod lištou“. */
  top: 0;
  background: #fff;
  pointer-events: none;
  z-index: 0;
}
/* Při rotaci jsou za otočeným papírem vidět šikmé hrany (tmavé pozadí). Bílá
   plocha POD papírem, která přesně kopíruje jeho otočený obrys, je schová —
   papír pak vypadá jako souvislá bílá stránka, ne jako otočený obdélník.
   Je to bratr .rotor (ne jeho potomek), aby se rotace neaplikovala dvakrát. */
.stage::before {
  content: '';
  position: absolute; inset: 0;
  background: #fff;
  border-radius: 8px;
  opacity: 0;
  transition: opacity 0.12s linear;
  pointer-events: none;
}
.stage.rotated::before { opacity: 1; }
/* Vnitřní otočný box — přesně velký jako (neotočená) stránka, otáčí se kolem
   svého středu. Obsahuje canvas, anotační vrstvu i tlačítka skoků, takže se
   vše otočí společně a poznámky zůstanou na svém místě v notách. */
.rotor {
  position: absolute; top: 50%; left: 50%;
  transform-origin: center center;
  /* Rotace i zoom se mění v rukávu (gesto / držení tlačítka). Bez tohohle
     prohlížeč při každé změně transformu znovu rasterizuje vrstvu, což je
     znát jako sekání — se `will-change` drží vrstvu na GPU. */
  will-change: transform;
}
.pdf-canvas { display: block; background: #fff; box-shadow: 0 2px 14px rgba(0,0,0,0.6); border-radius: 6px; touch-action: none; }
/* Na bílém plátně (<- zoom / posun / rotace) by stín papíru prozradil, že jde
   o papír položený na jiném podkladu (Jan: „jsou na plátně ještě vidět vnější
   stíny od stránky s notami“). Když plátno svítí, stín se vypne — papír i plátno
   jsou bílé, takže splynou v jednu plochu. V tmavém výchozím stavu stín zůstává. */
.stage.backdrop .pdf-canvas { box-shadow: none; }
/* Stín papíru při rotaci: měkký stín canvasu kopíruje OTOČENÝ okraj papíru, takže
   přes bílé plátno (.stage::before, které má obrys opsaného obdélníku) prosvítá
   šikmá tmavá hrana a je vidět, že je to pootočený papír na jiném podkladu (Jan).
   Proto při rotaci stín canvasu vypneme a stín nese samo plátno — obrys papíru
   i stín tak mají stejný, vodorovně zarovnaný tvar. */
.stage.rotated .pdf-canvas { box-shadow: none; }
.stage.rotated::before { box-shadow: 0 2px 14px rgba(0,0,0,0.6); }
/* Když je plátno aktivní (zoom/posun/rotace), stín papíru i bílého obrysu se
   vypne — jinak je na bílé ploše vidět šedý lem a prozradí „pootočený papír na
   jiném podkladu“. Papír i plátno jsou bílé, takže mají splynout v jednu plochu. */
.stage.backdrop .pdf-canvas,
.stage.backdrop::before { box-shadow: none; }
.annot-layer { position: absolute; top: 0; left: 0; touch-action: none; cursor: crosshair; }
/* V anotaci vrstva přijímá dotyk, ale stránkování okrajovými klepnutími se
   rozhoduje už v onTouchEnd (musí vidět pointerType i poloměr dotyku). */
.annot-layer.active { pointer-events: auto; }
.annot-layer.active + .stage {  }
.annot-layer:not(.active) { pointer-events: none; }
/* Pruh u okrajů = listování prstem (jen při čtení). Je to vizuální pomůcka,
   nesmí chytat dotyk — ten musí dojít až na .viewer. */
.edge-hint {
  position: absolute; top: 0; bottom: 0; left: 0;
  width: var(--edge-w, 70px);
  /* ŽÁDNÉ max-width v procentech! Dřívější `max-width: 20%` přebíjel vypočtenou
     šířku: na okně 390 px držel pruh na 78 px, zatímco edgeWidth() už listoval
     jen v 58,5 px — vizuál pak lhal o 20 px a klepnutí uvnitř pruhu nelistovalo.
     Šířku drží VÝHRADNĚ `--edge-w` (jediný zdroj pravdy s JS). */
  pointer-events: none; z-index: 18;
  /* Lehké průhledné vybarvení + čárkovaný vnitřní okraj — uživatel přesně
     vidí, kde okrajová zóna pro listování začíná. Hrana je na vnitřní straně
     pruhu, tedy přesně tam, kde přestává platit edgeWidth() v JS. */
  background: rgba(201, 168, 124, 0.07);
  border-right: 1px dashed rgba(201, 168, 124, 0.38);
}
.edge-hint.right {
  left: auto; right: 0;
  border-right: none;
  border-left: 1px dashed rgba(201, 168, 124, 0.38);
}
/* Listování v ANOTAČNÍM režimu — dvě plovoucí tlačítka u spodních rohů.
   Okrajové tap zóny jsou v anotaci vypnuté (kraj patří psaní poznámek),
   takže listování obstarají tahle dvě tlačítka. Jen v anotaci. */
.annot-nav {
  /* FIXED, ne absolute: kotví se k OBRAZOVCE, ne ke čtecí ploše. Na telefonu
     se tím tlačítka nikdy nedostanou pod spodní hranu (Jan: „mimo obrazovku,
     příliš nízko“). `--sab` drží odstup od systémové lišty a 56 px je nad
     lištou záložek, která sedí u spodní hrany. */
  position: fixed; left: 0; right: 0; bottom: calc(56px + var(--sab));
  display: flex; justify-content: space-between;
  padding: 0 14px; z-index: 31; pointer-events: none;
}
.annot-nav-btn {
  pointer-events: auto; width: 54px; height: 54px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  background: rgba(24, 22, 20, 0.78); color: #f0ece4;
  border: 1px solid rgba(255, 255, 255, 0.22);
  /* Ikona je SVG (dřív textový znak ‹ / ›, který seděl opticky výš) — flex
     ji teď vycentruje přesně na střed knoflíku, bez dorovnávacího paddingu. */
  padding: 0; line-height: 0;
  box-shadow: 0 3px 10px rgba(0, 0, 0, 0.45);
  -webkit-tap-highlight-color: transparent;
}
.annot-nav-btn svg { display: block; }
.annot-nav-btn:disabled { opacity: 0.35; }
.annot-nav-btn:active:not(:disabled) { background: rgba(60, 56, 50, 0.9); }
.annot-layer .hl { mix-blend-mode: multiply; opacity: 0.9; }
/* Rám výběru a úchytky zvýrazňovače — ploché, bez efektů (mobilní PWA).
   Nechytají se dotykem přímo: hit-test dělá JS podle vzdálenosti od úchytky,
   takže čtvereček může být malý a přesto se dá trefit prstem. */
.annot-selected { pointer-events: none; }
.annot-layer .hl-grip {
  fill: var(--accent, #d8a657);
  stroke: #17130f; stroke-width: 1;
  pointer-events: none;
}
.annot-layer .hl-grip-line {
  stroke: var(--accent, #d8a657); stroke-width: 1.25;
  stroke-dasharray: 3 3; pointer-events: none;
}
/* Náhled zvýrazňovače při sytých barvách: ať je vidět, že jde o zvýraznění,
   a ne o přebarvení not — náhled multiplikuje stejně jako hotový tvar. */
.annot-layer .hl-preview { mix-blend-mode: multiply; opacity: 0.55; }

/* ===== Panely a modaly se kotví POD horní lištu (tlačítko i panel u sebe) ===== */

/* Tlačítko skoku umístěné PŘÍMO NA NOTÁCH — obdélník, který si uživatel
   naklepal třemi body (levý horní, levý spodní, pravý) a může ho posouvat tažením.
   Souřadnice jsou ve stejné soustavě jako anotační vrstva (CSS px stránky). */
.jump-on-page {
  position: absolute; top: 0; left: 0; width: 100%; height: 100%;
  pointer-events: none;   /* samotná vrstva nesmí blokovat kreslení/gesta */
  z-index: 19;
}
/* V nástroji Ruka (Upravit) musí tlačítko skoku pustit klepnutí až na anotační
   vrstvu — jinak ho ruka „neuchopí": tlačítko má pointer-events: auto a leží NAD
   vrstvou, takže pointerdown skončil na něm a na vrstvě se vůbec nespustil
   (uživatel sice viděl rámeček, ale tlačítko nešlo přesunout). */
.jump-on-page.edit-mode { pointer-events: none; }
.jump-on-page.edit-mode .jump-on-btn { pointer-events: none; }
.jump-on-btn {
  position: absolute; pointer-events: auto;
  display: flex; align-items: center; justify-content: center;
  padding: 2px 6px; box-sizing: border-box;
  background: var(--accent); border: 1.5px solid var(--accent);
  border-radius: 8px; color: #17130f;
  font-weight: 700; font-size: clamp(0.7rem, 2vw, 0.95rem);
  line-height: 1.1; text-align: center; overflow: hidden;
  cursor: pointer; touch-action: manipulation;
  /* Tlačítko se NAROVNÁ proti otočení papíru (Jan: „po vložení tlačítka pro
     skok je tlačítko také obráceně, textem vzhůru nohama“). Kotva (střed
     obdélníku) zůstává tam, kam ji uživatel naklepal; otáčí se jen obsah
     tlačítka, takže popisek je čitelný v každé orientaci. Rotace je čistě
     CSS → sleduje i živé otáčení prsty bez překreslení. */
  transform: rotate(calc(-1 * var(--rot, 0deg)));
  transform-origin: center center;
}
.jump-on-btn:active { background: var(--bg-elev2); border-color: var(--border); color: var(--text); }
/* Náhled před uložením — čárkovaně, ať je jasné, že ještě není uložený
   (barva i písmo jdou z inline stylu, aby náhled vypadal jako hotové tlačítko) */
.jump-on-btn.preview {
  border: 2px dashed var(--accent);
  color: var(--text); pointer-events: none; opacity: 0.8;
}
/* Nápověda u sběru tří bodů (v panelu skoku) */
.jp-hint {
  font-size: 0.82rem; color: var(--accent); font-weight: 600;
  background: var(--bg-elev2); border-radius: 8px; padding: 6px 8px;
  max-width: 300px;   /* dlouhý hint jinak roztáhne celý panel (jako u anotací) */
}
/* Nápověda při umisťování tlačítka na noty — úzká lišta DOLE, aby nezakrývala
   noty, na které uživatel klepá. Panel skoku je při umisťování schovaný. */
.jp-place-hint {
  position: absolute; left: 50%; bottom: calc(16px + var(--sab)); transform: translateX(-50%);
  display: flex; align-items: center; gap: 10px;
  background: var(--bg-elev); border: 1.5px solid var(--accent); border-radius: 22px;
  padding: 8px 16px; box-shadow: 0 4px 18px rgba(0,0,0,0.6); z-index: 32;
  font-size: 0.85rem; font-weight: 600; color: var(--text); white-space: nowrap;
}
.jp-place-count { color: var(--accent); font-weight: 700; }

/* Skoky (Da Capo / VIDE) bez umístění — velká tlačítka na pravém okraji.
   Jan je chce velké (mačkají se při zpěvu). */
.jump-strip {
  position: absolute; right: 16px;
  top: calc(var(--topbar-h, 96px) + (100dvh - var(--topbar-h, 96px)) / 2);
  display: flex; flex-direction: column; align-items: flex-end; gap: 8px; z-index: 24;
  pointer-events: none;
}
.jump-btn {
  background: var(--accent); border: 1px solid var(--accent);
  border-radius: 24px; padding: 12px 22px; font-size: 1rem; font-weight: 700;
  color: #17130f; cursor: pointer;
  box-shadow: 0 4px 14px rgba(0,0,0,0.5);
  touch-action: manipulation; pointer-events: auto;
}
.jump-btn:active { background: var(--bg-elev2); border-color: var(--border); color: var(--text); }

/* CÍL SKOKU na cílové stránce — plochý čárkovaný rámeček v barvě skoku
   (Jan, 18. 11. 2026). Leží uvnitř .stage, takže se posouvá a zoomuje spolu
   s notami; ukazuje, kde se má po skoku začít hrát. Do exportu PDF se
   nekreslí — je to orientační pomůcka při hraní, ne poznámka v notách. */
.jump-target-mark {
  position: absolute; box-sizing: border-box;
  border: 2px dashed #c9a87c; border-radius: 8px;
  background: rgba(201,168,124,0.10);
  pointer-events: none; opacity: 0.6;
}
/* Rozpracovaný cíl (ještě neuložený) = tečkovaně a výrazněji */
.jump-target-mark.preview { border-style: dotted; opacity: 0.85; }
/* Po použití skoku se cíl na 4 s rozsvítí plnou barvou, aby ho oko našlo.
   Tloušťka i tvar zůstávají z dat skoku — CSS jen zjasní linku. */
.jump-target-mark.flash { border-style: solid; opacity: 1; }
/* Označený prvek skoku (klepnutí na „Tlačítko“ / „Značku cíle“ v okně Skoky).
   Plný akcentní rámeček mimo prvek — žádný glow (mobilní PWA, Jan). */
.jump-target-mark.selected,
.jump-on-btn.selected {
  outline: 2px solid var(--accent);
  outline-offset: 3px;
}

/* --- PŘETAHOVÁNÍ PANELŮ (Jan, Oct 2026) ---
   Panely (anotace, zvětšení, rotace, odebrání stránek, skoky, záložky) se dají
   odtáhnout mimo noty. Posun drží --pd-x/--pd-y z panelStyle(); transform
   panelů proto zůstává tady v CSS (jinak by se ztratilo centrování zoomu). */
.jump-panel, .annot-panel {
  transform: translate(var(--pd-x, 0px), var(--pd-y, 0px));
}
.panel-grip {
  flex: 0 0 auto; width: 30px; height: 30px; padding: 0; line-height: 1;
  border-radius: 50%; border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text-dim); font-size: 0.95rem; cursor: grab;
  touch-action: none;   /* tah po úchytu nesmí posouvat stránku ani listovat */
}
.panel-grip:active { background: var(--accent); border-color: var(--accent); color: #17130f; }

.jump-panel {
  position: absolute; top: calc(var(--topbar-h, 96px) + 8px); left: 16px;
  display: flex; flex-direction: column; gap: 8px;
  background: var(--bg-elev); border: 1px solid var(--border); border-radius: 16px;
  padding: 12px; box-shadow: 0 4px 18px rgba(0,0,0,0.6); z-index: 25; max-width: 94vw;
  /* Panel sám nikdy nesmí přetéct mimo displej (Jan: seznam záložek přetékal dolů).
     Přebytek řeší scroll uvnitř .jp-list, takže zadávací pole i tlačítko Zavřít
     zůstávají pořád vidět. */
  max-height: calc(100dvh - var(--topbar-h, 96px) - 24px);
  overflow: hidden;
}
.jp-title { font-weight: 700; font-size: 0.95rem; }
.jp-row { display: flex; gap: 8px; align-items: center; }
.jp-btn {
  background: var(--bg-elev2); border: 1px solid var(--border);
  border-radius: 10px; padding: 8px 12px; font-size: 0.9rem; color: var(--text); cursor: pointer;
  touch-action: manipulation;
}
.jp-btn.on { border-color: var(--accent); background: var(--bg-elev); }
.jp-btn.primary { background: var(--accent); color: #17130f; border-color: var(--accent); font-weight: 600; }
.jp-btn:disabled { opacity: 0.35; pointer-events: none; }
/* Menší varianta pro řadu voleb (Malé / Střední / Velké) — musí se vejít tři
   do jednoho řádku panelu vedle popisku. */
.jp-btn.sm { padding: 6px 9px; font-size: 0.82rem; }
.jp-lbl { font-size: 0.82rem; color: var(--text-dim); font-weight: 600; flex: 0 0 auto; min-width: 54px; }
/* Barvy tlačítka skoku — ploché čtverečky, žádný hover (mobilní PWA).
   Vybraná barva = plný akcentní rámeček, nezvýrazňuje se jen barvou
   (u tmavých barev by splynula s pozadím). */
.jp-swatches { flex-wrap: wrap; }
.jp-sw {
  width: 30px; height: 30px; border-radius: 8px; border: 2px solid transparent;
  padding: 0; cursor: pointer; touch-action: manipulation;
}
.jp-sw.on { box-shadow: 0 0 0 2px var(--text); }
/* „Stejná barva jako tlačítko“ — jen obrys v barvě tlačítka */
.jp-sw.same {
  background: var(--bg-elev2); color: var(--text); font-weight: 700;
  display: flex; align-items: center; justify-content: center;
  border-width: 2px; border-style: solid;
}
/* Posuvníky šířky/výšky značky cíle */
.jp-range { flex: 1; min-width: 0; accent-color: var(--accent); height: 24px; }
.jp-mark-cfg { display: flex; flex-direction: column; gap: 6px; }
/* --- Prvky skoku zanořené pod skokem v seznamu (tlačítko / značka cíle) --- */
.jp-jump-card { display: flex; flex-direction: column; gap: 5px; }
.jp-jump-card.editing > .jp-item { border-color: var(--accent); }
.jp-parts { display: flex; flex-direction: column; gap: 4px; padding-left: 20px; }
.jp-part {
  display: flex; align-items: center; gap: 8px; width: 100%;
  background: transparent; border: 1px dashed var(--border); border-radius: 9px;
  padding: 6px 9px; color: var(--text-dim); font-size: 0.78rem;
  text-align: left; cursor: pointer; touch-action: manipulation;
}
.jp-part.on { border-style: solid; border-color: var(--accent); color: var(--text); }
.jp-part-ic { flex: 0 0 auto; font-size: 0.95rem; }
.jp-part-name { font-weight: 600; flex: 0 0 auto; }
.jp-part-where { margin-left: auto; font-size: 0.72rem; opacity: 0.9; white-space: nowrap; }
/* Barevná tečka u položky v seznamu skoků */
.jp-dot { flex: 0 0 auto; width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
.jp-input {
  flex: 1; min-width: 0; background: var(--bg-elev2); border: 1px solid var(--border);
  border-radius: 10px; padding: 8px 10px; color: var(--text); font-size: 0.9rem;
}
/* Input PŘÍMO V ŘÁDKU záložky (přejmenování na místě) — o něco menší než
   pole pro novou záložku, ať se řádek nerozjede do výšky. */
.jp-input-edit { padding: 5px 8px; font-size: 0.85rem; }
/* Číslo stránky v řádku záložky — úzké pole vedle názvu (nesmí ukrást celý
   řádek, název potřebuje místo). */
.jp-input.bm-page-input { flex: 0 0 auto; width: 58px; padding: 5px 6px; font-size: 0.85rem; text-align: center; }
.jp-close { background: var(--bg-elev2); border: 1px solid var(--border); border-radius: 10px; padding: 8px; color: var(--text); cursor: pointer; }

/* Značky — dvě sekce (Čísla / Písmena), ploché bez hoverů (mobilní PWA). */
.marks-panel { min-width: 250px; max-width: 320px; }
.marks-sec { margin-top: 2px; }
.marks-list { display: flex; flex-direction: column; gap: 4px; max-height: 210px; overflow-y: auto; }
.marks-item { display: flex; align-items: center; gap: 4px; }
.marks-go {
  flex: 1 1 auto; display: flex; align-items: center; justify-content: space-between; gap: 8px;
  background: var(--bg-elev2); border: 1px solid var(--border); border-radius: 10px;
  padding: 7px 9px; color: var(--text); cursor: pointer;
}
.marks-go:active { background: rgba(51,46,43,0.8); }
.marks-text { font-weight: 700; font-size: 0.95rem; }
.marks-page { font-size: 0.78rem; opacity: 0.7; }
.marks-del {
  flex: 0 0 auto; width: 30px; height: 30px; border-radius: 8px;
  background: var(--bg-elev2); border: 1px solid var(--border); color: var(--text); cursor: pointer;
}
.marks-new { flex-wrap: wrap; }
.tb-mark { font-weight: 700; font-size: 0.95rem; }
.jp-cur { color: var(--text); font-size: 0.9rem; font-weight: 600; }

/* Záložky + značky — vždy viditelná lišta u spodní hrany, overlay nad plátnem. */
.bottom-strip {
  position: fixed; left: 16px; right: 16px; bottom: calc(4px + var(--sab));
  display: flex; align-items: center; gap: 6px; z-index: 22;
  /* Prázdné místo mezi přepínačem a lištou nesmí chytat dotyk — jinak by
     klepnutí „mezi“ blokovalo listování. Děti si pointer-events zapínají. */
  pointer-events: none;
}
.strip-switch {
  flex: 0 0 auto; display: flex; align-items: center; gap: 3px;
  padding: 3px; border-radius: 20px;
  background: rgba(28,25,23,0.28);
  border: 1px solid rgba(58,53,50,0.55);
  backdrop-filter: blur(3px);
  box-shadow: 0 2px 10px rgba(0,0,0,0.35);
  pointer-events: auto;
}
.strip-switch-btn {
  flex: 0 0 auto; width: 30px; height: 30px; padding: 0;
  display: inline-flex; align-items: center; justify-content: center;
  background: rgba(38,34,32,0.55); border: 1px solid rgba(58,53,50,0.7);
  border-radius: 50%; color: var(--text);
  font-size: 0.85rem; font-weight: 700; line-height: 1;
  cursor: pointer; touch-action: manipulation; pointer-events: auto;
}
.strip-switch-btn.on {
  background: var(--accent); border-color: var(--accent); color: #17130f;
}
.strip-switch-btn:active { background: rgba(51,46,43,0.8); }
.strip-switch-btn.on:active { background: var(--accent); }
.strip-switch-btn svg { display: block; }
/* Rozbalovací tlačítko záložky v liště značek — jiný tvar než značka, aby se
   nepletlo: jméno záložky, šipka a počet značek. Otevřená (aktuální) záložka
   má akcentní obrys; ostatní jsou ztlumené. Ploché, bez hoveru. */
.strip-group {
  flex: 0 0 auto; display: inline-flex; align-items: center; gap: 5px;
  height: 30px; padding: 0 9px;
  background: rgba(20,18,16,0.72); border: 1px solid rgba(58,53,50,0.7);
  border-radius: 12px; color: var(--text-dim);
  font-size: 0.78rem; font-weight: 600;
  cursor: pointer; touch-action: manipulation; pointer-events: auto;
}
.strip-group.on {
  border-color: var(--accent); color: var(--text);
  background: rgba(38,34,32,0.85);
}
.strip-group:active { background: rgba(51,46,43,0.9); }
.strip-group-caret { font-size: 0.7rem; opacity: 0.9; }
.strip-group-name { max-width: 132px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.strip-group-n {
  display: inline-flex; align-items: center; justify-content: center;
  min-width: 16px; height: 16px; padding: 0 3px; border-radius: 8px;
  background: rgba(255,255,255,0.12); color: var(--text-dim);
  font-size: 0.68rem; font-weight: 700;
}
.strip-group.on .strip-group-n { background: var(--accent); color: #17130f; }
.bookmark-strip {
  /* Uvnitř .bottom-strip: roste do šířky a sám se posouvá; přepínač zůstává
     na místě (jinak by u dlouhého seznamu odscrolloval z dosahu). */
  position: static; flex: 1 1 auto; min-width: 0;
  display: flex; flex-wrap: nowrap; gap: 6px; align-items: center;
  justify-content: flex-start; z-index: 22;
  overflow-x: auto; overflow-y: hidden;    /* jediný řádek, při přetečení horizontální scroll */
  scrollbar-width: none;                   /* skrýt scrollbar (Firefox) */
  -ms-overflow-style: none;                /* (IE) */
  padding: 3px 6px;
  pointer-events: auto;                     /* lišta musí reagovat, aby šla horizontálně scrollovat */
  /* .viewer má touch-action: none (obrana proti gestu zpět), takže posun
     musíme povolit tady — jinak by lišta přestala scrollovat. */
  touch-action: pan-x;
  /* Lišta má být JEN jemný pruh záložek nad notami, ne panel — skoro průhledná,
     bez výrazného stínu a s minimálním vnitřním okrajem. */
  background: rgba(28,25,23,0.28);
  border: 1px solid rgba(58,53,50,0.55);
  border-radius: 20px;
  backdrop-filter: blur(3px);
  box-shadow: 0 2px 10px rgba(0,0,0,0.35);
}
.bookmark-strip::-webkit-scrollbar { display: none; }  /* skrýt scrollbar (Chrome/Safari) */
.bookmark-btn {
  flex: 0 0 auto; display: inline-flex; align-items: center; gap: 5px;
  background: rgba(38,34,32,0.55); border: 1px solid rgba(58,53,50,0.7);
  border-radius: 16px; padding: 3px 9px;
  font-size: 0.85rem; font-weight: 600; color: var(--text);
  cursor: pointer; touch-action: manipulation; pointer-events: auto;
}
.bookmark-btn.circle {
  border-radius: 50%;
  width: 30px; height: 30px; padding: 0;
  justify-content: center;
}
.bookmark-btn.on {
  border-color: var(--accent);
  background: var(--accent);
  color: #17130f;
}
/* Číslo u aktivní záložky se obrací — na zlatém podkladu by zlatý odznak zmizel. */
.bookmark-btn.on .bk-num { background: #17130f; color: var(--accent); }
.bookmark-btn:active { background: rgba(51,46,43,0.8); }
.bookmark-btn.on:active { background: var(--accent); }
.bk-num {
  display: inline-flex; align-items: center; justify-content: center;
  min-width: 18px; height: 18px; padding: 0 3px;
  background: var(--accent); color: #17130f; border-radius: 50%;
  font-size: 0.72rem; font-weight: 700;
}
.bk-label { max-width: 140px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

/* Ruční zadání stránky — plovoucí modal, plochý design bez karet.
   Podklad začíná AŽ POD horní lištou (top: var(--topbar-h)), aby lišta zůstala
   viditelná a klikatelná — jinak klepnutí na lištu spadlo do podkladu a modal
   se zavřel. Klik mimo kartu (na podklad) modal pořád zavírá. */
.page-go-backdrop {
  position: fixed; left: 0; right: 0; bottom: 0; top: var(--topbar-h, 96px); z-index: 41;
  background: rgba(0,0,0,0.35);
  display: flex; align-items: flex-start; justify-content: center;
  padding: 16px;
}
.page-go {
  display: flex; flex-direction: column; gap: 10px;
  background: var(--bg-elev); border: 1px solid var(--border); border-radius: 16px;
  padding: 12px 14px; box-shadow: 0 4px 18px rgba(0,0,0,0.6); max-width: 94vw;
  /* Dialog má víc sekcí (posun i skoky v číslování) — na malém displeji se
     musí dát odscrollovat, jinak poslední řádek zmizí pod okrajem. */
  max-height: calc(100dvh - var(--topbar-h, 96px) - 32px);
  overflow-y: auto;
}
.pg-label { font-weight: 700; font-size: 0.95rem; }
.pg-row { display: flex; align-items: center; gap: 8px; }
.pg-input {
  width: 84px; background: var(--bg-elev2); border: 1px solid var(--border);
  border-radius: 10px; padding: 8px 10px; color: var(--text); font-size: 1rem;
  font-weight: 600; text-align: center;
}
.pg-total { color: var(--text-dim); font-size: 0.9rem; font-weight: 600; }
.pg-btn {
  background: var(--bg-elev2); border: 1px solid var(--border);
  border-radius: 10px; padding: 8px 12px; font-size: 0.9rem; color: var(--text); cursor: pointer;
  touch-action: manipulation;
}
.pg-btn.primary { background: var(--accent); color: #17130f; border-color: var(--accent); font-weight: 600; }

.jp-actions { margin-left: auto; display: flex; align-items: center; gap: 2px; }
.jp-drag {
  width: 32px; height: 32px; flex: 0 0 auto; padding: 0;
  background: transparent; border: none; border-radius: 50%;
  color: var(--text-dim); display: flex; align-items: center; justify-content: center;
  cursor: grab; touch-action: none;   /* touch-action: none → tažení neposouvá stránku */
}
.jp-drag:active { color: var(--text); }
.jp-item.dragging { border-color: var(--accent); }
.jp-item.dragging .jp-drag { color: var(--accent); }
.jp-icon {
  width: 32px; height: 32px; flex: 0 0 auto; padding: 0;
  background: transparent; border: none; border-radius: 50%;
  color: var(--text-dim); display: flex; align-items: center; justify-content: center;
  cursor: pointer; touch-action: manipulation;
}
.jp-icon:active { color: var(--text); }
.jp-icon.del:active { color: var(--danger); }
.jp-icon:disabled { opacity: 0.3; pointer-events: none; }

.ap-pen-label { color: var(--text-dim); font-size: 0.85rem; cursor: pointer; }
/* Sdílení: plochá tlačítka s textem (ikona + popis), žádný hover — jen stisk. */
.ap-share-btn {
  display: flex; align-items: center; gap: 6px;
  min-height: 36px; padding: 0 12px;
  border: 1px solid var(--border); border-radius: 8px;
  background: var(--bg-elev2); color: var(--text);
  font-size: 0.85rem; cursor: pointer; touch-action: manipulation;
}
.ap-share-btn:active { background: var(--accent); color: #17130f; border-color: var(--accent); }
.ap-share-btn:disabled { opacity: 0.4; pointer-events: none; }
.ap-tool.pen-only.on { border-color: var(--accent); }

/* Přehled stránek (miniatury + slider) — přes celou šířku, POD horní lištou
   (tlačítko i panel u sebe), ať nekryje spodní lištu záložek. */
.slider-panel {
  position: absolute; top: var(--topbar-h, 96px); left: 0; right: 0;
  display: flex; flex-direction: column; gap: 10px;
  background: var(--bg-elev); border-bottom: 1px solid var(--border);
  padding: 12px 25px 16px; box-shadow: 0 4px 18px rgba(0,0,0,0.6); z-index: 30;
}
.thumb-strip {
  display: flex; gap: 8px; overflow-x: auto; padding: 0;
  scrollbar-width: thin; -webkit-overflow-scrolling: touch;
  touch-action: pan-x;   /* viz lišta záložek — .viewer má none */
}
/* ✕ na miniaturách — odebrání stránky. Jen v pásu, ploché, bez hoveru. */
.thumb-x {
  position: absolute; top: 2px; left: 2px; z-index: 3;
  width: 22px; height: 22px; padding: 0; line-height: 1;
  border-radius: 50%; border: 1px solid rgba(0,0,0,0.45);
  background: rgba(20,18,16,0.78); color: #f0e6da;
  font-size: 0.72rem; cursor: pointer; touch-action: manipulation;
}
.thumb-x:active { background: var(--accent); color: #17130f; }
/* Panel odebírání stránek — seznam odebraných (kotví se pod lištu jako ostatní) */
.pages-list {
  position: absolute; top: calc(var(--topbar-h, 96px) + 52px); right: 8px;
  width: min(320px, calc(100% - 16px));
  display: flex; flex-direction: column; gap: 6px;
  background: var(--bg-elev); border: 1px solid var(--border); border-radius: 10px;
  padding: 10px 12px; box-shadow: 0 4px 18px rgba(0,0,0,0.6); z-index: 31;
  max-height: min(46dvh, 340px); overflow-y: auto;
}
/* Počítadlo: doplněk „(z N)" je jen informace, nesmí přebít hlavní číslo */
.tb-page-of { font-weight: 400; opacity: 0.72; font-size: 0.9em; }
/* Nápověda v dialogu zadání stránky (odebrané stránky se přeskakují) */
.pg-hint { font-size: 0.8rem; color: var(--text-dim); line-height: 1.35; }
/* Posun číslování v dialogu Přejít na stránku — jeden plochý řádek. */
.pg-offset {
  display: flex; align-items: center; gap: 8px;
  border-top: 1px solid var(--border); padding-top: 10px;
}
.pg-offset-label { font-size: 0.85rem; color: var(--text-dim); flex: 1; }
.pg-offset-input {
  width: 72px; padding: 7px 9px; text-align: center;
  background: var(--bg); border: 1px solid var(--border); border-radius: 8px;
  color: var(--text); font-size: 0.95rem;
}
.zp-val.dim { opacity: 0.55; }
/* Seznam skoků v číslování — pod zadávacím řádkem, ploché řádky bez karet. */
.pg-jumps {
  display: flex; flex-direction: column; gap: 6px;
  border-top: 1px solid var(--border); padding-top: 10px;
}
.pg-jumps .jp-item { padding: 6px 8px; }
.pg-jumps .jp-item .jp-btn { flex: 0 0 auto; }
.thumb-item {
  position: relative; flex: 0 0 auto; width: 72px; height: 96px;
  border-radius: 6px; overflow: hidden; border: 2px solid var(--border);
  background: #fff; padding: 0; cursor: pointer; touch-action: manipulation;
}
.thumb-item.on { border-color: var(--accent); }
/* Mezera virtuálního pásu — drží geometrii pro scroll i slider (prvky v DOM
   jsou jen okolo aktuální stránky). */
.thumb-spacer { flex: 0 0 auto; height: 96px; }
.thumb-item img { display: block; width: 100%; height: 100%; object-fit: contain; }
.thumb-loading { display: flex; align-items: center; justify-content: center; height: 100%; color: var(--text-dim); font-size: 0.9rem; }
.thumb-num {
  position: absolute; bottom: 2px; right: 2px;
  background: rgba(0,0,0,0.7); color: #fff; font-size: 0.7rem; font-weight: 600;
  padding: 1px 5px; border-radius: 8px;
}
.slider { width: calc(100% - 24px); margin: 0 12px; accent-color: var(--accent); }
/* Seznam existujících záložek / skoků — SCROLLOVATELNÝ.
   Při mnoha záložkách jinak přetékal pod okraj displeje a poslední nebyly
   dosažitelné. Pole pro novou záložku a "Zavřít" zůstávají vidět nad/pod ním. */
.jp-list {
  display: flex; flex-direction: column; gap: 6px;
  border-top: 1px solid var(--border); padding-top: 10px;
  overflow-y: auto; overflow-x: hidden;
  max-height: min(46dvh, 340px);
  -webkit-overflow-scrolling: touch;
  touch-action: pan-y;   /* svislý posun seznamu (lišta má touch-action: none) */
}
.jp-subtitle { font-size: 0.85rem; font-weight: 600; color: var(--text-dim); }
.jp-item {
  display: flex; align-items: center; gap: 8px;
  background: var(--bg-elev2); border: 1px solid var(--border); border-radius: 10px; padding: 8px 10px;
}
/* Prázdný slot, kam tažená záložka spadne — přesně na místě, kde je duch. */
.jp-gap {
  flex: 0 0 auto; box-sizing: border-box;
  border: 1px dashed var(--accent); border-radius: 10px;
  background: transparent;
}
/* Značky — seznam má stejný vzhled jako seznam záložek (jp-item).
   Skupina = jedna záložka: statický nadpis + řádky pod ním. */
.mk-group { display: flex; flex-direction: column; gap: 4px; }
.mk-group-title { margin-top: 2px; }
/* Popisek značky je tlačítko (klepnutí = skok na značku). */
.mk-label {
  flex: 1 1 auto; min-width: 0; display: flex; align-items: center;
  justify-content: space-between; gap: 8px;
  background: transparent; border: none; padding: 0; margin: 0;
  color: var(--text); font: inherit; text-align: left;
  cursor: pointer; touch-action: manipulation;
}
.mk-label:active { color: var(--accent); }

/* Duch taženého řádku (záložky i značky) — plave pod prstem. */
.jp-item.bm-ghost,
.jp-item.jp-ghost {
  border-color: var(--accent);
  box-shadow: 0 8px 22px rgba(0, 0, 0, 0.45);
  will-change: transform;
  user-select: none;
}
/* line-height s rezervou: s `normal` + overflow:hidden se u českých velkých
   písmen (Č, Ř, Š, Ž) ořezával háček/čárka a první písmeno vypadalo zkoseně
   a uříznuté (Jan, 20. 11. 2026). */
.jp-item-label { font-weight: 600; font-size: 0.9rem; line-height: 1.45; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.jp-item-pages { color: var(--text-dim); font-size: 0.8rem; white-space: nowrap; }
.jp-del {
  margin-left: auto; width: 30px; height: 30px; flex: 0 0 auto; border-radius: 50%;
  border: 1px solid var(--border); background: var(--bg-elev); color: var(--danger);
  display: flex; align-items: center; justify-content: center; cursor: pointer; font-size: 0.9rem;
}

/* Plovoucí tlačítka byla zrušena — všechna ovládací tlačítka jsou v horní liště. */

/* Plovoucí panel anotací — větší, kategorizovaný. Kotví se POD horní lištu.
   position: fixed → přes overlay; max-height s interním scrollením. */
.annot-panel {
  position: absolute; top: calc(var(--topbar-h, 96px) + 8px); left: 16px;
  display: flex; flex-direction: column; align-items: stretch; gap: 12px;
  background: var(--bg-elev); border: 1px solid var(--border); border-radius: 18px;
  padding: 12px; box-shadow: 0 4px 18px rgba(0,0,0,0.6);
  z-index: 26; max-width: 96vw; min-width: 220px;
  max-height: calc(100dvh - var(--topbar-h, 96px) - 24px);
  overflow-y: auto;
}
.ap-header {
  display: flex; align-items: center; justify-content: space-between;
  width: 100%;
}
.ap-title { font-weight: 700; font-size: 0.95rem; }
.ap-cat { display: flex; flex-direction: column; gap: 8px; }
.ap-cat-label {
  font-size: 0.72rem; font-weight: 600; letter-spacing: 0.5px;
  text-transform: uppercase; color: var(--text-dim);
}
.ap-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.toggle-row { width: 100%; }
.ap-collapse {
  width: 32px; height: 32px; flex: 0 0 auto; padding: 0;
  background: transparent; border: none; border-radius: 50%;
  color: var(--text-dim); display: flex; align-items: center; justify-content: center;
  cursor: pointer; touch-action: manipulation;
}
.ap-collapse:active { color: var(--text); }
.ap-collapse-label { font-size: 0.85rem; color: var(--text-dim); cursor: pointer; }
.ap-tool.mus { font-size: 1.15rem; font-weight: 700; }
/* Ikona nástroje Dynamika = skutečný glyf z fontu NotyDyn (ne unicode 𝆏, který
   se na různých zařízeních vykresluje různě nebo vůbec). */
.dyn-ico { font-family: 'NotyDyn', serif; font-size: 1.5rem; line-height: 1; }
.op-row { width: 100%; gap: 8px; }
.ap-op-label { font-size: 0.8rem; color: var(--text-dim); white-space: nowrap; }
.ap-opacity { flex: 1; min-width: 0; accent-color: var(--accent); height: 4px; }
.ap-op-val { font-size: 0.8rem; color: var(--text-dim); min-width: 32px; text-align: right; }
.ap-tool {
  width: 40px; height: 40px; flex: 0 0 auto; min-width: 0; padding: 0;
  border-radius: 50%; box-sizing: border-box;
  border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text); font-size: 1.15rem; cursor: pointer;
  display: flex; align-items: center; justify-content: center;
  touch-action: manipulation;
}
.ap-tool.on { background: var(--accent); color: #17130f; border-color: var(--accent); }
.ap-tool:disabled { opacity: 0.35; pointer-events: none; }
.ap-color {
  width: 30px; height: 30px; flex: 0 0 auto; min-width: 0; padding: 0;
  border-radius: 50%; box-sizing: border-box;
  border: 2px solid var(--border); cursor: pointer;
  box-shadow: 0 2px 6px rgba(0,0,0,0.3);
}
.ap-color.on { border-color: var(--accent); }
/* ⚠️ ZNAKY V KRUHOVÝCH TLAČÍTKÁCH SEDÍ PODLE METRIK PÍSMA, NE PODLE STŘEDU ŘÁDKU.
   Naměřeno z pixelů (scripts/diag-menu-centering.py, snímek obrazovky): čísla
   velikosti měla střed otisku o ~1,2 px NAD středem tlačítka, „T“ o ~2,25 px
   a glyf dynamiky z fontu NotyDyn o ~3,0 px. Jan: „čísla a znaky nejsou
   vycentrovaný uprostřed tlačítek“. Flex centruje ŘÁDEK, ale znak v něm visí
   podle účaří — proto se textové znaky posouvají dolů.

   ⚠️ EMOJI SE NEPOSOUVAJÍ — canvas u nich měří záložní písmo, ne barevný glyf,
   a emoji mají svůj vlastní střed (naměřeno: bez posunu sedí).
   ⚠️ Hodnoty jsou ZMĚŘENÉ a jsou to kompromisy: přesnost měření z pixelů je
   0,5 px (fyzické pixely při dsf=2), takže zbytek je do ~1 px. Zkusila jsem
   posun počítat z metrik fontu pro každý znak zvlášť — u glyfů NotyDyn to
   SELHALO (canvas je měří záložním písmem) a vyšlo to hůř, proto jsou tu pevné
   hodnoty. Když se změní font nebo velikost znaků, přeměř. */
.ap-tool > span.ap-glyph:not(.emoji), .ap-size > span, .dyn-ico {
  display: inline-block;
  transform: translateY(var(--glyph-nudge, 1.2px));
}
/* Pevné posuny — ZMĚŘENÉ kalibrací `scripts/calibrate-menu-glyphs.py`, která
   v jednom běhu projede řadu hodnot a najde tu, při které je střed otisku přesně
   ve středu tlačítka (ladit to rebuildem je plýtvání: jeden rebuild na jednu
   hodnotu). Znaménko: kladná odchylka = znak je NÍŽ, než má být.
   Emoji se neposouvají — canvas u nich měří záložní písmo, ne barevný glyf;
   kalibrace u nich ukázala odchylku nezávislou na posunu (−1 px), takže posunem
   se to nespraví. */
.ap-tool > span.ap-glyph.emoji { --glyph-nudge: 0px; }
.ap-glyph.t-glyph { --glyph-nudge: 1.0px; }         /* „T“   (kalibrace: 1,00) */
.ap-tool.mus .ap-glyph { --glyph-nudge: 0px; }      /* „<“/„>“ (kalibrace: 0,00) */
.ap-size span { --glyph-nudge: 1.5px; }             /* čísla velikosti (kalibrace: 1,50) */
.dyn-ico { --glyph-nudge: 3.5px; }                  /* „mf“  (kalibrace: 3,50) */
/* Značky (♮, ♯, trylek…) mají jiný otisk než „mf“ — kalibrace pro ně vyšla 0,25 px.
   Drž je zvlášť, ať se jedno neladí na úkor druhého. */
.ap-tool[title^='Značky'] .dyn-ico { --glyph-nudge: 0.25px; }
/* Ikona nástroje Vkládání not = nota z fontu. Její otisk visí ÚPLNĚ JINAK než
   „mf“ nebo značky: nota má skoro celý otisk NAD účařím (nožička nahoru), takže
   ho flex vycentruje vysoko. Naměřeno `scripts/diag-note-icon-centering.py`
   (z pixelů, výřez přes CELÉ tlačítko): bez posunu je střed otisku 8,5 px nad
   středem tlačítka → posun 8,5 px. */
.ap-tool[title^='Vkládání not'] .dyn-ico { --glyph-nudge: 8.5px; }
/* Tlačítko skupiny notových nástrojů má TAKÉ ikonu noty → stejný posun. */
.ap-tool.nota-tool .dyn-ico { --glyph-nudge: 8.5px; }
/* Ikona skupiny notových nástrojů = PÁR OSMIN (dvě noty + trámec) skládaný
   z glyfů fontu. Je to SVG, takže se neposouvá přes `--glyph-nudge` — flex ho
   vycentruje sám. Výška 24 px ≈ stejný otisk jako ostatní ikony v řadě. */
.ico-pair { display: block; width: auto; height: 24px; overflow: visible; }
.ap-size {
  width: 34px; height: 34px; flex: 0 0 auto; min-width: 0; padding: 0;
  border-radius: 50%; box-sizing: border-box;
  border: 1px solid var(--border); background: var(--bg-elev2);
  display: flex; align-items: center; justify-content: center; cursor: pointer;
}
.ap-size span { font-size: 0.9rem; color: var(--text); line-height: 1; }
.ap-size.on span { color: #fff; }
.ap-size.on { border-color: var(--accent); }
/* Způsob zvýrazňovače (3 body / Obdélník / Volně) — ploché segmenty přes celou
   šířku řádku, stav jen podle vybrané volby (žádné hover efekty). */
.ap-hl-modes { width: 100%; gap: 6px; }
.ap-mode {
  flex: 1 1 0; min-width: 0; height: 34px; padding: 0 6px;
  box-sizing: border-box; border-radius: 10px;
  border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text); font-size: 0.8rem; font-family: inherit; line-height: 1;
  cursor: pointer; touch-action: manipulation;
}
.ap-mode.on { border-color: var(--accent); color: var(--accent); }
/* Rozbalovací seznam místo nativního <select> (ten na tabletu nešel zavřít
   opětovným ťuknutím). Tlačítko vypadá stejně jako ostatní voliče v panelu. */
.ap-select-row { width: 100%; gap: 8px; }
.ap-select-btn { display: flex; align-items: center; justify-content: space-between; gap: 8px; cursor: pointer; }
.ap-select-btn.open { border-color: var(--accent); }
.ap-caret { opacity: 0.7; font-size: 0.75rem; }
/* Hodnoty jako malá mřížka — ťukne se na číslo, žádné posouvání dlouhého
   seznamu; při 50 hodnotách se mřížka scrolluje (max 3 řádky). */
.ap-size-menu {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(52px, 1fr));
  gap: 4px; max-height: 124px; overflow-y: auto; width: 100%;
  padding: 2px; box-sizing: border-box;
}
.ap-size-item {
  height: 34px; padding: 0; border-radius: 9px; cursor: pointer;
  border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text); font-size: 0.82rem; font-family: inherit;
  touch-action: manipulation;
}
.ap-size-item.on { border-color: var(--accent); color: var(--accent); }
.ap-select {
  flex: 1 1 auto; min-width: 0; height: 34px; padding: 0 8px;
  box-sizing: border-box; border-radius: 10px;
  border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text); font-size: 0.85rem; font-family: inherit;
  touch-action: manipulation;
}
/* Číselné pole (Výška obdélníku zvýrazňovače) — stejný plochý rámeček. */
.ap-num {
  width: 76px; height: 34px; box-sizing: border-box; padding: 0 8px;
  border-radius: 10px; border: 1px solid var(--border);
  background: var(--bg-elev2); color: var(--text);
  text-align: center; font-size: 0.9rem; font-family: inherit; line-height: 1;
  -moz-appearance: textfield; appearance: textfield;
}
.ap-num::-webkit-outer-spin-button,
.ap-num::-webkit-inner-spin-button { -webkit-appearance: none; margin: 0; }
/* Čísla taktů: vstup „další číslo" a hodnota velikosti. Ploché jako zbytek
   panelu — žádná karta, jen rámeček v barvě ostatních ovládacích prvků. */
.ap-bar-next {
  width: 68px; height: 34px; box-sizing: border-box; padding: 0 6px;
  border-radius: 10px; border: 1px solid var(--border);
  background: var(--bg-elev2); color: var(--text);
  text-align: center; font-size: 0.9rem; font-family: inherit; line-height: 1;
  -moz-appearance: textfield; appearance: textfield;
}
.ap-bar-next::-webkit-outer-spin-button,
.ap-bar-next::-webkit-inner-spin-button { -webkit-appearance: none; margin: 0; }
.ap-bar-val { font-size: 0.9rem; color: var(--text); min-width: 26px; text-align: center; }
/* Přepínač „Skrytá / Viditelná“ — plochý, jen rámeček jako ostatní ovládání. */
.bar-hidden {
  width: auto; min-width: 96px; padding: 0 10px; border-radius: 10px;
}
.bar-hidden span { font-size: 0.82rem; color: var(--text); line-height: 1; }
.bar-hidden.on { border-color: var(--accent); }
.bar-hidden.on span { color: var(--accent); }
.ap-hint { font-size: 0.72rem; color: var(--text-dim); line-height: 1.35; padding: 2px 2px 0;
  max-width: 320px; white-space: normal; }
.ap-delpage { font-size: 0.55rem; font-weight: 700; margin-left: 1px; }

/* SAMOSTATNÉ malé okno čísel taktů (Jan, Nov 2026) — není součástí anotačního
   panelu: ten je vysoký, takže se při počítání taktů v systému musel pořád
   schovávat a s ním mizelo i „Další“ a „Krok“. Tenhle panel drží JEN číslování,
   je úzký (jedna kolona) a výchozí místo má v pravém horním rohu, kde notám
   nejmíň překáží. Dá se odtáhnout úchytem; posun drží --pd-x/--pd-y. */
.barnum-panel {
  position: absolute; top: calc(var(--topbar-h, 96px) + 8px); right: 12px; left: auto;
  transform: translate(var(--pd-x, 0px), var(--pd-y, 0px));
  display: flex; flex-direction: column; gap: 6px;
  background: var(--bg-elev); border: 1px solid var(--border); border-radius: 14px;
  padding: 8px 10px; box-shadow: 0 4px 18px rgba(0,0,0,0.6); z-index: 27;
  width: 234px; max-width: 92vw;
}
.bn-head { display: flex; align-items: center; justify-content: space-between; gap: 4px; }
/* Nadpis se smí zkrátit: v hlavičce je ✕ + dočíslování systému + lupa + výběr
   indexu + úchyt a do 212 px se to s plným nadpisem nevejde (naměřeno
   scrollWidth 235 vs clientWidth 212). */
.bn-title {
  font-size: 0.72rem; font-weight: 700; color: var(--text); white-space: nowrap;
  min-width: 0; flex: 0 1 auto; overflow: hidden; text-overflow: ellipsis;
}
.barnum-panel .panel-grip { width: 26px; height: 26px; font-size: 0.85rem; }
/* Lupa — stejný malý kruh jako úchyt, vedle nadpisu. Zapnutá = akcent. */
.bn-pick {
  flex: 0 0 auto; width: 26px; height: 26px; padding: 0;
  border-radius: 50%; border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text-dim); cursor: pointer; touch-action: manipulation;
  display: flex; align-items: center; justify-content: center;
}
.bn-pick svg, .bn-fill svg { display: block; }
.bn-fill {
  width: 26px; height: 26px; flex: 0 0 auto; padding: 0;
  border-radius: 50%; border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text); display: flex; align-items: center; justify-content: center;
  cursor: pointer; touch-action: manipulation;
}
.bn-fill.on { background: var(--accent); border-color: var(--accent); color: #17130f; }
/* Zavření číslování — malé, ale vždy po ruce: se schovanou lištou je to jediná
   cesta zpět do čtení (a vrátí horní lištu). */
.bn-close {
  width: 26px; height: 26px; flex: 0 0 auto; padding: 0;
  border-radius: 50%; border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text-dim); display: flex; align-items: center; justify-content: center;
  cursor: pointer; touch-action: manipulation;
}
.bn-close:active { background: var(--accent); border-color: var(--accent); color: #17130f; }
/* Zpět — ploché tlačítko vedle „Smazat všechny“ (v hlavičce už není místo:
   název + ✕ + lupa + dočíslování + úchyt se do 214 px nevejdou). */
.bn-undo {
  flex: 0 0 auto; height: 30px; padding: 0 9px; border-radius: 9px;
  border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text); font-size: 0.76rem; font-family: inherit; line-height: 1;
  display: flex; align-items: center; gap: 5px; cursor: pointer;
  touch-action: manipulation;
}
.bn-undo svg { display: block; }
.bn-undo:active { background: var(--accent); border-color: var(--accent); color: #17130f; }
.bn-undo:disabled { opacity: 0.35; cursor: default; }
/* Volba mezi dvěma přečtenými čísly — velká plochá tlačítka s číslem. */
.bn-choice {
  display: flex; align-items: center; flex-wrap: wrap; gap: 6px;
  border-top: 1px solid var(--border); padding-top: 6px;
}
.bn-choice-q { font-size: 0.72rem; color: var(--text-dim); flex: 1 1 100%; }
.bn-choice-btn {
  min-width: 46px; height: 34px; padding: 0 10px; border-radius: 10px;
  border: 1px solid var(--accent); background: var(--bg-elev2);
  color: var(--text); font-size: 1rem; font-weight: 700; font-family: inherit;
  cursor: pointer; touch-action: manipulation;
}
.bn-choice-btn:active { background: var(--accent); color: #17130f; }
.bn-choice-x {
  width: 28px; height: 28px; padding: 0; flex: 0 0 auto;
  border-radius: 50%; border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text-dim); font-size: 0.8rem; line-height: 1; cursor: pointer;
  touch-action: manipulation;
}
.bn-pick.on { background: var(--accent); border-color: var(--accent); color: #17130f; }
/* NÁHLED CELÉ STRÁNKY: okno číslování se smrskne na potvrzení. Schovává se jen
   to, co při náhledu nemá co dělat (hlavička s lupou, počítadla, skok, hinty),
   potvrzovací řádek zůstává. Pole „Další“/„Krok“ se schovávají přes CSS, ne
   `v-if` — `syncBarFieldsFromDom` je čte z DOM před vložením čísla. */
.barnum-panel.preview-only .bn-head,
.barnum-panel.preview-only .bn-row,
.barnum-panel.preview-only .bn-hint,
.barnum-panel.preview-only .bn-page,
.barnum-panel.preview-only .bn-choice,
.barnum-panel.preview-only .bn-diag { display: none; }
/* Panel se vejde jen na obsah (jinak by držel 234 px a kryl noty pod sebou)
   a potvrzení ztratí oddělovací linku, protože nad ním už nic není. */
.barnum-panel.preview-only { width: auto; max-width: min(420px, 92vw); }
.barnum-panel.preview-only .bn-fill-preview { border-top: 0; padding-top: 0; }
/* Potvrzení dočíslování: ploché, bez karty; obě tlačítka ≥ 34 px (dotyk).
   ⚠️ Řádek se MUSÍ zalamovat. Panel má 234 px (vnitřek 214 px) a česká věta
   „Celá stránka: 3 systémů → 12 čísel (5–16), 3 prvních taktů dopočteno“ je
   sama širší — bez `flex-wrap` vylézalo „Zrušit“ mimo okno (Jan, listopad 2026).
   Text proto dostane CELÝ řádek a tlačítka se o zbytek podělí rovným dílem. */
.bn-fill-preview {
  display: flex; align-items: center; gap: 6px; flex-wrap: wrap;
  border-top: 1px solid var(--border); padding-top: 6px;
}
.bn-fill-q { flex: 1 1 100%; min-width: 0; font-size: 0.72rem; color: var(--text-dim); }
.bn-fill-warn { flex: 1 1 100%; font-size: 0.7rem; color: #e5a44a; }
.bn-fill-ok, .bn-fill-no {
  flex: 1 1 0; min-width: 0; height: 34px; padding: 0 12px; border-radius: 10px; cursor: pointer;
  font-family: inherit; font-size: 0.82rem; font-weight: 700;
  touch-action: manipulation;
}
.bn-fill-ok { border: 1px solid var(--accent); background: var(--bg-elev2); color: var(--text); }
.bn-fill-ok:active { background: var(--accent); color: #17130f; }
.bn-fill-no { border: 1px solid var(--border); background: var(--bg-elev2); color: var(--text-dim); }
.bn-fill-no:active { background: var(--border); color: var(--text); }
/* Náhled čísel v notách — jen obrys, ať je vidět, co se chystá. */
.bn-row { display: flex; align-items: center; gap: 6px; }
.bn-label { font-size: 0.72rem; color: var(--text-dim); width: 32px; flex: 0 0 auto; }
.bn-btn {
  width: 30px; height: 30px; flex: 0 0 auto; padding: 0;
  border-radius: 50%; border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text); font-size: 1rem; line-height: 1; cursor: pointer;
  display: flex; align-items: center; justify-content: center; touch-action: manipulation;
}
.bn-btn:active { background: var(--accent); border-color: var(--accent); color: #17130f; }
/* Stejná plochá pole jako v anotačním panelu — žádná karta, jen rámeček. */
.bn-input {
  flex: 1; min-width: 0; width: 100%; height: 30px; box-sizing: border-box; padding: 0 4px;
  border-radius: 9px; border: 1px solid var(--border);
  background: var(--bg-elev2); color: var(--text);
  text-align: center; font-size: 0.86rem; font-family: inherit; line-height: 1;
  -moz-appearance: textfield; appearance: textfield;
}
.bn-input::-webkit-outer-spin-button,
.bn-input::-webkit-inner-spin-button { -webkit-appearance: none; margin: 0; }
.bn-val { flex: 0 0 auto; min-width: 24px; text-align: center; font-size: 0.86rem; color: var(--text); }
.bn-toggle {
  flex: 1; min-width: 0; height: 30px; padding: 0 6px; border-radius: 9px;
  border: 1px solid var(--border); background: var(--bg-elev2); color: var(--text);
  font-size: 0.76rem; font-family: inherit; line-height: 1; cursor: pointer;
  touch-action: manipulation;
}
.bn-toggle.on { border-color: var(--accent); color: var(--accent); }
/* Smazání číslování v celém souboru — ploché tlačítko s košem (ikona říká AKCI,
   ne „zavřít“). První klepnutí jen „nabije“ (výstražná barva), druhé maže. */
.bn-clear {
  flex: 1; min-width: 0; height: 30px; padding: 0 8px; border-radius: 9px;
  border: 1px solid rgba(224, 131, 111, 0.45); background: var(--bg-elev2);
  color: #e0836f; font-size: 0.76rem; font-family: inherit; line-height: 1;
  cursor: pointer; touch-action: manipulation;
  display: flex; align-items: center; justify-content: center; gap: 5px;
}
.bn-clear svg { display: block; flex: 0 0 auto; }
.bn-clear span { white-space: nowrap; }
/* Samostatný řádek pro „Smazat číslování této stránky“ — přes celou šířku
   panelu, aby text nebyl namačkaný vedle „Smazat všechny“ (Jan, listopad 2026). */
.bn-clear-wide { width: 100%; height: 32px; font-size: 0.8rem; }
.bn-clear.armed { background: #e0836f; border-color: #e0836f; color: #17130f; }
.bn-hint { font-size: 0.66rem; color: var(--text-dim); line-height: 1.3; }
/* Dočíslování CELÉ STRÁNKY — ploché tlačítko přes celou šířku panelu (v hlavičce
   už místo není: název + ✕ + dočíslování systému + lupa + výběr + úchyt). */
.bn-page {
  flex: 0 0 auto; width: 100%; box-sizing: border-box; height: 30px;
  padding: 0 8px; border-radius: 9px;
  border: 1px solid var(--border); background: var(--bg-elev2); color: var(--text);
  font-size: 0.74rem; font-family: inherit; line-height: 1;
  display: flex; align-items: center; justify-content: center; gap: 6px;
  cursor: pointer; touch-action: manipulation;
}
.bn-page svg { display: block; flex: 0 0 auto; }
.bn-page span { white-space: nowrap; }
.bn-page:active, .bn-page.on { background: var(--accent); border-color: var(--accent); color: #17130f; }
/* VKLÁDAT — plochý přepínač přes celou šířku panelu, 34 px (dotyk). Zapnutý
   stav je plný akcent, ne jen obrys: z tabletu musí být na první pohled vidět,
   jestli dotyk do not vloží číslo nebo ne. */
.bn-insert {
  flex: 1 1 auto; width: 100%; box-sizing: border-box; height: 34px;
  padding: 0 8px; border-radius: 9px;
  border: 1px solid var(--border); background: var(--bg-elev2); color: var(--text-dim);
  font-size: 0.8rem; font-family: inherit; font-weight: 700; line-height: 1;
  display: flex; align-items: center; justify-content: center; gap: 6px;
  cursor: pointer; touch-action: manipulation;
}
.bn-insert svg { display: block; flex: 0 0 auto; }
.bn-insert span { white-space: nowrap; }
.bn-insert.on { background: var(--accent); border-color: var(--accent); color: #17130f; }
/* „Jdi“ vedle pole Takt — obdélníkové, ne kruh (je to akce s textem). */
.bn-go-btn { width: auto; min-width: 38px; padding: 0 10px; border-radius: 9px; font-size: 0.78rem; }
/* Diagnostika posledního klepnutí — drobné, ale čitelné (z tabletu se fotí). */
.bn-diag { font-size: 0.62rem; color: var(--text-dim); line-height: 1.3;
  border-top: 1px solid var(--border); padding-top: 4px; word-break: break-word; }

/* Pásmo úprav vybrané textové/dynamické anotace — POD horní lištou.
   DVA ŘÁDKY: hlavní (vždy: typ, ✏️, velikost ±, ▢, ✓, 🗑) a řádek rámu (čipy).
   Naměřeno před opravou na tabletu 800 px: jediný řádek měl obsah 903 px do
   764 px a koš skončil na x=887..921, tedy mimo lištu I mimo displej.
   Řádky se navíc samy zalamují (`flex-wrap`), takže se lišta vejde i na mobil
   a při zvětšeném systémovém písmu. */
.edit-bar {
  position: fixed; left: 50%; top: calc(var(--topbar-h, 96px) + 8px); transform: translateX(-50%);
  display: flex; flex-direction: column; align-items: stretch; gap: 6px;
  background: var(--bg-elev); border: 2px solid var(--accent); border-radius: 24px;
  padding: 8px 12px; box-shadow: 0 4px 18px rgba(0,0,0,0.6);
  z-index: 27; max-width: 96vw; box-sizing: border-box;
}
.eb-row {
  display: flex; align-items: center; flex-wrap: wrap; gap: 8px;
  justify-content: center;
  /* `width: max-content` je TU PODSTATNÉ: bez něj si `position: fixed` lišta
     vzala šířku podle PRVNÍHO řádku (naměřeno: lišta 400 px, protože hlavní
     řádek měřil 369 px) a řádek rámu s čipy (439 px) se pak zbytečně lámal
     do dvou řádků. S `max-content` na řádcích určí šířku lišty ten NEJŠIRŠÍ
     řádek a `max-width: 100%` zajistí zalamování teprve tehdy, když se řádek
     do lišty (do 96vw) opravdu nevejde. */
  width: max-content; max-width: 100%;
}
.eb-row-frame { row-gap: 6px; }
.eb-type { font-weight: 600; font-size: 0.85rem; color: var(--accent); }
/* Nápověda v liště úprav pro zvýraznění (nemá velikost ani text) */
.eb-hint { font-size: 0.8rem; color: var(--text-dim, #a99f90); }
.eb-size { font-size: 0.8rem; color: var(--text-dim); }
.eb-val { font-size: 0.9rem; font-weight: 600; min-width: 20px; text-align: center; }
.eb-btn {
  width: 34px; height: 34px; flex: 0 0 auto; padding: 0;
  border-radius: 50%; border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text); font-size: 1rem; cursor: pointer;
  display: flex; align-items: center; justify-content: center; touch-action: manipulation;
}
.eb-btn.done { background: var(--accent); border-color: var(--accent); color: #17130f; font-weight: 700; }
/* Zapnutý přepínač v pásu úprav (rámeček textu) — stejné pravidlo jako u
   anotačních tlačítek: stav je vidět i bez otevřeného panelu. */
.eb-btn.on { border-color: var(--accent); color: var(--accent); }
/* Čipy pro šířku/styl rámu v pásu úprav — menší než hlavní kruhová tlačítka,
   aby se lišta na tabletu vešla (viz breakpoint v pwa-pdf-viewer). */
.eb-chip {
  padding: 5px 10px; border-radius: 12px; flex: 0 0 auto;
  border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text); font-size: 0.75rem; font-weight: 600;
  cursor: pointer; touch-action: manipulation;
}
.eb-chip.on { border-color: var(--accent); color: var(--accent); }

/* Sběr bodů zobáčku — hint lišta */
.wedge-overlay {
  position: fixed; left: 50%; bottom: calc(14px + var(--sab)); transform: translateX(-50%);
  z-index: 30;
}
.wedge-hint {
  background: var(--bg-elev); border: 1px solid var(--border); border-radius: 24px;
  padding: 10px 18px; font-size: 0.95rem; color: var(--text); font-weight: 600;
  box-shadow: 0 4px 18px rgba(0,0,0,0.6);
  display: flex; align-items: center; gap: 10px; white-space: nowrap;
}
.wedge-cancel { color: var(--accent); cursor: pointer; }

/* Text / dynamika — vstupní overlay */
.text-input-overlay {
  position: fixed; inset: 0; z-index: 40;
  display: flex; align-items: center; justify-content: center;
  background: rgba(0,0,0,0.45);
}
.text-input-card {
  display: flex; flex-direction: column; gap: 10px;
  background: var(--bg-elev); border: 1px solid var(--border); border-radius: 16px;
  padding: 16px; width: 86vw; max-width: 420px; box-shadow: 0 6px 24px rgba(0,0,0,0.6);
}
.ti-label { font-weight: 700; font-size: 0.95rem; }
.ti-input {
  width: 100%; background: var(--bg-elev2); border: 1px solid var(--border);
  border-radius: 10px; padding: 12px; color: var(--text); font-size: 1rem;
}
.ti-actions { display: flex; gap: 8px; justify-content: flex-end; }

/* Velikost textu před vložením — jednořádkový ovladač s živým náhledem „Aa“.
   Jan nedělá karty, ale tohle je uvnitř dialogu: plochý řádek, teplé tóny. */
.ti-size-row { display: flex; align-items: center; gap: 8px; }
.ti-size-label { font-size: 0.85rem; color: var(--text-dim); }
.ti-size-btn {
  width: 34px; height: 34px; flex: 0 0 auto; padding: 0;
  border-radius: 50%; border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text); font-size: 1.05rem; cursor: pointer;
  display: flex; align-items: center; justify-content: center; touch-action: manipulation;
}
.ti-size-val { min-width: 34px; text-align: center; font-size: 0.95rem; font-weight: 600; }
.ti-size-sample {
  flex: 1; min-width: 0; display: flex; align-items: center; justify-content: flex-end;
  height: 60px; overflow: hidden;
}
/* --- Okno VKLÁDÁNÍ NOTY: dva sloupce ---------------------------------------
   VLEVO dlaždice a nastavení (velikost, tečka, zrcadlení, linky), VPRAVO náhled
   přes celou pravou část okna. Náhled má ČÁRKOVANÝ rám a SVĚTLÉ písmo i border
   (Jan, Nov 2026) — nota se sice vkládá inkoustem, ale v náhledu jde o tvar,
   a inkoust na tmavém okně není vidět. Okno je širší než ostatní dialogy. */
.text-input-card.ti-card-note {
  width: 94vw; max-width: 760px; max-height: 92dvh; overflow-y: auto;
}
.ti-note-body {
  display: grid; grid-template-columns: minmax(0, 300px) 1fr;
  gap: 14px; align-items: stretch;
}
.ti-note-left { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
.ti-note-prev {
  display: flex; align-items: center; justify-content: center;
  min-height: 170px; padding: 12px;
  border: 2px dashed rgba(231, 226, 220, 0.38); border-radius: 14px;
}
/* Náhled v tomto okně nemá papírové podloží — rám dělá čárkovaný box a nota
   je světlá stejně jako jeho okraj. */
.ti-note-prev .nota-nahled {
  background: none; border-radius: 0; padding: 0; box-sizing: border-box;
  max-width: 100%; max-height: 100%;
}
.ti-note-prev .nota-nahled text, .ti-note-prev .nota-nahled circle {
  fill: var(--text); stroke: var(--text);
}
.ti-note-prev .nota-nahled line { stroke: var(--text); }
@media (max-width: 620px) {
  .ti-note-body { grid-template-columns: 1fr; }
  .ti-note-prev { min-height: 130px; }
}
/* Náhled velikosti: ukazuje SKUTEČNOU hodnotu font-size, jakou text dostane.
   Řádek má pevnou výšku, aby náhled velkých velikostí neroztlačil dialog;
   velké velikosti se proto zmenšují transformem (poměr zůstává, jen se vejde). */
.ti-size-aa { line-height: 1; color: var(--text); transform-origin: right center; }
/* Náhled noty: překlápí se (scale −1) i zmenšuje kolem SVÉHO STŘEDU — u pravého
   okraje by zrcadlení uteklo mimo náhled. */
/* Náhled noty je SVG se skutečnou geometrií (glyf + tečka + pomocné linky) —
   výšku dodává :style, šířku dopočítá poměr stran z viewBoxu. */
.nota-nahled {
  display: block; width: auto; max-width: 180px;
  /* Náhled kreslí notu barvou INKOUSTU (černá) — na tmavém okně by nebyla vidět.
     Papírové podloží je proto součást náhledu: ukazuje, jak nota vypadá v notách. */
  background: #f7f3e6; border-radius: 8px; padding: 4px 8px; box-sizing: content-box;
}
/* Barva textu a rámeček — plochý řádek, stejná paleta jako pero (Jan, Oct 2026) */
.ti-row { display: flex; align-items: center; gap: 8px; }
/* Řádek se třemi segmentovými volbami (umístění pomocných linek): všechny tři
   na JEDNOM řádku a stejně široké, aby to vypadalo jako jedna volba
   (Jan, Nov 2026). */
.ti-row-seg { gap: 6px; }
.ti-row-seg .ti-toggle { flex: 1 1 0; min-width: 0; padding: 7px 4px; text-align: center; }
.ti-colors { display: flex; flex-wrap: wrap; gap: 8px; }
.ti-color {
  width: 28px; height: 28px; flex: 0 0 auto; padding: 0;
  border-radius: 50%; box-sizing: border-box;
  border: 2px solid var(--border); cursor: pointer;
}
.ti-color.on { border-color: var(--accent); }
.ti-toggle {
  padding: 7px 14px; border-radius: 18px;
  border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text); font-size: 0.85rem; font-weight: 600;
  cursor: pointer; touch-action: manipulation;
}
.ti-toggle.on { border-color: var(--accent); color: var(--accent); }
/* Volba šířky a stylu rámečku textu — malé ploché čipy (Jan: žádné karty).
   Tvar připomíná volenou vlastnost: čip je obdélník, ne kruh jako u barev. */
.ti-chip {
  padding: 6px 12px; border-radius: 14px;
  border: 1px solid var(--border); background: var(--bg-elev2);
  color: var(--text); font-size: 0.82rem; font-weight: 600;
  cursor: pointer; touch-action: manipulation;
}
.ti-chip.on { border-color: var(--accent); color: var(--accent); }
/* Skryté <text> pro měření skutečné šířky textu (viz textMetrics). Nesmí být
   vidět ani chytat dotyk — slouží jen prohlížeči k měření. */
.text-measure { visibility: hidden; pointer-events: none; }

/* Nabídka dynamik — dlaždice s hotovými glyfy z fontu NotyDyn.
   Uživatel tak vidí přesně to, co se vloží, a nemusí znát SMuFL kódy.
   Bez hoveru/focusu (Jan: mobilní PWA) — jediný feedback je :active. */
.dyn-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(56px, 1fr));
  gap: 6px;
}
.dyn-btn {
  display: flex; align-items: center; justify-content: center;
  font-family: 'NotyDyn', serif;
  font-size: 26px; line-height: 1;
  min-height: 46px; padding: 4px;
  background: var(--bg-elev2); border: 1px solid var(--border);
  border-radius: 10px; color: var(--text);
}
.dyn-btn.on { border-color: var(--accent); background: var(--bg-elev); }
.ti-warn { font-size: 0.8rem; color: var(--danger); }
.ti-note { font-size: 0.8rem; color: var(--text-dim); }
/* Obal glyfu noty v dlaždici: posouvá se tak, aby byl otisk vycentrovaný (viz
   noteTileNudge). `display: block` drží dlaždici v řádku gridu, `line-height: 1`
   stejnou výšku jako měření. */
.nota-glyf { display: block; line-height: 1; }
/* Stejné ztluštění nožičky jako na stránce (SVG `stroke` + `paint-order`) — dlaždice
   i mini náhled musí ukazovat přesně to, co se vloží. Hodnota v em drží s velikostí. */
.nota-glyf, .nota-nahled, .ap-tool[title^='Vkládání not'] .dyn-ico {
  -webkit-text-stroke: 0.025em currentColor;
}
/* Sekce nabídky značek (Posuvky / Ozdoby / Drobnosti) — dlaždice zůstávají stejné */
.mark-sec { display: flex; flex-direction: column; gap: 4px; }
.mark-sec-label {
  font-size: 0.75rem; letter-spacing: 0.04em; text-transform: uppercase;
  color: var(--text-dim);
}

/* Loading overlay při prvním načtení / přechodu mezi skladbami */
.viewer-loading {
  position: absolute; inset: 0;
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 14px;
  background: var(--bg);
  z-index: 30;
}
.viewer-loading .spinner {
  width: 40px; height: 40px; border-radius: 50%;
  border: 3px solid var(--bg-elev2); border-top-color: var(--accent);
  animation: spin 0.9s linear infinite;
}
/* Live preview bodů zobáčku — kroužky nesmí blokovat klikání na plátno */
.wedge-preview { pointer-events: none; }
/* Kolečko gumy — ploché, nesmí blokovat klikání; zviditelní rozsah gumy na plátně */
.eraser-cursor {
  pointer-events: none;
  fill: rgba(255,255,255,0.18);
  stroke: var(--accent, #d8a657);
  stroke-width: 1.5;
  stroke-dasharray: 4 3;
}
@keyframes spin { to { transform: rotate(360deg); } }
.loading-text { color: var(--text-dim); font-size: 0.95rem; }
/* RÁMEČEK VŠECH OKEN jako u pásu úprav (nástroj Ruka): 2 px akcent + tmavé
   pozadí (Jan, Nov 2026: „rámeček, který má okno nástroje ruka při označení
   nějakého prvku, implementujeme na všechna okna. Vypadá to hezky.“).
   Vlastní poloměr zaoblení si každé okno nechává — mění se jen rámeček. */
.annot-panel, .barnum-panel, .zoom-panel, .jump-panel,
.text-input-card, .page-go {
  border: 2px solid var(--accent);
}

/* ===== ANIMOVANÝ REŽIM OVLÁDÁNÍ (nabídka tahem z tlačítka ✏️) =====
   Ploché teplé tóny. Animace přes @keyframes — globální `transition: none`
   v style.css přechody vypíná, animace tím ale neprocházejí. */
.tb-btn.gm-armed { touch-action: none; }
.gm-root {
  position: fixed; inset: 0; z-index: 60; pointer-events: none;
  touch-action: none;
}
.gm-col {
  position: fixed; width: 58px; padding: 5px;
  display: flex; flex-direction: column; gap: 4px; align-items: center;
  background: rgba(38, 34, 32, 0.94);
  border: 1px solid var(--accent-dim);
  border-radius: 32px;
  box-shadow: 0 6px 24px rgba(0,0,0,0.55);
  z-index: 2;
  transform-origin: 50% 0;
  animation: gmColIn 0.14s cubic-bezier(0.2, 0.8, 0.2, 1) both;
}
@keyframes gmColIn {
  from { opacity: 0; transform: scaleY(0.72); }
  to   { opacity: 1; transform: scaleY(1); }
}
/* Puntík prstu ve sloupci pod tlačítkem + spojka k vybranému kolečku.
   Ploché, teplé, žádný glow — jen aby bylo vidět, že výběr patří prstu. */
.gm-track {
  position: fixed; inset: 0; width: 100%; height: 100%;
  pointer-events: none; z-index: 1;
}
.gm-track-band {
  fill: rgba(231, 226, 220, 0.035);
  stroke: rgba(201, 168, 124, 0.30);
  stroke-width: 1;
}
.gm-track-link {
  stroke: rgba(201, 168, 124, 0.8);
  stroke-width: 2;
  stroke-linecap: round;
}
.gm-track-dot {
  fill: var(--accent);
  stroke: #17130f;
  stroke-width: 2.5;
}
.gm-catch { position: fixed; left: 0; right: 0; top: 60px; bottom: 0; z-index: 1; pointer-events: auto; }

/* HLÁŠKA „VYBER MÍSTO“ — výrazný pruh u spodní hrany + lehké ztmavení not,
   ať je hláška nepřehlédnutelná. Dotyk prochází na noty (pointer-events: none),
   protože právě klepnutí do not hlášku splní. */
.place-hint-wrap {
  position: fixed; inset: 0; z-index: 58; pointer-events: none;
}
.place-hint-scrim {
  position: absolute; inset: 0;
  background: rgba(10, 8, 7, 0.34);
}
.place-hint {
  position: absolute;
  /* UPROSTŘED obrazovky — dole na velkém tabletu hlášku nikdo neviděl
     (Jan, listopad 2026). Stejné místo jako koláč voleb, takže oko zůstává. */
  left: 0; right: 0;
  margin: 0 auto;
  width: fit-content;
  top: 50%;
  transform: translateY(-50%);
  max-width: 92vw;
  box-sizing: border-box;
  padding: 18px 24px;
  background: var(--accent);
  border: 3px solid #e2c69c;
  border-radius: 16px;
  color: #1c1410;
  font-size: 19px;
  font-weight: 700;
  line-height: 1.25;
  text-align: center;
  box-shadow: 0 14px 36px rgba(0, 0, 0, 0.5);
  pointer-events: none;
}

.gm-item {
  pointer-events: auto;
  width: 46px; height: 46px; padding: 0; margin: 0;
  background: transparent; border: none; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  animation: gmIn 0.14s cubic-bezier(0.2, 0.7, 0.3, 1) both;
  animation-delay: calc(var(--i) * 12ms);
  opacity: 0.92;
}
.gm-circle {
  width: 44px; height: 44px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  border: 1px solid var(--border);
  background: var(--bg-elev2);
  color: var(--text);
  font-size: 1.05rem; line-height: 1;
}
.gm-item.active .gm-circle {
  border-color: var(--accent);
  background: var(--bg-elev);
  color: var(--accent);
  transform: scale(1.12);
}
/* Vybraný nástroj zůstává BAREVNÝ i při otevřeném podmenu, aby bylo vidět,
   z čeho podmenu vychází; ostatní se ztlumí. */
.gm-item.active .gm-circle.sel {
  background: var(--accent); border-color: var(--accent); color: #17130f;
}
.gm-item.dim { opacity: 0.4; }
.gm-item.dim .gm-circle.sel { opacity: 1; }
.gm-ico { font-size: 1.1rem; }
.gm-ico.x { color: var(--danger); font-weight: 700; }
.gm-ico.t { font-weight: 700; font-family: Georgia, 'Times New Roman', serif; }
.gm-glyph-svg { width: 30px; height: 30px; display: block; fill: currentColor; pointer-events: none; }
.gm-glyph-svg text { fill: inherit; }

/* DUCH TLAČÍTKA ✏️ — letí z hlavní lišty k levému okraji, kde se rozbalí
   svislá lišta (aby se pod tlačítkem neobjevila pod prstem). */
.gm-ghost {
  position: fixed; width: 46px; height: 46px; margin: -23px 0 0 -23px;
  border-radius: 50%; background: var(--accent); color: #17130f;
  display: flex; align-items: center; justify-content: center;
  font-size: 1.15rem; pointer-events: none; z-index: 46;
  animation: gmGhostFly 0.22s cubic-bezier(0.2, 0.8, 0.2, 1) both;
}
@keyframes gmGhostFly {
  from { transform: translate(var(--gx), var(--gy)) scale(1); opacity: 0.95; }
  60%  { opacity: 0.9; }
  to   { transform: translate(0, 0) scale(0.55); opacity: 0; }
}

/* ===== KRUHOVÝ VÝBĚR VOLEB (koláč uprostřed stránky) ===== */
.pie-svg {
  position: fixed; inset: 0; width: 100%; height: 100%;
  z-index: 55; touch-action: none;
  animation: pieIn 0.2s cubic-bezier(0.2, 0.8, 0.2, 1) both;
}
.pie-scrim { fill: rgba(12, 10, 9, 0.45); }
.pie-sec { fill: rgba(38, 34, 32, 0.95); stroke: rgba(255,255,255,0.10); stroke-width: 1; }
/* Vybraná výseč (aktuální hodnota parametru) je označená pořád, ne jen pod
   prstem — Jan: „uvnitř koláče vždy bude vybrána možnost ... a ta bude
   i vyznačená pomocí výseče“. Označení je BÍLÝ obrys (ne tělová/akcent) —
   u barevných výsečí je barva celá plocha, takže výběr musí držet obrys. */
/* Vybraná výseč má PLNÝ podklad (ne průsvitný) — přes noty pod koláčem
   prosvítalo a působilo to jako „děravé“ (Jan, prosinec 2026). */
.pie-sec.on { fill: #4a423b; stroke: #ffffff; stroke-width: 3; }
.pie-sec.off { opacity: 0.35; }
/* Barevná výseč: barva je CELÁ plocha (inline fill), takže obrys drží výběr. */
.pie-sec.col { stroke: rgba(0, 0, 0, 0.35); stroke-width: 1.5; }
.pie-sec.col.on { stroke: #ffffff; stroke-width: 4; }
/* Hover se ZÁMĚRNĚ nekreslí (Jan, listopad 2026): dělal dojem, že jsou
   vybrané DVĚ hodnoty — vybraná (tělová) a ta pod prstem (bílý obrys).
   Stav se mění až volbou. */
.pie-style-prev { pointer-events: none; }
.pie-style-prev circle { fill: none; stroke: var(--text); stroke-linecap: round; }
.pie-title {
  fill: var(--text); font-size: 13px; font-weight: 700; letter-spacing: 0.06em;
  text-transform: uppercase; pointer-events: none;
  paint-order: stroke; stroke: rgba(10, 9, 8, 0.85); stroke-width: 4px;
  stroke-linejoin: round;
}
.pie-ico { fill: var(--text); pointer-events: none; }
.pie-ico.txt { font-weight: 700; }
/* Vybraná výseč má jen lehké prosvětlení podkladu — text zůstává světlý
   (dřív byl na béžové tmavý; béžová = „tělová“ výběru nepatří). */
.pie-ico.txt.on { fill: var(--text); }
/* Spojka rodič → vedlejší koláč. Tenká a tlumená — má jen ukázat, co k čemu
   patří, ne konkurovat koláčům. */
.pie-link { stroke: rgba(231, 226, 220, 0.75); stroke-width: 3; stroke-linecap: round; }
.pie-glyph { fill: var(--text); pointer-events: none; }
.pie-dot { stroke: rgba(255,255,255,0.4); stroke-width: 1; pointer-events: none; }
.pie-dot-sel { fill: none; stroke: var(--accent); stroke-width: 2.5; pointer-events: none; }
/* Střed samostatného koláče = vybraná hodnota parametru (není to tlačítko). */
.pie-hub { pointer-events: none; }
.pie-hub-bg { fill: rgba(26, 23, 21, 0.98); stroke: rgba(231, 226, 220, 0.9); stroke-width: 2; }
.pie-hub-txt { fill: var(--text); font-size: 20px; font-weight: 700; }
/* Popisek parametru musí být ČITELNÝ (Jan, listopad 2026: „Rámeček skoro není
   vidět“) — plná barva textu, tučně, s tmavým obrysem, aby nesplynul se scrim
   ani s notami pod ním. */
.pie-label {
  fill: var(--text); font-size: 13px; font-weight: 700; letter-spacing: 0.06em;
  text-transform: uppercase; pointer-events: none;
  paint-order: stroke; stroke: rgba(10, 9, 8, 0.9); stroke-width: 4px;
  stroke-linejoin: round;
}
/* Vedlejší parametr je podřízený — menší popisek, ale pořád čitelný. */
.pie-label.minor { font-size: 11.5px; fill: var(--text-dim); }
/* Uprostřed velké tlačítko s fajfkou — zavírá palety. */
.pie-hub-g { cursor: pointer; }
/* Potvrzovací tlačítko uprostřed = TERČ (Jan, listopad 2026): vnější tlumený
   prstenec obtáhne střed mezi koláči, uvnitř menší tmavý kruh s bílou fajfkou.
   Béžová plná plocha neladila se zbytkem rozhraní (byla to jediná velká
   tělová plocha a stejný akcent jsme vyhodili i z označení výběru). */
.pie-check-bg { fill: none; stroke: rgba(231, 226, 220, 0.35); stroke-width: 1.5; }
.pie-check-in { fill: #17130f; stroke: #e7e2dc; stroke-width: 2; }
/* Žádný hover ani tady — stav se mění až potvrzením (Jan, listopad 2026). */
.pie-check { fill: none; stroke: #e7e2dc; stroke-linecap: round; stroke-linejoin: round; }

/* Univerzální zavírací křížek — UPROSTŘED dole, mezi šipkami listování
   (vpravo dole se překrýval s tlačítkem „Další stránka“, Jan listopad 2026).
   Plochý tmavý kruh s bílým obrysem (stejná řeč jako terč uprostřed koláčů),
   žádný hover; stav se ukáže jen při stisku. */
.overlay-close {
  position: fixed; left: 50%; transform: translateX(-50%);
  bottom: calc(56px + var(--sab, env(safe-area-inset-bottom, 0px)));
  z-index: 70;
  width: 46px; height: 46px; padding: 0; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  background: #17130f; color: #e7e2dc;
  border: 2px solid rgba(231, 226, 220, 0.85);
  font-size: 18px; font-weight: 700; line-height: 1;
  box-shadow: none;
  touch-action: manipulation; -webkit-tap-highlight-color: transparent;
}
.overlay-close:active { background: #221d19; }
@keyframes pieIn {
  from { opacity: 0; transform: scale(0.9); }
  to   { opacity: 1; transform: scale(1); }
}
@keyframes pieSecIn { from { opacity: 0; } to { opacity: 1; } }
.pie-svg.closing { animation: pieOut 0.16s ease-in both; }
@keyframes pieOut {
  from { opacity: 1; transform: scale(1); }
  to   { opacity: 0; transform: scale(0.92); }
}

@keyframes pieIn {
  from { opacity: 0; transform: scale(0.86); }
  to   { opacity: 1; transform: scale(1); }
}
@keyframes pieSecIn { from { opacity: 0; } to { opacity: 1; } }
.pie-svg.closing { animation: pieOut 0.18s ease-in both; }
@keyframes pieOut {
  from { opacity: 1; transform: scale(1); }
  to   { opacity: 0; transform: scale(0.9); }
}

/* Zobrazení: zleva doprava + fade in. Zmizení: zprava doleva + fade out
   (od nejspodnějšího tlačítka, aby nabídka „zajela“ zpátky pod tlačítko). */
@keyframes gmIn {
  from { opacity: 0; transform: translateX(-16px) scale(0.86); }
  to   { opacity: 1; transform: translateX(0) scale(1); }
}
@keyframes gmOut {
  from { opacity: 1; transform: translateX(0) scale(1); }
  to   { opacity: 0; transform: translateX(-16px) scale(0.86); }
}
.gm-root.closing .gm-item {
  animation: gmOut 0.16s ease-in both;
  animation-delay: calc((var(--n) - 1 - var(--i)) * 14ms);
}
</style>
