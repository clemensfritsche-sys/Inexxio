/**
 * ►►► **Das «+» auf der Website – nur für Personal.** ◄◄◄
 *
 * Wer als Mitarbeiter oder Admin angemeldet ist (`html[data-account="staff"]`, der
 * Anzeige-Cache aus scripts/early.js), sieht dasselbe «+» wie im ERP: dieselbe Wölbung aus dem rechten Rand (`lib/wave`,
 * `PLUS`), unter dem Körper mit Menü und Anrufen (in einem Fenster unter 520 px Höhe fehlt es: kein Platz).
 *
 * **Sie geht sofort auf** und zeigt eine graue Form; dahinter lädt die ERP-Seite `/erp/erfassen` in einem Rahmen – mit
 * ihrer eigenen Anmeldung und Prüfung (wer kein Personal ist, kommt dort nicht hinein). Ist sie bereit, steht sie genau
 * dort, wo die graue Form stand. Die Stecknadel zeigt von dort aus auf diese Seite (gleicher Ursprung); das Gespräch
 * läuft im Rahmen, «Neu anlegen» und «Entwurf öffnen» springen ins ERP. Wer vorher schliesst, bricht das Laden ab.
 *
 * Alle anderen sehen nichts, und die Seite lädt dafür nichts. Nur auf der Website
 * (`html[data-site]`): Konto und ERP tragen dasselbe Skript als Teil des gemeinsamen Kopfs mit –
 * dort tut es nichts (das ERP hat sein «+»).
 *
 * Gesprochen wird über `postMessage` vom selben Ursprung: `ready` (erst dann wird der Rahmen sichtbar) und `close`.
 */
import { createWave, focusBack, PLUS, type Wave } from '../../../frontend/src/lib/wave';

const FRAME_ID = 'ix-capture-frame';
const SOURCE = 'inexxio-capture';
/** So lange darf die eingebettete Seite brauchen, bis sie bereit ist – auch nach einem
 *  Kaltstart des Dienstes (der beim Start erst die Datenbank prüft). */
const READY_MS = 45_000;
/** So lange gleitet die Fläche herein – erst danach übernimmt der Rahmen. */
const GLIDE_MS = 600;

let plus: { root: HTMLElement; wave: Wave; openedAt: number } | null = null;

const icon = (d: string) => '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
  + `stroke-linecap="round" aria-hidden="true"><path d="${d}"/></svg>`;
const MARKUP = '<div data-wave-scrim></div><svg aria-hidden="true"><path data-wave-body /></svg>'
  + '<div data-wave-sheet><div class="ix-capture-wait" role="status" aria-label="Assistent wird geladen">'
  + `<i></i><i></i><div>${'<i></i>'.repeat(6)}</div><i></i></div></div>`
  + `<button type="button" data-wave-grip><span data-wave-icon>${icon('M12 5v14M5 12h14')}</span>`
  + `<span data-wave-close>${icon('M18 6 6 18M6 6l12 12')}</span></button><i class="ix-capture-tall"></i>`;

const frameOf = () => document.getElementById(FRAME_ID) as HTMLIFrameElement | null;

function drop(): void {
  frameOf()?.remove();
  document.documentElement.classList.remove('ix-capture-open', 'ix-capture-ready');
}

function load(): void {
  if (frameOf()) return;
  const frame = document.createElement('iframe');
  frame.id = FRAME_ID;
  frame.className = 'ix-capture-frame';
  frame.title = 'Assistent';
  frame.src = '/erp/erfassen';
  // Aufnehmen (Mikrofon) und Fotografieren gehen im Rahmen nur mit ausdrücklicher Erlaubnis.
  frame.allow = 'microphone; camera; screen-wake-lock';
  document.body.appendChild(frame);
  document.documentElement.classList.add('ix-capture-open');
  // Meldet sich die Seite nicht (abgemeldet, kein Netz), nicht ewig grau bleiben: ins
  // ERP – dort geht es zur Anmeldung oder es sagt, was fehlt.
  window.setTimeout(() => {
    if (frameOf() === frame && !frame.classList.contains('is-ready')) {
      plus?.wave.set(false);
      location.href = '/erp';
    }
  }, READY_MS);
}

function onMessage(e: MessageEvent): void {
  if (e.origin !== location.origin) return;
  const data = e.data as { source?: string; what?: string } | null;
  if (!data || data.source !== SOURCE) return;
  const frame = frameOf();
  // Nur unser Rahmen spricht hier – kein anderes Fenster desselben Ursprungs.
  if (!plus || !frame || e.source !== frame.contentWindow) return;
  if (data.what === 'ready') {
    window.setTimeout(() => {
      if (frameOf() !== frame) return;
      frame.classList.add('is-ready');
      document.documentElement.classList.add('ix-capture-ready');
    }, Math.max(0, plus.openedAt + GLIDE_MS - performance.now()));
  }
  if (data.what === 'close') {
    // Im Rahmen ist sie schon zurück im Rand – hier steht sie gleich dort.
    plus.wave.set(false, null, true);
    focusBack(plus.root.querySelector<HTMLElement>('[data-wave-grip]')!);
  }
}

function add(): void {
  const root = document.createElement('div');
  root.className = 'ix-capture';
  root.innerHTML = MARKUP;
  document.body.appendChild(root);
  const grip = root.querySelector<HTMLElement>('[data-wave-grip]')!;
  const tall = root.querySelector<HTMLElement>('.ix-capture-tall')!;
  const label = (open: boolean) => grip.setAttribute('aria-label', open ? 'Schliessen' : 'Assistent');
  const wave = createWave(root, {
    ...PLUS,
    // Die Höhe OHNE die Leisten des Browsers (`svh`, wie beim Menü): die Adresszeile verschiebt nichts.
    at: (h) => PLUS.at(Math.min(h, tall.offsetHeight)),
    onChange: (open) => {
      label(open);
      if (!open) { drop(); return; }
      if (plus) plus.openedAt = performance.now();
      load();
    },
  });
  label(false);
  plus = { root, wave, openedAt: 0 };
}

/** Zeigt oder entfernt das «+» je nach Anmeldezustand – auch wenn er sich später ändert. */
function sync(): void {
  const staff = document.documentElement.dataset.account === 'staff';
  if (staff && !plus) add();
  if (!staff && plus) {
    drop();
    plus.wave.destroy();
    plus.root.remove();
    plus = null;
  }
}

export function initCapture(): void {
  if (!document.documentElement.hasAttribute('data-site')) return;
  window.addEventListener('message', onMessage);
  sync();
  // Der Anmeldezustand kommt aus dem Anzeige-Cache und kann sich ändern (Anmelden, Abmelden).
  new MutationObserver(sync).observe(document.documentElement, { attributes: true, attributeFilter: ['data-account'] });
}
