import { isStaff } from './record-status';

/**
 * **Wohin nach der Anmeldung – EINE Antwort für alle drei Wege** (Dialog, Route, Magic Link).
 *
 * Nie «/»: dort steht seit Oktober 2026 die öffentliche Website (`website/`), und die kennt
 * keine Anmeldung. Wer dorthin geschickt wurde, war angemeldet und sah es nirgends – kein
 * Konto, kein ERP-Link. Ohne genanntes Ziel geht es darum an den **Startplatz der Rolle**:
 * ins ERP, wer dort arbeitet, sonst ins eigene Konto.
 *
 * Navigiert wird **hart** (`window.location`), nicht über den Next-Router: «/» und alle
 * Website-Seiten sind keine Next-Seiten, und `router.push` auf sie endet in einer
 * nachgelagerten Seitennavigation, die eine zweite, spätere Navigation überholt (genau so
 * landete der Login auf der Website statt im ERP).
 */
const REDIRECT_KEY = 'inexxio_login_redirect';

/** Die letzte Anmeldung galt nicht mehr – der Anmeldedialog sagt es einmal (auch nach einer harten Navigation). */
const AGAIN_KEY = 'inexxio_login_again';

export function sayLoginAgain(): void {
  try { sessionStorage.setItem(AGAIN_KEY, '1'); } catch { /* ohne Speicher fehlt nur der Satz */ }
}

/** Soll der Dialog «Bitte neu anmelden» sagen? Gefragt wird genau einmal. */
export function loginAgain(): boolean {
  try {
    const said = sessionStorage.getItem(AGAIN_KEY) === '1';
    sessionStorage.removeItem(AGAIN_KEY);
    return said;
  } catch { return false; }
}

/** Startplatz einer Rolle. */
function startPage(role: string | null | undefined): string {
  return isStaff(role) ? '/erp' : '/konto';
}

/** Gegen diese Herkunft wird ein Ziel aufgelöst – jede andere Herkunft danach ist fremd. */
const HOME = 'https://inexxio.invalid';

/**
 * Nur ein Pfad im eigenen Haus: so aufgelöst, wie der Browser ihn auflöst (`new URL`, der
 * Tabulatoren und Zeilenumbrüche entfernt und `\` als `/` liest), bleibt er auf derselben
 * Herkunft – nie eine fremde Adresse, nie zurück zur Anmeldung, nie die Startseite der Website.
 */
export function isSafeTarget(path: string | null | undefined): path is string {
  if (!path || !path.startsWith('/')) return false;
  let url: URL;
  try { url = new URL(path, HOME); } catch { return false; }
  return url.origin === HOME && url.pathname !== '/' && !/^\/login(?:\/|$)/.test(url.pathname);
}

/** Das gemerkte `?from=` für den Magic Link aufbewahren (er öffnet oft einen neuen Tab). */
export function rememberFrom(): void {
  const from = new URLSearchParams(window.location.search).get('from');
  if (isSafeTarget(from)) localStorage.setItem(REDIRECT_KEY, from);
}

/** Ziel nach der Anmeldung: `?from=` · gemerktes Ziel · Vorgabe des Aufrufers · Startplatz. */
export function loginTarget(role: string | null | undefined, fallback?: string): string {
  const from = new URLSearchParams(window.location.search).get('from');
  const saved = localStorage.getItem(REDIRECT_KEY);
  localStorage.removeItem(REDIRECT_KEY);
  return [from, saved, fallback].find(isSafeTarget) ?? startPage(role);
}

/** Läuft die Anmeldung im Rahmen der Website (gleicher Ursprung)? Dann gilt das Fenster dahinter. */
export function framed(): boolean {
  try { return window.parent !== window && window.parent.location.origin === window.location.origin; } catch { return false; }
}

/** Hart dorthin – siehe oben, warum nicht über den Router. Im Rahmen der Website (Anmelden über
 *  der Seite) geht das ganze Fenster, nicht nur der Rahmen. */
export function goTo(path: string): void {
  (framed() ? window.parent : window).location.replace(path);
}

/** **Zur Anmeldung und danach hierher zurück.** Im Rahmen der Website (das «+») geht das ganze
 *  Fenster, mit der Seite dahinter als Ziel. */
export function toLogin(replace: (path: string) => void): void {
  const { pathname, search } = (framed() ? window.parent : window).location;
  const path = `/login?from=${encodeURIComponent(pathname + search)}`;
  if (framed()) goTo(path); else replace(path);
}
