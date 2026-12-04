/*
 * Haushaltsplan-Karten für Home Assistant.
 *
 * Drei Karten in einer Datei:
 *
 *   haushaltsplan-heute-card    Eintragen für heute, große Tasten.
 *   haushaltsplan-woche-card    Woche im Überblick: Aufgaben als Zeilen,
 *                               Tage als Spalten. Wächst mit der Zahl der
 *                               Aufgaben nach unten statt nach rechts.
 *   haushaltsplan-card          Monatsplan im Papierlook wie der Zettel
 *                               an der Wand. Für großen Bildschirm.
 *
 * Einbinden: Datei nach /config/www/haushaltsplan-card.js kopieren,
 * dann unter Einstellungen -> Dashboards -> Ressourcen als
 * "/local/haushaltsplan-card.js" vom Typ "JavaScript-Modul" eintragen.
 */

// Tintenfarben in der Reihenfolge der Personen. Reicht für sechs Leute,
// danach wird von vorne begonnen.
//
// Die Farben sind keine Einzelauswahl, sondern ein Satz: Im Farbraum
// CIELCh haben alle sechs dieselbe Helligkeit (L* 38) und dieselbe
// Buntheit (C* 26), nur der Farbton wechselt. Dadurch wirken sie
// zusammengehörig statt zusammengewürfelt, und keine sticht gegenüber
// den anderen hervor.
//
// Die Farbtöne liegen gleichmäßig verteilt, mit einem ausgesparten
// Bereich beim Grün - dort würde die Tinte auf den grünen Spalten
// optisch untergehen. Alle erreichen auf jedem Untergrund der Karten
// mindestens 4,5:1 (WCAG AA), und der kleinste Abstand zwischen zwei
// Farben beträgt 19,9 - deutlich über der Grenze, ab der zwei Töne
// verwechselbar werden.
const FARBEN = [
  "#82494c", // Ziegelrot
  "#1b6081", // Stahlblau
  "#755234", // Bronze
  "#60537c", // Pflaume
  "#036560", // Petrol
  "#595d31", // Oliv
];

const farbeVon = (i) => FARBEN[((i % FARBEN.length) + FARBEN.length) % FARBEN.length];

const WOCHENTAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];

/* ------------------------------------------------------------------ *
 * Gemeinsame Grundlage aller drei Karten
 * ------------------------------------------------------------------ */

class HaushaltsplanBasis extends HTMLElement {
  setConfig(config) {
    this._config = { ...this._standardConfig(), ...config };
  }

  _standardConfig() {
    return {};
  }

  set hass(hass) {
    this._hass = hass;
    const eid = this._entity();
    const st = eid ? hass.states[eid] : undefined;
    if (!st) {
      this._zeichneFehler(
        eid
          ? `Entität ${eid} nicht gefunden.`
          : "Kein Haushaltsplan-Sensor gefunden. Ist die Integration eingerichtet?"
      );
      return;
    }
    // Nur neu zeichnen, wenn sich wirklich etwas geändert hat - sonst
    // springt ein offenes Menü bei jedem Zustandsupdate weg.
    const stempel = [
      st.last_updated,
      st.state,
      this._zusatzStempel(),
      ...this._punkteStaende(st).map((p) => p.wert),
    ].join("|");
    if (stempel === this._stempel && !this._neuZeichnenErzwingen) return;
    this._stempel = stempel;
    this._neuZeichnenErzwingen = false;
    this._zeichne(st);
  }

  // Von Karten überschrieben, die eigenen Zustand haben (z.B. Woche)
  _zusatzStempel() {
    return "";
  }

  _entity() {
    if (this._config && this._config.entity) return this._config.entity;
    if (!this._hass) return null;
    return Object.keys(this._hass.states).find(
      (id) =>
        id.startsWith("sensor.") &&
        this._hass.states[id].attributes.eintraege_pro_tag !== undefined
    );
  }

  static _findeSensor(hass) {
    return Object.keys(hass.states).find(
      (id) =>
        id.startsWith("sensor.") &&
        hass.states[id].attributes.eintraege_pro_tag !== undefined
    );
  }

  _zeichneFehler(text) {
    this.innerHTML = `<ha-card><div style="padding:16px">${this._esc(
      text
    )}</div></ha-card>`;
  }

  // Punktestände beider Personen, aus den Punkte-Sensoren gelesen
  _punkteStaende(st) {
    const personen = (st && st.attributes.personen) || [];
    if (!this._hass) return [];
    return personen.map((p, i) => {
      const id = Object.keys(this._hass.states).find((e) => {
        const at = this._hass.states[e].attributes;
        return (
          e.startsWith("sensor.") &&
          at.uebertrag !== undefined &&
          at.person === p.name
        );
      });
      return {
        person: p,
        farbe: farbeVon(i),
        wert: id ? this._hass.states[id].state : "?",
      };
    });
  }

  _staendeHtml(st) {
    return this._punkteStaende(st)
      .map(
        (s) =>
          `<span class="stand"><i style="background:${s.farbe}"></i>${this._esc(
            s.person.initial
          )}: ${this._esc(this._zahl(s.wert))}</span>`
      )
      .join("");
  }

  // "5.5" -> "5,5", "-1.5" -> "-1,5"
  _zahl(wert) {
    const z = Number(wert);
    if (Number.isNaN(z)) return String(wert);
    return String(z).replace(".", ",");
  }

  _esc(s) {
    return String(s).replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        }[c])
    );
  }

  _ruf(dienst, daten) {
    this._neuZeichnenErzwingen = true;
    this._hass.callService("haushaltsplan", dienst, daten);
  }

  _iso(datum) {
    const j = datum.getFullYear();
    const m = String(datum.getMonth() + 1).padStart(2, "0");
    const t = String(datum.getDate()).padStart(2, "0");
    return `${j}-${m}-${t}`;
  }

  _heute() {
    const d = new Date();
    d.setHours(0, 0, 0, 0);
    return d;
  }

  /* ----------------------------------------------- gemeinsames Menü */

  _menuAufbauen(inhaltHtml, zielElement) {
    const menu = this.querySelector(".menu");
    if (!menu) return null;
    menu.innerHTML = inhaltHtml;
    const karte = this.querySelector("ha-card").getBoundingClientRect();
    const ziel = zielElement.getBoundingClientRect();
    menu.hidden = false;
    const breite = menu.offsetWidth || 180;
    const hoehe = menu.offsetHeight || 120;
    let links = ziel.left - karte.left + ziel.width / 2 - breite / 2;
    links = Math.max(6, Math.min(links, karte.width - breite - 6));
    let oben = ziel.bottom - karte.top + 6;
    if (oben + hoehe > karte.height - 6) {
      oben = Math.max(6, ziel.top - karte.top - hoehe - 6);
    }
    menu.style.left = `${links}px`;
    menu.style.top = `${oben}px`;
    return menu;
  }

  _menuSchliessen() {
    const menu = this.querySelector(".menu");
    if (menu) menu.hidden = true;
  }

  // Menü zu einem Feld: je Person eintragen oder einen Eintrag dieser Person
  // entfernen. "vorwahl" ist das Kürzel, auf das getippt wurde. Genau diese
  // Person steht dann mit ihrem Entfernen-Knopf ganz oben - wer auf "K" tippt,
  // entfernt also K und nicht den zufällig jüngsten Eintrag.
  _feldMenu(zielElement, aufgabeKey, datumIso, st, vorwahl) {
    const personen = st.attributes.personen || [];
    const aufgabe = (st.attributes.aufgaben || []).find(
      (a) => a.key === aufgabeKey
    );
    const name = aufgabe ? aufgabe.name : aufgabeKey;
    const [, mon, tag] = datumIso.split("-");

    const marken =
      ((st.attributes.eintraege_pro_tag || {})[datumIso.slice(-2)] || {})[
        aufgabeKey
      ] || [];
    const anzahl = (p) => marken.filter((k) => k === p.initial).length;

    const eintragen = (p, i) =>
      `<button data-person="${this._esc(p.name)}" style="border-color:${farbeVon(
        i
      )};color:${farbeVon(i)}">${this._esc(p.name)} eintragen</button>`;
    const entfernen = (p, i) =>
      `<button class="weg" data-entfernen="${this._esc(
        p.name
      )}" style="border-color:${farbeVon(i)};color:${farbeVon(i)}">${this._esc(
        p.name
      )}: einen entfernen${anzahl(p) > 1 ? ` (${anzahl(p)} da)` : ""}</button>`;

    const vorne = vorwahl
      ? personen.findIndex((p) => p.initial === vorwahl && anzahl(p) > 0)
      : -1;

    const html =
      `<div class="menu-titel">${this._esc(name)} · ${tag}.${mon}.</div>` +
      (vorne >= 0 ? entfernen(personen[vorne], vorne) : "") +
      personen.map(eintragen).join("") +
      personen
        .map((p, i) => (i !== vorne && anzahl(p) > 0 ? entfernen(p, i) : ""))
        .join("");

    const menu = this._menuAufbauen(html, zielElement);
    if (!menu) return;
    menu.querySelectorAll("button").forEach((b) =>
      b.addEventListener("click", (ev) => {
        ev.stopPropagation();
        if (b.dataset.entfernen) {
          this._ruf("entfernen", {
            person: b.dataset.entfernen,
            aufgabe: aufgabeKey,
            datum: datumIso,
          });
        } else {
          this._ruf("eintragen", {
            person: b.dataset.person,
            aufgabe: aufgabeKey,
            datum: datumIso,
          });
        }
        this._menuSchliessen();
      })
    );
  }

  _menuVerdrahten() {
    const menu = this.querySelector(".menu");
    if (menu) menu.addEventListener("click", (ev) => ev.stopPropagation());
    this.addEventListener("click", () => this._menuSchliessen());
  }

  // Mehrfacheinträge zusammenfassen: aus K,K,K,J wird K×3 und J×1.
  // Sonst quillt eine Zelle über, sobald jemand öfter am Tag dasselbe
  // macht - fünfmal Kaffee passt nicht als "KKKKK" in 32 Pixel.
  _gruppiereMarken(marken, personen) {
    const reihenfolge = [];
    const zaehler = new Map();
    for (const kuerzel of marken) {
      if (!zaehler.has(kuerzel)) {
        zaehler.set(kuerzel, 0);
        reihenfolge.push(kuerzel);
      }
      zaehler.set(kuerzel, zaehler.get(kuerzel) + 1);
    }
    return reihenfolge.map((initial) => {
      const index = personen.findIndex((p) => p.initial === initial);
      return {
        initial,
        anzahl: zaehler.get(initial),
        farbe: farbeVon(index < 0 ? 0 : index),
      };
    });
  }

  // Kürzel mit Anzahl als HTML. Die Anzahl steht klein hinter dem
  // Buchstaben, ähnlich einer Hochzahl.
  _markenHtml(gruppen) {
    return gruppen
      .map(
        (g) =>
          `<b data-initial="${this._esc(g.initial)}" style="color:${g.farbe}">${this._esc(g.initial)}${
            g.anzahl > 1 ? `<i>${g.anzahl}</i>` : ""
          }</b>`
      )
      .join("");
  }

  // Der Schwamm vom Original-Zettel. Taucht auf jeder Karte auf, damit
  // die drei sichtbar zusammengehören.
  _schwamm() {
    return `<svg class="schwamm" viewBox="0 0 100 70" aria-hidden="true">
      <path d="M8 34C2 18 18 2 42 4c22 2 30-2 44 6 14 8 12 30 4 42-8 12-30 18-52 14C20 63 12 48 8 34z"
            fill="#7d9d80"/>
      <circle cx="34" cy="26" r="5" fill="#6b8a6e"/>
      <circle cx="58" cy="20" r="4" fill="#6b8a6e"/>
      <circle cx="70" cy="40" r="6" fill="#6b8a6e"/>
      <circle cx="44" cy="46" r="4" fill="#6b8a6e"/>
    </svg>`;
  }

  /* ----------------------------------------------- gemeinsames Styl */

  // Wichtig: Diese Karten benutzen kein Shadow DOM, ein <style>-Block
  // wirkt also auf die ganze Seite. Deshalb bekommt jede Regel den
  // Kartennamen vorangestellt - sonst überschreiben sich die drei Karten
  // gegenseitig und färben womöglich noch die Oberfläche von Home
  // Assistant ein. Aus demselben Grund steht hier kein ":host" - das
  // gäbe es nur innerhalb eines Shadow Roots.
  _grundStil(p) {
    return `
      /* Farben vom Papierplan: Salbeigrün, Tinte, cremefarbenes Blatt */
      ${p} {
        --papier: #fdfdf8;
        --gruen: #7d9d80;        /* Kopfzeilen, Plaketten: dunkle Schrift */
        --gruen-zelle: #c5d5c6;  /* Zellen: hell genug für farbige Kürzel */
        --gruen-hell: #eef3ec;
        --gruen-dunkel: #6b8a6e;
        --tinte: #24301f;
        --handschrift: "Segoe Script","Bradley Hand","Brush Script MT",cursive;
        display: block;
      }
      ${p} ha-card { position: relative; overflow: hidden; }
      ${p} .blatt { background: var(--papier); color: var(--tinte); }
      ${p} .kopfzeile {
        display: flex; align-items: center; gap: 8px;
        padding: 8px 10px 6px;
        border-bottom: 2px solid var(--tinte);
      }
      ${p} .titel {
        flex: 1; font-family: var(--handschrift);
        font-size: 26px; letter-spacing: .5px; line-height: 1.1;
        color: var(--tinte);
      }
      ${p} .schwamm { width: 42px; height: 30px; flex: none; }
      ${p} .staende {
        display: flex; gap: 4px 10px; font-size: 13px; font-weight: 600;
        flex-wrap: wrap; justify-content: flex-end; max-width: 60%;
      }
      ${p} .stand { display: flex; align-items: center; gap: 4px; white-space: nowrap; }
      ${p} .stand i {
        width: 9px; height: 9px; border-radius: 50%; display: inline-block;
      }

      /* "hidden" ist nur eine schwache Standardregel und verliert gegen jede
         eigene display-Angabe. Ohne diese Zeile blitzt das leere Menü auf. */
      ${p} [hidden] { display: none !important; }
      ${p} .menu {
        position: absolute; z-index: 9;
        background: var(--papier);
        border: 2px solid var(--tinte); border-radius: 4px; padding: 6px;
        display: flex; flex-direction: column; gap: 5px;
        box-shadow: 3px 3px 0 rgba(36,48,31,.35); min-width: 170px;
        max-width: calc(100% - 12px);
      }
      ${p} .menu-titel {
        font-size: 12px; font-weight: 700; padding: 2px 4px 5px;
        border-bottom: 1px solid rgba(36,48,31,.3); color: var(--tinte);
      }
      ${p} .menu button {
        font: inherit; font-size: 14px; padding: 10px 12px; border-radius: 3px;
        cursor: pointer; border: 2px solid rgba(36,48,31,.5);
        background: var(--papier); color: var(--tinte);
      }
      ${p} .menu button:active { background: var(--gruen-hell); }
      ${p} .menu button.weg { border-style: dashed; }
    `;
  }
}

/* ------------------------------------------------------------------ *
 * 0. Fazit-Karte: Zwischenstand des laufenden Monats
 * ------------------------------------------------------------------ */

class HaushaltsplanFazitCard extends HaushaltsplanBasis {
  _standardConfig() {
    return { titel: "Zwischenstand" };
  }

  getCardSize() {
    return 4;
  }

  static getStubConfig(hass) {
    return { entity: HaushaltsplanBasis._findeSensor(hass) || "" };
  }

  _zeichne(st) {
    const P = "haushaltsplan-fazit-card";
    const monat = st.state; // "2026-11"
    const [jahr, mon] = monat.split("-").map(Number);
    const tageImMonat = new Date(jahr, mon, 0).getDate();
    const monatsname = new Date(jahr, mon - 1, 1).toLocaleDateString("de-DE", {
      month: "long",
      year: "numeric",
    });

    const heute = this._heute();
    const imMonat =
      heute.getFullYear() === jahr && heute.getMonth() + 1 === mon;
    const vergangen = imMonat ? heute.getDate() : tageImMonat;
    const verbleibend = Math.max(0, tageImMonat - vergangen);

    // Punktestände je Person, aus den Sensoren
    const staende = this._punkteStaende(st).map((s) => {
      const id = Object.keys(this._hass.states).find((e) => {
        const at = this._hass.states[e].attributes;
        return (
          e.startsWith("sensor.") &&
          at.uebertrag !== undefined &&
          at.person === s.person.name
        );
      });
      const at = id ? this._hass.states[id].attributes : {};
      return {
        ...s,
        gesamt: Number(s.wert) || 0,
        uebertrag: Number(at.uebertrag) || 0,
        monatspunkte: Number(at.punkte_ohne_uebertrag) || 0,
      };
    });

    if (!staende.length) {
      this.innerHTML = `<ha-card><div style="padding:16px">Keine Personen eingerichtet.</div></ha-card>`;
      return;
    }

    const sortiert = [...staende].sort((a, b) => b.gesamt - a.gesamt);
    const bester = sortiert[0];
    const letzter = sortiert[sortiert.length - 1];
    const abstand = bester.gesamt - letzter.gesamt;
    const gleichstand = abstand === 0;

    // Balkenlänge: am größten Betrag ausrichten, damit auch negative
    // Stände sichtbar bleiben.
    const groesster = Math.max(1, ...staende.map((s) => Math.abs(s.gesamt)));

    const zeilen = sortiert
      .map((s, rang) => {
        const anteil = Math.min(100, (Math.abs(s.gesamt) / groesster) * 100);
        const negativ = s.gesamt < 0;
        return `<div class="fz-zeile">
            <div class="fz-kopf">
              <span class="fz-name"><i style="background:${s.farbe}"></i>${this._esc(
          s.person.name
        )}</span>
              <span class="fz-wert" style="color:${s.farbe}">${this._esc(
          this._zahl(s.gesamt)
        )}</span>
            </div>
            <div class="fz-balken">
              <div class="fz-fuellung${negativ ? " minus" : ""}"
                   style="width:${anteil}%;background:${s.farbe}"></div>
            </div>
            <div class="fz-klein">
              ${this._esc(this._zahl(s.monatspunkte))} im Monat${
          s.uebertrag !== 0
            ? ` · Übertrag ${this._esc(this._zahl(s.uebertrag))}`
            : ""
        }${rang > 0 ? ` · ${this._esc(this._zahl(bester.gesamt - s.gesamt))} zurück` : ""}
            </div>
          </div>`;
      })
      .join("");

    const satz = gleichstand
      ? `Gleichstand. ${staende.length > 2 ? "Alle" : "Beide"} liegen gleichauf.`
      : `<b>${this._esc(bester.person.name)}</b> führt mit ${this._esc(
          this._zahl(abstand)
        )} ${abstand === 1 ? "Punkt" : "Punkten"} vor ${this._esc(
          letzter.person.name
        )}.`;

    const resttext = !imMonat
      ? "Der Monat ist abgerechnet."
      : verbleibend === 0
      ? "Letzter Tag des Monats."
      : verbleibend === 1
      ? "Noch 1 Tag bis zur Abrechnung."
      : `Noch ${verbleibend} Tage bis zur Abrechnung.`;

    this.innerHTML = `
      <ha-card>
        <div class="blatt">
          <div class="kopfzeile">
            <div class="titel">${this._esc(this._config.titel)}</div>
            ${this._schwamm()}
          </div>
          <div class="fz-monat">${this._esc(monatsname)} · ${this._esc(
      resttext
    )}</div>
          <div class="fz-liste">${zeilen}</div>
          <div class="fz-satz">${satz}</div>
        </div>
      </ha-card>
      <style>
        ${this._grundStil(P)}
        ${P} .fz-monat {
          padding: 6px 10px; font-size: 13px; font-weight: 600;
          color: #4a5a44; background: var(--gruen-hell);
          border-bottom: 1px solid rgba(36,48,31,.25);
        }
        ${P} .fz-liste { padding: 10px 10px 4px; display: grid; gap: 12px; }
        ${P} .fz-kopf {
          display: flex; align-items: baseline; justify-content: space-between;
          gap: 8px; margin-bottom: 4px;
        }
        ${P} .fz-name {
          display: flex; align-items: center; gap: 6px;
          font-size: 15px; font-weight: 600;
        }
        ${P} .fz-name i {
          width: 10px; height: 10px; border-radius: 50%; display: inline-block;
        }
        ${P} .fz-wert {
          font-family: var(--handschrift); font-size: 24px; font-weight: 700;
        }
        ${P} .fz-balken {
          height: 12px; background: #e6eae2;
          border: 1px solid rgba(36,48,31,.35);
        }
        ${P} .fz-fuellung { height: 100%; }
        ${P} .fz-fuellung.minus {
          background-image: repeating-linear-gradient(
            45deg, rgba(255,255,255,.55) 0 4px, transparent 4px 8px);
        }
        ${P} .fz-klein {
          margin-top: 3px; font-size: 11px; color: #5b6a55;
        }
        ${P} .fz-satz {
          margin: 6px 10px 10px; padding: 8px 10px;
          border: 2px solid var(--tinte); background: var(--gruen-hell);
          font-size: 14px; text-align: center;
        }
      </style>
    `;
  }
}

/* ------------------------------------------------------------------ *
 * 1. Heute-Karte: eintragen mit großen Tasten
 * ------------------------------------------------------------------ */

class HaushaltsplanHeuteCard extends HaushaltsplanBasis {
  _standardConfig() {
    return { titel: "Heute" };
  }

  getCardSize() {
    return 6;
  }

  static getStubConfig(hass) {
    return { entity: HaushaltsplanBasis._findeSensor(hass) || "" };
  }

  _zeichne(st) {
    const a = st.attributes;
    const personen = a.personen || [];
    const aufgaben = a.aufgaben || [];
    const matrix = a.eintraege_pro_tag || {};

    const heute = this._heute();
    const datumIso = this._iso(heute);
    const tagSchluessel = datumIso.slice(-2);
    const imPlanmonat = datumIso.slice(0, 7) === st.state;
    const heuteText = heute.toLocaleDateString("de-DE", {
      weekday: "long",
      day: "numeric",
      month: "long",
    });

    const zeilen = aufgaben
      .map((auf) => {
        const marken = (imPlanmonat && matrix[tagSchluessel]
          ? matrix[tagSchluessel][auf.key]
          : null) || [];
        // Mehrfach dasselbe wird zu einem Kreis mit Anzahl zusammengefasst,
        // sonst reiht sich bei fünfmal Kaffee fünfmal derselbe Kreis auf.
        const chips = this._gruppiereMarken(marken, personen)
          .map(
            (g) =>
              `<b class="marke" style="background:${g.farbe}" data-initial="${this._esc(
                g.initial
              )}" data-aufgabe="${this._esc(
                auf.key
              )}" title="${this._esc(g.initial)}: ${g.anzahl}x">${this._esc(
                g.initial
              )}${g.anzahl > 1 ? `<i>${g.anzahl}</i>` : ""}</b>`
          )
          .join("");

        // Auf der Taste steht der Name, solange Platz ist. Ab drei
        // Personen reicht die Breite nicht mehr, dann das Kürzel.
        const tasten = personen
          .map((p, i) => {
            const beschriftung =
              personen.length <= 2 && p.name.length <= 8 ? p.name : p.initial;
            return `<button class="eintragen" data-person="${this._esc(
              p.name
            )}" data-aufgabe="${this._esc(auf.key)}"
                style="border-color:${farbeVon(i)};color:${farbeVon(i)}"
                title="${this._esc(p.name)} eintragen">${this._esc(
              beschriftung
            )}</button>`;
          })
          .join("");

        return `<div class="zeile">
            <div class="oben">
              <div class="name">${this._esc(auf.name)}
                <span class="punkte">${this._esc(auf.punkte)}</span>
              </div>
              <div class="marken">${chips}</div>
            </div>
            <div class="tasten">${tasten}</div>
          </div>`;
      })
      .join("");

    const hinweis = imPlanmonat
      ? ""
      : `<div class="hinweis">Der Plan steht noch auf ${this._esc(
          st.state
        )}. Home Assistant rechnet den Monatswechsel beim nächsten Start nach.</div>`;

    const P = "haushaltsplan-heute-card";

    this.innerHTML = `
      <ha-card>
        <div class="blatt">
          <div class="kopfzeile">
            <div class="titel">${this._esc(this._config.titel)}</div>
            ${this._schwamm()}
            <div class="staende">${this._staendeHtml(st)}</div>
          </div>
          <div class="datum">${this._esc(heuteText)}</div>
          ${hinweis}
          <div class="liste${personen.length > 2 ? " gestapelt" : ""}">${zeilen}</div>
        </div>
        <div class="menu" hidden></div>
      </ha-card>
      <style>
        ${this._grundStil(P)}
        ${P} .datum {
          padding: 6px 10px 6px; font-size: 13px; font-weight: 600;
          color: #4a5a44; background: var(--gruen-hell);
          border-bottom: 1px solid rgba(36,48,31,.25);
        }
        ${P} .hinweis {
          margin: 8px 10px 0; padding: 8px 10px;
          border: 1px solid #d8c06a; background: #fff6d8;
          color: #5c4600; font-size: 12px;
        }
        ${P} .liste {
          margin: 8px; border: 2px solid var(--tinte);
        }
        /* Abwechselnd grün und hell - wie die Spalten auf dem Zettel,
           hier nur quer statt längs. */
        ${P} .zeile {
          display: flex; align-items: center; gap: 8px;
          min-height: 54px; padding: 5px 8px;
          border-bottom: 1px solid rgba(36,48,31,.25);
          background: var(--papier);
        }
        ${P} .zeile:nth-child(even) { background: var(--gruen-hell); }
        ${P} .zeile:last-child { border-bottom: none; }
        ${P} .oben {
          flex: 1; min-width: 0; display: flex; align-items: center; gap: 8px;
        }
        ${P} .name {
          flex: 1; min-width: 72px; font-size: 16px; line-height: 1.2;
          color: var(--tinte); overflow-wrap: break-word;
        }

        /* Ab drei Personen passt nicht mehr alles nebeneinander: dann
           steht der Name oben und die Tasten darunter in voller Breite. */
        ${P} .liste.gestapelt .zeile {
          flex-direction: column; align-items: stretch; gap: 6px;
          padding: 8px;
        }
        ${P} .liste.gestapelt .tasten {
          max-width: none; justify-content: space-between;
        }
        ${P} .liste.gestapelt .eintragen { flex: 1; }
        ${P} .punkte {
          display: inline-block; margin-left: 6px; padding: 1px 7px;
          border-radius: 9px; background: var(--gruen); color: #14210f;
          font-size: 12px; font-weight: 700; vertical-align: middle;
        }
        ${P} .marken { display: flex; gap: 4px; flex-wrap: wrap; max-width: 34%; }
        ${P} .marke {
          font-family: var(--handschrift);
          color: #fff; font-size: 17px; font-weight: 700;
          min-width: 28px; height: 28px; padding: 0 5px; border-radius: 14px;
          display: inline-flex; align-items: baseline; justify-content: center;
          cursor: pointer; box-shadow: 0 1px 2px rgba(0,0,0,.3);
          line-height: 28px;
        }
        ${P} .marke i {
          font-style: normal; font-size: .62em; margin-left: 1px;
        }
        ${P} .tasten {
          display: flex; gap: 6px; flex: none; flex-wrap: wrap;
          justify-content: flex-end; max-width: 60%;
        }
        /* Kästchen wie mit dem Lineal gezogen, in der Tintenfarbe der Person */
        ${P} .eintragen {
          min-width: 46px; height: 44px; padding: 0 8px; border-radius: 3px;
          border: 2px solid; background: var(--papier);
          font-size: 14px; font-weight: 700; cursor: pointer;
          white-space: nowrap; box-shadow: 1px 1px 0 rgba(36,48,31,.25);
        }
        ${P} .eintragen:active {
          transform: translate(1px, 1px); box-shadow: none;
        }
      </style>
    `;

    this.querySelectorAll("button.eintragen").forEach((b) =>
      b.addEventListener("click", (ev) => {
        ev.stopPropagation();
        this._ruf("eintragen", {
          person: b.dataset.person,
          aufgabe: b.dataset.aufgabe,
          datum: datumIso,
        });
      })
    );

    this.querySelectorAll("b.marke").forEach((m) =>
      m.addEventListener("click", (ev) => {
        ev.stopPropagation();
        this._feldMenu(m, m.dataset.aufgabe, datumIso, st, m.dataset.initial);
      })
    );

    this._menuVerdrahten();
  }
}

/* ------------------------------------------------------------------ *
 * 2. Wochen-Karte: Aufgaben als Zeilen, Tage als Spalten
 * ------------------------------------------------------------------ */

class HaushaltsplanWocheCard extends HaushaltsplanBasis {
  _standardConfig() {
    // namensbreite: Anteil der Kartenbreite für die Aufgabennamen. Was
    // übrig bleibt, teilen sich die sieben Tagesspalten.
    return { titel: "Woche", zeilenhoehe: 44, namensbreite: "38%" };
  }

  getCardSize() {
    return 8;
  }

  static getStubConfig(hass) {
    return { entity: HaushaltsplanBasis._findeSensor(hass) || "" };
  }

  _zusatzStempel() {
    return this._wochenStart ? this._iso(this._wochenStart) : "";
  }

  // Montag der Woche, in der dieses Datum liegt
  _montagVon(datum) {
    const d = new Date(datum);
    d.setHours(0, 0, 0, 0);
    const versatz = (d.getDay() + 6) % 7; // Sonntag=0 -> 6
    d.setDate(d.getDate() - versatz);
    return d;
  }

  _zeichne(st) {
    const a = st.attributes;
    const personen = a.personen || [];
    const aufgaben = a.aufgaben || [];
    const matrix = a.eintraege_pro_tag || {};
    const monat = st.state; // "2026-11"
    const [jahr, mon] = monat.split("-").map(Number);
    const tageImMonat = new Date(jahr, mon, 0).getDate();
    const ersterImMonat = new Date(jahr, mon - 1, 1);
    const letzterImMonat = new Date(jahr, mon - 1, tageImMonat);

    const heute = this._heute();
    if (!this._wochenStart) {
      // Beim ersten Zeichnen die Woche von heute zeigen - oder, wenn
      // heute nicht im Planmonat liegt, die letzte Woche des Monats.
      const bezug =
        this._iso(heute).slice(0, 7) === monat ? heute : letzterImMonat;
      this._wochenStart = this._montagVon(bezug);
    }

    const tage = [];
    for (let i = 0; i < 7; i++) {
      const d = new Date(this._wochenStart);
      d.setDate(d.getDate() + i);
      const iso = this._iso(d);
      tage.push({
        datum: d,
        iso,
        nummer: d.getDate(),
        kuerzel: WOCHENTAGE[i],
        imMonat: iso.slice(0, 7) === monat,
        zukunft: d > heute,
        heute: this._iso(d) === this._iso(heute),
      });
    }

    const vorMoeglich = this._montagVon(ersterImMonat) < this._wochenStart;
    const letzteWoche = this._montagVon(letzterImMonat);
    const zurueckMoeglich = this._wochenStart < letzteWoche;

    const von = tage[0].datum.toLocaleDateString("de-DE", {
      day: "numeric",
      month: "short",
    });
    const bis = tage[6].datum.toLocaleDateString("de-DE", {
      day: "numeric",
      month: "short",
    });

    const P = "haushaltsplan-woche-card";

    // Tagesspalten abwechselnd grün und hell - wie die Aufgabenspalten
    // auf dem Papierplan, nur hier eben für die Tage.
    const streifen = (i) => (i % 2 ? "w" : "g");

    const kopf =
      `<th class="aufgabe-kopf"></th>` +
      tage
        .map(
          (t, i) =>
            `<th class="${streifen(i)}${t.heute ? " heute" : ""}${
              t.imMonat ? "" : " fremd"
            }"><span class="wt">${t.kuerzel}</span><span class="nr">${
              t.nummer
            }</span></th>`
        )
        .join("");

    const zeilen = aufgaben
      .map((auf) => {
        const felder = tage
          .map((t, i) => {
            const marken =
              (t.imMonat && matrix[t.iso.slice(-2)]
                ? matrix[t.iso.slice(-2)][auf.key]
                : null) || [];
            const gruppen = this._gruppiereMarken(marken, personen);
            const inhalt = gruppen.length
              ? `<span class="zi">${this._markenHtml(gruppen)}</span>`
              : "";
            const gesperrt = !t.imMonat || t.zukunft;
            // Je mehr verschiedene Personen in einem Feld stehen, desto
            // kleiner die Schrift - die Anzahl selbst kostet kaum Platz.
            const dichte = ` g${Math.min(4, Math.max(1, gruppen.length))}`;
            return `<td class="${streifen(i)}${t.heute ? " heute" : ""}${
              gesperrt ? " gesperrt" : ""
            }${dichte}" data-datum="${t.iso}" data-aufgabe="${this._esc(
              auf.key
            )}">${inhalt}</td>`;
          })
          .join("");
        return `<tr>
            <th class="aufgabe" title="${this._esc(auf.name)} = ${this._esc(
          auf.punkte
        )} Punkte">
              <span class="an">${this._esc(auf.name)}</span>
            </th>${felder}
          </tr>`;
      })
      .join("");

    this.innerHTML = `
      <ha-card lang="de">
        <div class="blatt">
          <div class="kopfzeile">
            <div class="titel">${this._esc(this._config.titel)}</div>
            <div class="staende">${this._staendeHtml(st)}</div>
          </div>
          <div class="blaettern">
            <button class="pfeil" data-richtung="-1" ${
              vorMoeglich ? "" : "disabled"
            }>‹</button>
            <span class="spanne">${this._esc(von)} – ${this._esc(bis)}</span>
            <button class="pfeil" data-richtung="1" ${
              zurueckMoeglich ? "" : "disabled"
            }>›</button>
          </div>
          <div class="tabellenrahmen">
            <table style="--zh:${
              Number(this._config.zeilenhoehe) || 44
            }px;--namensbreite:${this._esc(
      this._config.namensbreite || "38%"
    )}">
              <thead><tr>${kopf}</tr></thead>
              <tbody>${zeilen}</tbody>
            </table>
          </div>
        </div>
        <div class="menu" hidden></div>
      </ha-card>
      <style>
        ${this._grundStil(P)}
        ${P} .blaettern {
          display: flex; align-items: center; justify-content: center;
          gap: 14px; padding: 0 10px 6px;
        }
        ${P} .spanne { font-size: 14px; font-weight: 600; min-width: 130px; text-align: center; }
        ${P} .pfeil {
          width: 40px; height: 34px; border-radius: 8px; cursor: pointer;
          border: 1px solid rgba(36,48,31,.35); background: transparent;
          font-size: 20px; line-height: 1; color: #24301f;
        }
        ${P} .pfeil[disabled] { opacity: .3; cursor: default; }

        ${P} .tabellenrahmen { overflow-x: auto; margin: 8px; }
        ${P} table {
          border-collapse: collapse; width: 100%; table-layout: fixed;
          border: 2px solid var(--tinte);
        }
        ${P} th, ${P} td {
          border-right: 1px solid rgba(36,48,31,.3); padding: 0;
          text-align: center; height: var(--zh, 44px);
        }
        ${P} th:last-child, ${P} td:last-child { border-right: none; }
        ${P} thead th {
          height: 40px; border-bottom: 2px solid var(--tinte);
          font-weight: 700; color: #14210f;
        }
        /* Tagesspalten abwechselnd grün und hell wie der Papierplan */
        ${P} thead th.g { background: var(--gruen); }
        ${P} thead th.w { background: #f2f5ef; }
        ${P} tbody td.g { background: var(--gruen-zelle); }
        ${P} tbody td.w { background: #f2f5ef; }
        ${P} thead th.fremd { opacity: .45; }
        ${P} thead th.heute { background: #ffe08a; }
        ${P} .wt { display: block; font-size: 11px; }
        ${P} .nr { display: block; font-size: 14px; }

        ${P} th.aufgabe-kopf {
          width: var(--namensbreite, 38%);
          background: var(--papier);
          border-right: 2px solid var(--tinte);
        }
        ${P} th.aufgabe {
          text-align: left; padding: 0 8px; font-weight: 600;
          background: var(--papier);
          border-right: 2px solid var(--tinte);
          border-bottom: 1px solid rgba(36,48,31,.25);
          display: flex; align-items: center; gap: 6px;
          height: var(--zh, 44px); box-sizing: border-box;
        }
        /* Zwei Zeilen statt Abschneiden: "Spülmaschine" soll lesbar
           bleiben, ohne der Tagesspalte Breite wegzunehmen. */
        ${P} .an {
          flex: 1; min-width: 0; font-size: 14px; line-height: 1.12;
          overflow: hidden; display: -webkit-box;
          -webkit-line-clamp: 2; -webkit-box-orient: vertical;
          hyphens: auto; overflow-wrap: break-word;
        }

        ${P} tbody td { cursor: pointer; border-bottom: 1px solid rgba(36,48,31,.25); }
        ${P} tbody tr:last-child td, ${P} tbody tr:last-child th { border-bottom: none; }
        ${P} tbody td.heute { box-shadow: inset 0 0 0 2px #e0a800; }
        ${P} tbody td.gesperrt { cursor: default; opacity: .35; }
        ${P} tbody td { overflow: hidden; }
        ${P} .zi {
          display: flex; flex-wrap: wrap; align-items: center;
          justify-content: center; gap: 0 3px; line-height: 1;
          max-height: 100%; padding: 0 1px;
        }
        ${P} tbody td b {
          font-family: var(--handschrift);
          font-size: 20px; font-weight: 700;
          display: inline-flex; align-items: baseline; white-space: nowrap;
        }
        /* Die Anzahl klein hinter dem Buchstaben, wie eine Hochzahl */
        ${P} tbody td b i {
          font-style: normal; font-size: .6em; font-weight: 700;
          margin-left: .5px;
        }
        ${P} tbody td.g2 b { font-size: 16px; }
        ${P} tbody td.g3 b { font-size: 12.5px; }
        ${P} tbody td.g4 b { font-size: 10px; }
      </style>
    `;

    this.querySelectorAll("button.pfeil").forEach((b) =>
      b.addEventListener("click", (ev) => {
        ev.stopPropagation();
        if (b.disabled) return;
        const d = new Date(this._wochenStart);
        d.setDate(d.getDate() + 7 * Number(b.dataset.richtung));
        this._wochenStart = d;
        this._neuZeichnenErzwingen = true;
        this._zeichne(st);
      })
    );

    this.querySelector("tbody").addEventListener("click", (ev) => {
      const zelle = ev.target.closest("td");
      if (!zelle || zelle.classList.contains("gesperrt")) return;
      ev.stopPropagation();
      const marke = ev.target.closest("b[data-initial]");
      this._feldMenu(
        zelle,
        zelle.dataset.aufgabe,
        zelle.dataset.datum,
        st,
        marke ? marke.dataset.initial : null
      );
    });

    this._menuVerdrahten();
  }
}

/* ------------------------------------------------------------------ *
 * 3. Monatskarte im Papierlook
 * ------------------------------------------------------------------ */

class HaushaltsplanCard extends HaushaltsplanBasis {
  _standardConfig() {
    // hoehe:            feste Höhe in Pixeln, überschreibt alles andere.
    // zeilenhoehe:      angestrebte Zeilenhöhe, wenn die Karte ihre Höhe
    //                   selbst bestimmt (gestapeltes Dashboard).
    // zeilenhoehe_min:  im Vollbild-Modus: lieber scrollen als Zeilen
    //                   unter diesen Wert zu drücken. 0 = alles sichtbar.
    return {
      titel: "Haushaltsplan",
      hoehe: 0,
      vollbild: false,
      zeilenhoehe: 22,
      zeilenhoehe_min: 0,
    };
  }

  getCardSize() {
    return 14;
  }

  static getStubConfig(hass) {
    return { entity: HaushaltsplanBasis._findeSensor(hass) || "" };
  }

  disconnectedCallback() {
    if (this._beobachter) {
      this._beobachter.disconnect();
      this._beobachter = null;
    }
  }

  _zeichne(st) {
    const a = st.attributes;
    const monat = st.state;
    const [jahr, mon] = monat.split("-").map(Number);
    const tageImMonat = new Date(jahr, mon, 0).getDate();
    const personen = a.personen || [];
    const aufgaben = a.aufgaben || [];
    const matrix = a.eintraege_pro_tag || {};

    const heute = new Date();
    const heutigerTag =
      heute.getFullYear() === jahr && heute.getMonth() + 1 === mon
        ? heute.getDate()
        : null;

    this._anzahlAufgaben = Math.max(1, aufgaben.length);
    this._laengsterName = Math.max(4, ...aufgaben.map((auf) => auf.name.length));
    this._tageImMonat = tageImMonat;

    let kopf = '<th class="tag">Tag</th>';
    aufgaben.forEach((auf, i) => {
      kopf += `<th class="${
        i % 2 ? "hell" : "gruen"
      }"><span class="kopf-text">${this._esc(auf.name)}</span></th>`;
    });

    let zeilen = "";
    for (let tag = 1; tag <= tageImMonat; tag++) {
      const dd = String(tag).padStart(2, "0");
      const zukunft = heutigerTag !== null && tag > heutigerTag;
      const istHeute = tag === heutigerTag;
      let zellen = `<th class="tag${istHeute ? " heute" : ""}">${tag}</th>`;
      aufgaben.forEach((auf, i) => {
        const marken = (matrix[dd] && matrix[dd][auf.key]) || [];
        const gruppen = this._gruppiereMarken(marken, personen);
        const inhalt = gruppen.length
          ? `<span class="zi">${this._markenHtml(gruppen)}</span>`
          : "";
        const dichte = ` g${Math.min(4, Math.max(1, gruppen.length))}`;
        zellen += `<td class="${i % 2 ? "hell" : "gruen"}${
          zukunft ? " zukunft" : ""
        }${dichte}" data-datum="${monat}-${dd}" data-aufgabe="${this._esc(
          auf.key
        )}">${inhalt}</td>`;
      });
      zeilen += `<tr>${zellen}</tr>`;
    }

    const legende = aufgaben
      .map(
        (auf) =>
          `<span>${this._esc(auf.name)} = ${this._esc(auf.punkte)} ${
            auf.punkte === "1" ? "Punkt" : "Punkte"
          }</span>`
      )
      .join("");

    this.innerHTML = `
      <ha-card>
        <div class="blatt">
          <div class="kopfzeile">
            <div class="staende senkrecht">${this._staendeHtml(st)}</div>
            <div class="titel mitte">${this._esc(this._config.titel)}</div>
            <svg class="schwamm" viewBox="0 0 100 70" aria-hidden="true">
              <path d="M8 34C2 18 18 2 42 4c22 2 30-2 44 6 14 8 12 30 4 42-8 12-30 18-52 14C20 63 12 48 8 34z"
                    fill="#7d9d80"/>
              <circle cx="34" cy="26" r="5" fill="#6b8a6e"/>
              <circle cx="58" cy="20" r="4" fill="#6b8a6e"/>
              <circle cx="70" cy="40" r="6" fill="#6b8a6e"/>
              <circle cx="44" cy="46" r="4" fill="#6b8a6e"/>
            </svg>
          </div>
          <div class="tabellenrahmen">
            <table>
              <thead><tr>${kopf}</tr></thead>
              <tbody>${zeilen}</tbody>
            </table>
          </div>
          <details class="legende">
            <summary>Punkte je Aufgabe</summary>
            <div class="legende-inhalt">${legende}</div>
          </details>
        </div>
        <div class="menu" hidden></div>
      </ha-card>
      ${this._stil()}
    `;

    this.querySelector("tbody").addEventListener("click", (ev) => {
      const zelle = ev.target.closest("td");
      if (!zelle || zelle.classList.contains("zukunft")) return;
      ev.stopPropagation();
      const marke = ev.target.closest("b[data-initial]");
      this._feldMenu(
        zelle,
        zelle.dataset.aufgabe,
        zelle.dataset.datum,
        st,
        marke ? marke.dataset.initial : null
      );
    });
    this._menuVerdrahten();

    this._masseAnpassen();
    requestAnimationFrame(() => this._masseAnpassen());
    if (this._beobachter) this._beobachter.disconnect();
    if (typeof ResizeObserver !== "undefined") {
      this._beobachter = new ResizeObserver(() => this._masseAnpassen());
      this._beobachter.observe(this.querySelector(".tabellenrahmen"));
    }
  }

  // Alle Größen leiten sich von der freien Fläche und der Zahl der
  // Aufgaben ab. Wenige Aufgaben -> breite Spalten -> große Schrift.
  _masseAnpassen() {
    const rahmen = this.querySelector(".tabellenrahmen");
    const tabelle = this.querySelector("table");
    if (!rahmen || !tabelle) return;

    const breite = rahmen.clientWidth;
    if (breite < 60) return;

    const anzahl = this._anzahlAufgaben || 1;
    const laengster = this._laengsterName || 6;
    const tage = this._tageImMonat || 31;

    const tagBreite = Math.round(Math.min(48, Math.max(24, breite * 0.085)));
    const spalte = (breite - tagBreite) / anzahl;

    // Senkrechter Name: Spaltenbreite begrenzt die Schrifthöhe, die
    // Kopfhöhe die Textlänge. Bewusst klein gedeckelt - jeder Punkt
    // Kopfschrift kostet Höhe, die den Tageszeilen fehlt.
    let kopfSchrift = Math.min(14, Math.max(8, spalte * 0.5));
    let kopfHoehe = laengster * kopfSchrift * 0.62 + 12;

    // Woher kommt die Höhe?
    //   hoehe: <Zahl>   -> genau diese
    //   vollbild: true  -> die der Ansicht (Panel-Modus)
    //   sonst           -> die Karte rechnet sie sich aus der gewünschten
    //                      Zeilenhöhe aus, die Seite scrollt dann.
    const gewuenscht = Number(this._config.hoehe) || 0;
    let hoehe;
    if (gewuenscht > 0) {
      hoehe = gewuenscht;
      rahmen.style.flex = "none";
      rahmen.style.height = `${hoehe}px`;
    } else if (this._config.vollbild) {
      hoehe = rahmen.clientHeight;
      if (hoehe < 60) return;
    } else {
      const zielZeile = Math.max(14, Number(this._config.zeilenhoehe) || 22);
      kopfHoehe = Math.min(kopfHoehe, 230);
      hoehe = Math.round(kopfHoehe + tage * zielZeile);
      // "flex: none" ist nötig: bei einem Flex-Element mit "flex: 1"
      // bestimmt die Flex-Verteilung die Höhe, ein gesetztes height
      // bliebe wirkungslos.
      rahmen.style.flex = "none";
      rahmen.style.height = `${hoehe}px`;
    }

    const kopfMax = hoehe * 0.3;
    if (kopfHoehe > kopfMax) {
      kopfSchrift = Math.max(8, (kopfMax - 12) / (laengster * 0.62));
      kopfHoehe = kopfMax;
    }

    let zeilenHoehe = (hoehe - kopfHoehe) / tage;
    const mindest = Number(this._config.zeilenhoehe_min) || 0;
    const scrollt = mindest > 0 && zeilenHoehe < mindest;
    if (scrollt) zeilenHoehe = mindest;

    const markeSchrift = Math.min(
      28,
      Math.max(9, Math.min(spalte * 0.52, zeilenHoehe * 0.92))
    );
    const tagSchrift = Math.min(
      18,
      Math.max(8, Math.min(tagBreite * 0.52, zeilenHoehe * 0.78))
    );

    const werte = {
      "--spalte-tag": `${tagBreite}px`,
      "--kopfhoehe": `${Math.round(kopfHoehe)}px`,
      "--schrift-kopf": `${kopfSchrift.toFixed(1)}px`,
      "--schrift-tag": `${tagSchrift.toFixed(1)}px`,
      "--schrift-marke": `${markeSchrift.toFixed(1)}px`,
      "--zeilenhoehe": `${zeilenHoehe.toFixed(1)}px`,
    };
    for (const [name, wert] of Object.entries(werte)) {
      if (tabelle.style.getPropertyValue(name) !== wert) {
        tabelle.style.setProperty(name, wert);
      }
    }
    tabelle.classList.toggle("scrollt", scrollt);
  }

  _stil() {
    const P = "haushaltsplan-card";
    return `<style>
      ${this._grundStil(P)}
      ${P} { height: 100%; }
      ${P} ha-card { height: 100%; display: flex; flex-direction: column; }
      ${P} .blatt {
        padding: 6px; flex: 1; min-height: 0;
        display: flex; flex-direction: column;
      }
      ${P} .kopfzeile { padding: 0; margin-bottom: 4px; flex: none; }
      ${P} .titel.mitte { text-align: center; }
      ${P} .staende.senkrecht { flex-direction: column; gap: 2px; font-size: 12px; }
      ${P} .schwamm { width: 40px; height: 28px; flex: none; }

      ${P} .tabellenrahmen {
        border: 2px solid #24301f;
        flex: 1; min-height: 0; overflow: auto;
      }
      ${P} table {
        border-collapse: collapse; width: 100%; height: 100%;
        table-layout: fixed; font-size: var(--schrift-tag, 11px);
      }
      ${P} table.scrollt { height: auto; }
      ${P} table.scrollt tbody th, ${P} table.scrollt tbody td { height: var(--zeilenhoehe); }
      ${P} th, ${P} td {
        text-align: center; padding: 0;
        border-right: 1px solid rgba(36,48,31,.25);
      }
      ${P} thead th {
        border-bottom: 2px solid #24301f; padding: 4px 0 3px;
        font-weight: 700; line-height: 1; vertical-align: bottom;
        height: var(--kopfhoehe, 90px);
      }
      ${P} .kopf-text {
        writing-mode: vertical-rl; transform: rotate(180deg);
        white-space: nowrap; display: block; margin: 0 auto;
        font-size: var(--schrift-kopf, 10px); letter-spacing: .2px;
      }
      ${P} thead th.tag {
        width: var(--spalte-tag, 26px);
        vertical-align: bottom; padding-bottom: 4px;
      }
      ${P} thead th.gruen { background: var(--gruen); color: #14210f; }
      ${P} tbody td.gruen { background: var(--gruen-zelle); }
      ${P} .hell { background: #f2f5ef; }
      ${P} th.tag {
        background: #fdfdf8; font-weight: 600;
        position: sticky; left: 0; z-index: 1;
        border-right: 2px solid #24301f;
      }
      ${P} th.tag.heute { background: #ffe9a8; }
      ${P} tbody th.tag, ${P} tbody td { height: 1px; }
      ${P} td { cursor: pointer; overflow: hidden; }
      ${P} .zi {
        display: flex; flex-wrap: wrap; align-items: center;
        justify-content: center; gap: 0 2px; line-height: 1; max-height: 100%;
      }
      ${P} td b {
        font-family: var(--handschrift);
        font-size: var(--schrift-marke, 13px); font-weight: 700;
        padding: 0; line-height: 1;
        display: inline-flex; align-items: baseline; white-space: nowrap;
      }
      ${P} td b i { font-style: normal; font-size: .6em; margin-left: .5px; }
      ${P} td.g2 b { font-size: calc(var(--schrift-marke, 13px) * .78); }
      ${P} td.g3 b { font-size: calc(var(--schrift-marke, 13px) * .6); }
      ${P} td.g4 b { font-size: calc(var(--schrift-marke, 13px) * .48); }
      ${P} td.zukunft { cursor: default; opacity: .45; }

      ${P} .legende { margin-top: 5px; font-size: 11px; flex: none; }
      ${P} .legende summary {
        cursor: pointer; font-weight: 600; text-align: center;
        color: var(--secondary-text-color, #555); list-style: none;
      }
      ${P} .legende summary::-webkit-details-marker { display: none; }
      ${P} .legende summary::after { content: " ▾"; }
      ${P} .legende[open] summary::after { content: " ▴"; }
      ${P} .legende-inhalt {
        margin-top: 6px; display: flex; flex-wrap: wrap;
        gap: 3px 14px; justify-content: center;
      }
    </style>`;
  }
}

customElements.define("haushaltsplan-fazit-card", HaushaltsplanFazitCard);
customElements.define("haushaltsplan-heute-card", HaushaltsplanHeuteCard);
customElements.define("haushaltsplan-woche-card", HaushaltsplanWocheCard);
customElements.define("haushaltsplan-card", HaushaltsplanCard);

window.customCards = window.customCards || [];
window.customCards.push(
  {
    type: "haushaltsplan-fazit-card",
    name: "Haushaltsplan: Zwischenstand",
    description: "Punktestand des laufenden Monats auf einen Blick.",
    preview: false,
  },
  {
    type: "haushaltsplan-heute-card",
    name: "Haushaltsplan: Heute",
    description: "Heutige Aufgaben eintragen, große Tasten fürs Handy.",
    preview: false,
  },
  {
    type: "haushaltsplan-woche-card",
    name: "Haushaltsplan: Woche",
    description: "Woche im Überblick, Aufgaben als Zeilen.",
    preview: false,
  },
  {
    type: "haushaltsplan-card",
    name: "Haushaltsplan: Monat",
    description: "Monatsplan im Papierlook wie der Zettel an der Wand.",
    preview: false,
  }
);
