'use client';

import { useEffect } from 'react';
import { api } from '@/lib/api';
import { MESSAGES_CHANGED } from '@/lib/feed';
import { notify, tell } from '@/lib/notice';

/** Wie oft das offene, sichtbare ERP fragt, ob eine neue Nachricht da ist. */
const SYNC_MS = 60_000;

/**
 * ►►► **Das offene ERP fragt nur, ob etwas Neues da ist** (`GET …/messages/latest`) – abgeglichen
 * wird ohne Browser (Gmails Meldung, der Takt als Netz). Neues meldet sich über `MESSAGES_CHANGED`
 * wie jede andere Änderung. Dazu die Rückkehr von Google nach «Postfach verbinden» (`?mail=`):
 * ein Satz in der einen Meldezeile (`lib/notice`), bis er geschlossen wird. ◄◄◄
 */
export function useMailSync(staff: boolean): void {
  useEffect(() => {
    if (!staff) return;
    // Die jüngste Nachricht, die die Oberfläche kennt – steigt sie, ist etwas Neues da.
    let seen = 0;
    const tick = () => {
      if (document.hidden) return;
      api.latestMessage().then((r) => {
        const fresh = seen > 0 && r.latest > seen;
        seen = Math.max(seen, r.latest);
        if (fresh) window.dispatchEvent(new Event(MESSAGES_CHANGED));
      }).catch(tell('Postfach', 'Nicht abgefragt'));
    };
    tick();
    const t = setInterval(tick, SYNC_MS);
    return () => clearInterval(t);
  }, [staff]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const note = params.get('mail');
    if (!note) return;
    if (note === 'ok') notify('Postfach verbunden – neue Mails erscheinen ab jetzt im Verlauf.', Date.now(), { sticky: true, tone: 'info' });
    else notify(note, Date.now(), { sticky: true });
    params.delete('mail');
    const rest = params.toString();
    window.history.replaceState(null, '', `${window.location.pathname}${rest ? `?${rest}` : ''}`);
  }, []);
}
