/*
 * Eigene Seite "Haushaltsplan" in der Seitenleiste.
 *
 * Fasst die Karten zu einer fertigen Oberfläche mit drei Reitern zusammen,
 * damit niemand ein Dashboard von Hand zusammenklicken muss:
 *
 *   Heute   Zwischenstand + Eintragen
 *   Woche   Wochenübersicht
 *   Monat   Monatsplan im Papierlook
 *
 * Die Karten selbst kommen aus haushaltsplan-card.js und werden hier nur
 * eingesetzt. Die Seite bringt ihre Farben selbst mit und ist damit
 * unabhängig vom eingestellten Design.
 */

const REITER = [
  { id: "heute", titel: "Heute", symbol: "mdi:checkbox-marked-circle-outline",
    karten: ["haushaltsplan-fazit-card", "haushaltsplan-heute-card"] },
  { id: "woche", titel: "Woche", symbol: "mdi:calendar-week",
    karten: ["haushaltsplan-woche-card"] },
  { id: "monat", titel: "Monat", symbol: "mdi:calendar-month",
    karten: ["haushaltsplan-card"] },
];

class HaushaltsplanPanel extends HTMLElement {
  constructor() {
    super();
    this._aktiv = this._gemerkterReiter();
    this._karten = new Map(); // Kartenname -> Element, bleibt zwischen Reiterwechseln erhalten
    this._gebaut = false;
  }

  // HA setzt diese Eigenschaften, sobald die Seite geöffnet wird.
  set hass(hass) {
    this._hass = hass;
    if (!this._gebaut) this._aufbauen();
    for (const karte of this._karten.values()) karte.hass = hass;
  }

  set narrow(v) {
    this._narrow = v;
    if (this._menueKnopf) this._menueKnopf.hidden = !v;
  }

  set panel(_) {}
  set route(_) {}

  _gemerkterReiter() {
    try {
      const id = localStorage.getItem("haushaltsplan_reiter");
      if (REITER.some((r) => r.id === id)) return id;
    } catch (e) {
      /* Speicher gesperrt - dann eben der erste Reiter */
    }
    return REITER[0].id;
  }

  async _aufbauen() {
    this._gebaut = true;
    this.innerHTML = `
      <style>
        haushaltsplan-panel {
          display: block; min-height: 100vh; box-sizing: border-box;
          background: #2e4633; color: #24301f;
          --papier: #fdfdf8; --gruen: #7d9d80; --tinte: #24301f;
        }
        haushaltsplan-panel .kopf {
          position: sticky; top: 0; z-index: 5;
          background: var(--gruen); color: #14210f;
          display: flex; align-items: stretch; gap: 4px;
          padding-top: env(safe-area-inset-top, 0);
          box-shadow: 0 2px 6px rgba(0,0,0,.35);
        }
        haushaltsplan-panel .menue {
          border: 0; background: transparent; color: inherit; cursor: pointer;
          width: 52px; display: flex; align-items: center; justify-content: center;
        }
        haushaltsplan-panel .menue[hidden] { display: none; }
        haushaltsplan-panel .reiter { display: flex; flex: 1; }
        haushaltsplan-panel .reiter button {
          flex: 1; border: 0; background: transparent; color: inherit;
          font: 600 15px system-ui, sans-serif; padding: 15px 6px 12px;
          cursor: pointer; border-bottom: 3px solid transparent; opacity: .75;
        }
        haushaltsplan-panel .reiter button[aria-selected="true"] {
          opacity: 1; border-bottom-color: #14210f;
        }
        haushaltsplan-panel .inhalt {
          max-width: 760px; margin: 0 auto; padding: 8px;
          display: flex; flex-direction: column; gap: 8px;
        }
        haushaltsplan-panel .inhalt > * {
          display: block; border-radius: 6px; overflow: hidden;
          box-shadow: 0 3px 10px rgba(0,0,0,.45);
        }
        haushaltsplan-panel .warten {
          color: #f4f8f3; text-align: center; padding: 40px 12px; font: 14px system-ui;
        }
      </style>
      <div class="kopf">
        <button class="menue" title="Menü" aria-label="Menü" hidden>
          <svg viewBox="0 0 24 24" width="24" height="24" fill="currentColor">
            <path d="M3 6h18v2H3V6m0 5h18v2H3v-2m0 5h18v2H3v-2z"/></svg>
        </button>
        <div class="reiter" role="tablist">
          ${REITER.map((r) => `<button role="tab" data-id="${r.id}"
              aria-selected="${r.id === this._aktiv}">${r.titel}</button>`).join("")}
        </div>
      </div>
      <div class="inhalt"><div class="warten">Lade …</div></div>`;

    this._inhalt = this.querySelector(".inhalt");
    this._menueKnopf = this.querySelector(".menue");
    this._menueKnopf.hidden = !this._narrow;
    this._menueKnopf.addEventListener("click", () =>
      this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }))
    );
    this.querySelectorAll(".reiter button").forEach((b) =>
      b.addEventListener("click", () => this._waehlen(b.dataset.id))
    );

    // Warten, bis die Karten benutzbar sind. Bewusst nicht über
    // customElements.get() oder whenDefined(): Home Assistant ersetzt die
    // Registry durch einen Polyfill, und der kennt Karten nicht, die vor dem
    // Polyfill registriert wurden - obwohl sie funktionieren. Deshalb wird das
    // Element schlicht ausprobiert.
    const namen = REITER.flatMap((r) => r.karten);
    const bereit = () => namen.every((n) => typeof document.createElement(n).setConfig === "function");
    const start = Date.now();
    while (!bereit()) {
      if (Date.now() - start > 10000) {
        this._inhalt.innerHTML =
          '<div class="warten">Die Karten konnten nicht geladen werden. Bitte die Seite neu laden (Strg+Umschalt+R).</div>';
        return;
      }
      await new Promise((r) => setTimeout(r, 150));
    }
    this._zeigen();
  }

  _waehlen(id) {
    if (id === this._aktiv) return;
    this._aktiv = id;
    try { localStorage.setItem("haushaltsplan_reiter", id); } catch (e) { /* egal */ }
    this.querySelectorAll(".reiter button").forEach((b) =>
      b.setAttribute("aria-selected", String(b.dataset.id === id))
    );
    this._zeigen();
    window.scrollTo({ top: 0 });
  }

  _zeigen() {
    const reiter = REITER.find((r) => r.id === this._aktiv) || REITER[0];
    this._inhalt.replaceChildren();
    for (const name of reiter.karten) {
      let karte = this._karten.get(name);
      if (!karte) {
        karte = document.createElement(name);
        // Monatskarte hat im Panel keine feste Höhe von außen
        karte.setConfig({});
        this._karten.set(name, karte);
      }
      if (this._hass) karte.hass = this._hass;
      this._inhalt.appendChild(karte);
    }
  }
}

try {
  customElements.define("haushaltsplan-panel", HaushaltsplanPanel);
} catch (e) {
  // Schon registriert (die Seite wurde ein zweites Mal ausgewertet) - kein Problem.
}
