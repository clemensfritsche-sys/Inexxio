'use client';

import { useCallback, useEffect, useState } from 'react';
import { Check, Clock, CreditCard, LogIn, X } from 'lucide-react';
import type { PublicDocument as View, PublicMail as Mail } from '@/types';
import { api, ApiError, assetUrl } from '@/lib/api';
import { day } from '@/lib/when';
import meta from '@/lib/site-meta.json';
import { SignaturePad, pngDataUrl } from '@/components/erp/signature-pad';
import { onAuthChange } from '@/lib/firebase';
import { tell } from '@/lib/notice';
import { Paper, StageWord } from './paper';
import { Consent, NoteBlock } from './consent';
import css from './beleg.module.css';
import { errorText, useAction } from '@/lib/use-action';
import { useT } from '@/lib/lang';
import { formatAmount } from '@/lib/utils';

const NO_LINK = { title: 'Diesen Link gibt es nicht.', text: 'Bitte prüfen Sie den Link in unserer Mail.' };

/** Was ein Papier heisst: Art und Name. */
function titleOf(view: View): string {
  return `${view.art} ${view.name}`;
}

/** Was eine Seite heisst: ihr eines Dokument, sonst «Dokumente». */
function wordOf(mail: Mail): string {
  const [one, ...more] = mail.documents ?? [];
  if (!one) return 'Dokument';
  return more.length ? 'Dokumente' : one.art;
}

/**
 * ►►► **Die Seite einer Mail nach aussen** – EINE Seite für jeden Link aus unserer Mail. ◄◄◄
 *
 * Ein Link gehört zu einer Mail; die Seite zeigt ihre Dokumente – eins oder mehrere (dann mit
 * der Sprungleiste wie im Konto). Je Dokument, was der Server erlaubt: unterschreiben oder
 * ablehnen, wer als Unterzeichner verlangt ist. Darunter das Papier. Die Seite entscheidet nichts selbst: nach jeder
 * Handlung zeigt sie die Antwort des Servers.
 */
export function DocumentPage() {
  const [token, setToken] = useState<string | null>(null);
  const [mail, setMail] = useState<Mail | null>(null);
  const [failed, setFailed] = useState<{ title: string; text: string } | null>(null);
  // Zurück von der Kasse des Zahlungsdienstes (`?paid=1`): gebucht wird erst über seine Meldung.
  const [paid, setPaid] = useState(false);
  const t = useT();

  const load = useCallback(async (t: string) => {
    try {
      setMail(await api.publicDocument(t));
    } catch (e) {
      const status = e instanceof ApiError ? e.status : 0;
      setFailed(status === 410
        ? { title: 'Dieses Dokument ist nicht mehr verfügbar.', text: errorText(e, '') }
        : status === 404 ? NO_LINK
          : { title: 'Das Dokument lässt sich gerade nicht laden.', text: 'Bitte laden Sie die Seite in einem Moment neu.' });
    }
  }, []);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const t = params.get('t');
    setPaid(params.get('paid') === '1');
    if (!t) { setFailed(NO_LINK); return; }
    setToken(t);
    void load(t);
  }, [load]);

  useEffect(() => {
    if (!mail) return;
    const docs = mail.documents ?? [];
    document.title = `${docs.length === 1 ? titleOf(docs[0]) : wordOf(mail)} | ${meta.brand.name}`;
  }, [mail]);

  if (failed && !mail) {
    return (
      <div className={css.page}>
        <StageWord word="Dokument" />
        <div className={css.wrap}><NoteBlock {...failed} /></div>
      </div>
    );
  }
  if (!mail || !token) return <div className={`${css.page} ${css.loading}`}><StageWord word="" /></div>;
  const docs = mail.documents ?? [];
  const many = docs.length > 1;
  return (
    <div className={css.page}>
      <StageWord word={wordOf(mail)} />
      {many && (
        <nav className="kt-nav" aria-label="Dokumente">
          <div>{docs.map((d) => <a key={d.object_id} href={`#d${d.object_id}`}>{titleOf(d)}</a>)}</div>
        </nav>
      )}
      {mail.login && <LoginBlock token={token} />}
      {paid && (
        <section className={css.wrap}>
          <p className={css.noteText} role="status" style={{ textAlign: 'center', margin: '24px auto 0' }}>
            {t('Danke – die Zahlung wird verbucht.')}
          </p>
        </section>
      )}
      {docs.map((d) => (
        <article key={d.object_id} id={`d${d.object_id}`} style={many ? { scrollMarginTop: 140 } : undefined}>
          <section className={css.wrap}>
            {many && <h2 style={{ margin: '48px 0 0', textAlign: 'center', font: '600 24px/1.2 var(--font-display)' }}>{titleOf(d)}</h2>}
            <Signing token={token} view={d} person={mail.person} name={mail.person_name} onMail={setMail} />
            {!paid && <PayByCard token={token} view={d} />}
          </section>
          <Body view={d} />
        </article>
      ))}
    </div>
  );
}

/** ►► **Vertraulich** – ein Dokument dieser Mail öffnet sich erst mit der Anmeldung (mit der
 *  Adresse, an die unsere Mail ging); danach kommt man hierher zurück. ◄◄ */
function LoginBlock({ token }: { token: string }) {
  const from = `/dokument?t=${encodeURIComponent(token)}`;
  return (
    <section className={css.wrap}>
      <div className={css.note}>
        <h2 className={css.noteTitle}>Vertraulich</h2>
        <p className={css.noteText}>Bitte melden Sie sich mit der Adresse an, an die unsere Mail ging – dann sehen Sie das Dokument.</p>
        <a className={`${css.btn} ${css.main}`} href={`/login?from=${encodeURIComponent(from)}`}>
          <LogIn size={18} strokeWidth={2.25} />Anmelden
        </a>
      </div>
    </section>
  );
}

/** ►► **Unterschreiben** – dieselbe Knopfreihe; zustimmen öffnet die Fläche (oder die hinterlegte
 *  Unterschrift), Ablehnen fragt nach dem Grund. Endgültig. ◄◄ */
function Signing({ token, view, person, name, onMail }: {
  token: string; view: View; person: number | null | undefined; name: string | null | undefined;
  onMail: (m: Mail) => void;
}) {
  const [signing, setSigning] = useState(false);
  const { busy, error, run } = useAction();

  const act = (call: () => Promise<Mail>) => run(async () => { onMail(await call()); setSigning(false); });
  const actions = view.actions ?? [];
  const nr = view.object_id;
  const offer = useMine(person);
  return (
    <>
      <Signers view={view} />
      {actions.includes('sign') && !signing && (
        <Consent verb="unterschreiben" name={name} busy={busy} reason
          onAgree={() => setSigning(true)}
          onReject={(why) => act(() => api.declineDocument(token, nr, why))} />
      )}
      {actions.includes('sign') && signing && (
        <div style={{ maxWidth: 460, margin: '32px auto 0', display: 'flex', flexDirection: 'column', gap: 12 }}>
          <SignaturePad value={null} onChange={() => {}} disabled={busy} signerHint="Mit dem Finger oder der Maus unterschreiben"
            offer={offer} onSigned={(png) => act(async () => api.signDocument(token, nr, await pngDataUrl(png)))} />
          <button type="button" className={`${css.btn} ${css.quiet}`} onClick={() => setSigning(false)}>Zurück</button>
        </div>
      )}
      {error && <p className={css.err} role="alert">{error}</p>}
    </>
  );
}

// bis zum generierten Typ: `PublicDocument.pay` (E3, parallel im Backend gebaut) – offen und Währung,
// nur wenn die Rechnung offen ist und der Zahlungsdienst bereitsteht.
type Payable = View & { pay?: { open: string; currency: string } | null };

/** ►► **Mit Karte bezahlen** (E3) – die Kasse des Zahlungsdienstes über den offenen Betrag; gebucht
 *  wird erst, wenn er die Zahlung meldet. Ohne `pay` (beglichen, kein Zahlungsdienst) kein Knopf. ◄◄ */
function PayByCard({ token, view }: { token: string; view: View }) {
  const t = useT();
  const { busy, error, run } = useAction();
  const pay = (view as Payable).pay;
  if (!pay) return null;
  const go = () => run(async () => {
    const { url } = await api.payDocument(token, view.object_id);
    window.location.assign(url);
  });
  return (
    <>
      <div className={css.acts}>
        <button type="button" className={`${css.btn} ${css.main}`} disabled={busy} onClick={() => void go()}>
          <CreditCard size={18} strokeWidth={2.25} />
          {t('Mit Karte bezahlen · {betrag}', { betrag: `${pay.currency} ${formatAmount(pay.open)}` })}
        </button>
      </div>
      {error && <p className={css.err} role="alert">{error}</p>}
    </>
  );
}

/** Das Papier: A4-HTML, wie es hinausging; ein PDF oder Bild steht, wie es ist; sonst ein Knopf. */
function Body({ view }: { view: View }) {
  if (view.html) return <Paper html={view.html} label={titleOf(view)} />;
  if (!view.url) return null;
  return (
    <div className={css.wrap} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 16, marginTop: 32 }}>
      {view.mime === 'application/pdf' && (
        <iframe title={view.name} src={assetUrl(view.url)}
          style={{ width: '100%', maxWidth: 880, aspectRatio: '210 / 297', border: '1px solid var(--border-1)', background: '#fff' }} />
      )}
      {view.mime.startsWith('image/') && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={assetUrl(view.url)} alt={view.name} style={{ maxWidth: '100%', border: '1px solid var(--border-1)' }} />
      )}
      <a className={`${css.btn} ${css.quiet}`} href={assetUrl(view.url)} target="_blank" rel="noreferrer">
        {view.filename ?? 'Dokument'} öffnen
      </a>
    </div>
  );
}

/** Wer unterschreibt – und wie es steht. */
function Signers({ view }: { view: View }) {
  const list = view.signers ?? [];
  if (!list.length) return null;
  return (
    <ul style={{ listStyle: 'none', padding: 0, margin: '8px auto 0', maxWidth: 460, display: 'flex',
                 flexDirection: 'column', gap: 8, fontSize: 15 }}>
      {list.map((s) => (
        <li key={s.name} style={{ display: 'flex', alignItems: 'center', gap: 8,
          color: s.signed_at ? 'var(--success)' : s.declined_at ? 'var(--danger)' : 'var(--fg-2)' }}>
          {s.signed_at ? <Check size={16} /> : s.declined_at ? <X size={16} /> : <Clock size={16} />}
          <span style={{ color: 'var(--fg-1)' }}>{s.name}</span>
          <span>{s.signed_at ? `unterschrieben am ${day(s.signed_at)}` : s.declined_at ? 'abgelehnt' : 'ausstehend'}</span>
        </li>
      ))}
    </ul>
  );
}

/**
 * **Gilt der Link mir?** – nur dann bietet das Unterschriftsfeld die hinterlegte Unterschrift an:
 * angemeldet und dieselbe Person, für die der Link ist. Wer einen weitergeleiteten Link öffnet,
 * bekommt nie eine fremde – der Server gibt ohnehin nur die eigene heraus.
 */
function useMine(person: number | null | undefined): boolean {
  const [mine, setMine] = useState(false);
  useEffect(() => {
    if (person == null) return;
    let gone = false;
    const stop = onAuthChange((user) => {
      if (!user) { setMine(false); return; }
      api.getMe().then((me) => { if (!gone) setMine(me.object_id === person); })
        .catch(tell('Ihre Anmeldung'));
    });
    return () => { gone = true; stop(); };
  }, [person]);
  return mine;
}
