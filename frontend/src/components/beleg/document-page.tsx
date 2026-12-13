'use client';

import { useCallback, useEffect, useState } from 'react';
import { Check, Clock, LogIn, X } from 'lucide-react';
import type { Deal, PublicDocument as View, PublicMail as Mail } from '@/types';
import { api, ApiError, assetUrl } from '@/lib/api';
import { day } from '@/lib/when';
import meta from '@/lib/site-meta.json';
import { SignaturePad, pngDataUrl } from '@/components/erp/signature-pad';
import { onAuthChange } from '@/lib/firebase';
import { tell } from '@/lib/notice';
import { PayOnline } from '@/components/erp/pay-online';
import { Paper, StageWord } from './paper';
import { Stations } from './stations';
import { Consent, NoteBlock, PayButton } from './deal';
import css from './beleg.module.css';
import { errorText, useAction } from '@/lib/use-action';

/** Nach einer Kartenzahlung: so oft und so lange fragen wir nach, ob sie gebucht ist. */
const POLL_TRIES = 6;
const POLL_MS = 3000;

const NO_LINK = { title: 'Diesen Link gibt es nicht.', text: 'Bitte prüfen Sie den Link in unserer Mail.' };

/** Der Link der Seite in der Adresszeile – `?t=` ist alles, was sie braucht. */
function setUrlToken(token: string) {
  window.history.replaceState(null, '', `${window.location.pathname}?t=${encodeURIComponent(token)}`);
}

/** Was ein Papier heisst: bei einem Beleg Wort und Nummer, sonst Art und Name. */
function titleOf(view: View): string {
  const d = view.deal;
  return d ? `${d.word}${d.number ? ` ${d.number}` : ''}` : `${view.art} ${view.name}`;
}

/** Was eine Seite heisst: ihr eines Dokument, sonst «Dokumente». */
function wordOf(mail: Mail): string {
  const [one, ...more] = mail.documents ?? [];
  if (!one) return 'Dokument';
  return more.length ? 'Dokumente' : (one.deal?.word ?? one.art);
}

/**
 * ►►► **Die Seite einer Mail nach aussen** – EINE Seite für jeden Link aus unserer Mail. ◄◄◄
 *
 * Ein Link gehört zu einer Mail; die Seite zeigt ihre Dokumente – eins oder mehrere (dann mit
 * der Sprungleiste wie im Konto). Je Dokument, was der Server erlaubt: unterschreiben oder
 * ablehnen, wer als Unterzeichner verlangt ist; ist es ein **Papier eines Belegs** (`deal`), der
 * Weg in Stationen und die Handlungen (annehmen, ablehnen nur die Partei; bezahlen jeder) oder
 * statt ihrer ein Satz. Darunter das Papier. Die Seite entscheidet nichts selbst: nach jeder
 * Handlung zeigt sie die Antwort des Servers.
 */
export function DocumentPage() {
  const [token, setToken] = useState<string | null>(null);
  const [mail, setMail] = useState<Mail | null>(null);
  const [failed, setFailed] = useState<{ title: string; text: string } | null>(null);
  const [paid, setPaid] = useState(false);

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

  // Kehrt eine Zahlung vom Dienst zurück (TWINT u. a.), steht dessen Antwort dabei.
  useEffect(() => {
    const q = new URLSearchParams(window.location.search);
    const t = q.get('t');
    if (!t) { setFailed(NO_LINK); return; }
    setToken(t);
    if (q.get('redirect_status') === 'succeeded') setPaid(true);
    if (q.has('redirect_status') || q.has('payment_intent')) setUrlToken(t);
    void load(t);
  }, [load]);

  // Gebucht wird vom Webhook, nicht von diesem Browser – also ein paar Mal nachfragen.
  useEffect(() => {
    if (!paid || !token) return;
    let tries = 0;
    const id = window.setInterval(async () => {
      tries += 1;
      try {
        const m = await api.publicDocument(token);
        setMail(m);
        if (!(m.documents ?? []).some((d) => (d.deal?.actions ?? []).includes('pay_online'))) window.clearInterval(id);
      } catch { /* der nächste Versuch */ }
      if (tries >= POLL_TRIES) window.clearInterval(id);
    }, POLL_MS);
    return () => window.clearInterval(id);
  }, [paid, token]);

  useEffect(() => {
    if (!mail) return;
    const docs = mail.documents ?? [];
    document.title = `${docs.length === 1 ? titleOf(docs[0]) : wordOf(mail)} | ${meta.brand.name}`;
  }, [mail]);

  if (failed && !mail) {
    return (
      <div className={css.page}>
        <StageWord word="Dokument" />
        <div className={css.wrap}><NoteBlock note={{ kind: 'error', ...failed }} /></div>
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
      {docs.map((d) => (
        <article key={d.object_id} id={`d${d.object_id}`} style={many ? { scrollMarginTop: 140 } : undefined}>
          <section className={css.wrap}>
            {many && <h2 style={{ margin: '48px 0 0', textAlign: 'center', font: '600 24px/1.2 var(--font-display)' }}>{titleOf(d)}</h2>}
            {d.deal && (
              <DealSection token={token} nr={d.object_id} deal={d.deal} paid={paid} onPaid={() => setPaid(true)}
                name={mail.person_name} onMail={setMail} reload={() => load(token)} />
            )}
            <Signing token={token} view={d} person={mail.person} name={mail.person_name} onMail={setMail} />
          </section>
          <Body view={d} />
        </article>
      ))}
    </div>
  );
}

/** ►► **Der Vorgang eines Belegs** – Stationen, die eine Knopfreihe der Partei oder ein Satz, Bezahlen. ◄◄ */
function DealSection({ token, nr, deal, paid, name, onPaid, onMail, reload }: {
  token: string;
  nr: number;
  deal: Deal;
  paid: boolean;
  name: string | null | undefined;
  onPaid: () => void;
  onMail: (m: Mail) => void;
  reload: () => void;
}) {
  const { busy, error, run } = useAction();
  const [paying, setPaying] = useState(false);

  const act = (call: () => Promise<Mail>) => run(async () => onMail(await call()), () => reload());
  // Stabil je Link und Dokument – `PayOnline` bereitet bei jeder neuen Funktion neu vor.
  const prepare = useCallback(() => api.prepareDocumentPayment(token, nr), [token, nr]);
  const done = useCallback(() => { setPaying(false); onPaid(); }, [onPaid]);
  const close = useCallback(() => setPaying(false), []);

  const actions = deal.actions ?? [];
  const stations = deal.note?.kind === 'cancelled' ? [] : (deal.stations ?? []);
  const canPay = actions.includes('pay_online') && !paid;
  return (
    <>
      {stations.length > 0 && <Stations stations={stations} />}
      {deal.note ? <NoteBlock note={deal.note} /> : actions.includes('agree') && (
        <Consent verb="zahlungspflichtig annehmen" name={name} busy={busy}
          onAgree={() => act(() => api.agreeDocument(token, nr))}
          onReject={() => act(() => api.rejectDocument(token, nr))} />
      )}
      {!deal.note && canPay && !paying && <PayButton onPay={() => setPaying(true)} />}
      {error && <p className={css.err} role="alert">{error}</p>}
      {paying && canPay && (
        <div className={css.pay}>
          <PayOnline orderObjectId={0} stepId={0} prepare={prepare} label="Mit Karte bezahlen"
            onDone={done} onClose={close} />
        </div>
      )}
      {paid && actions.includes('pay_online') && (
        <p className={css.paid} role="status">
          <Check size={18} strokeWidth={2.25} />
          Zahlung ausgeführt – gebucht wird, sobald sie bestätigt ist.
        </p>
      )}
    </>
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
