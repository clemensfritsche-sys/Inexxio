/**
 * Die Website-Statistik (Backend `services/site_stats`) – jede Seite meldet sich selbst.
 *
 * - Ohne Cookie und ohne Speicher im Browser: jede Meldung ist ein kurzer `sendBeacon` an
 *   `/api/v1/public/page`; den Besuch erkennt der Server für einen Tag, ohne die IP zu speichern.
 * - Gemeldet wird nur, was die Frage «Was bringt Anfragen?» braucht: die Ansicht (mit Herkunft und
 *   Kampagne der Adresse) und ein Klick auf Telefon, Mail oder Route. Die Anfrage zählt
 *   der Server.
 * - Nur auf der Website (`html[data-site]`) – Kopf und Fuss reisen mit ins ERP, die Statistik nicht.
 *   Wer als Personal angemeldet ist (`html[data-account="staff"]`), zählt nicht.
 */
const URL_ = '/api/v1/public/page';

type Hit = { k: string; r?: string; h?: string; q?: string };

function counts(): boolean {
  const root = document.documentElement;
  return root.hasAttribute('data-site') && root.dataset.account !== 'staff'
    // «Ihre Bestellung» trägt den Schlüssel des Kunden in der Adresse – sie zählt nie.
    && !['t', 'geraet'].some((k) => new URLSearchParams(location.search).has(k))
    // Die Geräteseite trägt den Code vom Schild in der Adresse.
    && !document.querySelector('[data-uncounted]')
    && !/^(localhost|127\.|\[::1\])/.test(location.hostname);
}

function send(hit: Hit): void {
  if (!counts()) return;
  const body = JSON.stringify({ ...hit, p: location.pathname });
  try {
    if (navigator.sendBeacon?.(URL_, body)) return;
  } catch { /* weiter mit fetch */ }
  fetch(URL_, { method: 'POST', body, keepalive: true, credentials: 'omit' }).catch(() => undefined);
}

function view(): void {
  send({ k: 'view', r: document.referrer, h: location.hostname, q: location.search });
}

function clicks(): void {
  document.addEventListener('click', (e) => {
    const a = (e.target as Element | null)?.closest?.('a[href]') as HTMLAnchorElement | null;
    if (!a) return;
    const href = a.getAttribute('href') ?? '';
    if (href.startsWith('tel:')) send({ k: 'call' });
    else if (href.startsWith('mailto:')) send({ k: 'mail' });
    else if (/google\.[a-z.]+\/maps|maps\.google\.|maps\.apple\.com|goo\.gl\/maps/.test(href)) send({ k: 'route' });
  }, { capture: true });
}

export function initStats(): void {
  if (!counts()) return;
  view();
  clicks();
  // Zurück aus dem Verlauf (bfcache) ist eine neue Ansicht.
  addEventListener('pageshow', (e) => { if ((e as PageTransitionEvent).persisted) view(); });
}
