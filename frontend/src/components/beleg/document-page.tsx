'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { Ban, Check, Clock, CreditCard, Handshake, LogIn, Undo2, X } from 'lucide-react';
import type { PublicDocument as View, PublicMail as Mail } from '@/types';
import { api, ApiError, assetUrl } from '@/lib/api';
import { day, whenTitle } from '@/lib/when';
import meta from '@/lib/site-meta.json';
import { SignaturePad, pngDataUrl } from '@/components/erp/signature-pad';
import { onAuthChange } from '@/lib/firebase';
import { tell } from '@/lib/notice';
import { Paper, StageWord } from './paper';
import { PdfPages } from './pdf-pages';
import { Consent, NoteBlock } from './consent';
import css from './beleg.module.css';
import { errorText, useAction } from '@/lib/use-action';
import { currentLang, useT } from '@/lib/lang';
import { formatAmount } from '@/lib/utils';
import { Field } from '@/components/form/field';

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
  // Zurück vom Zahlfeld (`?bezahlt=<Rechnung>&sitzung=<Kennung>`): der Stand. Ist sie bezahlt, bucht der
  // Server sie dabei, falls die Meldung des Dienstes noch nicht da war.
  const [back, setBack] = useState<Back | null>(null);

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
    if (!t) { setFailed(NO_LINK); return; }
    setToken(t);
    void load(t);
    const nr = Number(params.get('bezahlt'));
    if (!nr) return;
    const session = params.get('sitzung');
    // Ohne Kennung: die frühere Bezahlseite kam nur nach dem Bezahlen hierher zurück.
    if (!session) { setBack({ nr, state: 'pending' }); return; }
    api.payState(t, nr, session).then(({ state }) => setBack({ nr, state }))
      .catch(() => setBack({ nr, state: 'unknown' }));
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
      {back && <Returned back={back} />}
      {docs.map((d) => (
        <article key={d.object_id} id={`d${d.object_id}`} style={many ? { scrollMarginTop: 140 } : undefined}>
          <section className={css.wrap}>
            {many && <h2 style={{ margin: '48px 0 0', textAlign: 'center', font: '600 24px/1.2 var(--font-display)' }}>{titleOf(d)}</h2>}
            <Signing token={token} view={d} person={mail.person} name={mail.person_name} onMail={setMail} />
            {(back?.nr !== d.object_id || back.state === 'open') && <PayByCard token={token} view={d} />}
            <AcceptOffer token={token} view={d} name={mail.person_name} onMail={setMail} />
            <CreditNote view={d} />
          </section>
          <Body view={d} />
        </article>
      ))}
    </div>
  );
}

/**
 * **Was nach einer Gutschrift noch offen ist** (R1 Punkt 7) – oder «Ersetzt durch die Rechnung …» – der Satz des Servers (`credits.credit_note`), wie er
 * ist: er sagt selbst, ob der Zahlteil der Gutschrift gilt; ohne Satz nichts.
 */
function CreditNote({ view }: { view: View }) {
  if (!view.credit_note) return null;
  return (
    <p className={css.noteText} role="note" style={{ textAlign: 'center', margin: '32px auto 0', maxWidth: 560 }}>
      {view.credit_note}
    </p>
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

/** Zurück vom Zahlfeld: welche Rechnung und wie es steht (`unknown`: der Stand liess sich nicht lesen). */
type Reason = 'price' | 'date' | 'competitor' | 'postponed' | 'other';
type Back = { nr: number; state: 'paid' | 'pending' | 'open' | 'unknown' };

/** ►► **Nach dem Bezahlen** – der Stand beim Zahlungsdienst, in einem Satz. Gebucht hat der Server: durch die
 *  Meldung des Dienstes (Webhook) oder eben bei dieser Rückkehr, genau einmal. ◄◄ */
function Returned({ back }: { back: Back }) {
  const t = useT();
  const said = {
    paid: t('Danke – die Zahlung ist eingegangen und wird verbucht.'),
    pending: t('Danke – die Zahlung wird verbucht, sobald sie bestätigt ist.'),
    open: t('Die Zahlung ist nicht abgeschlossen.'),
    unknown: t('Der Stand der Zahlung lässt sich gerade nicht lesen. Bitte laden Sie die Seite in einem Moment neu.'),
  }[back.state];
  const done = back.state === 'paid' || back.state === 'pending';
  return (
    <section className={css.wrap}>
      <p className={css.noteText} role="status" style={{ textAlign: 'center', margin: '24px auto 0', display: 'flex',
        alignItems: 'center', justifyContent: 'center', gap: 8, color: done ? 'var(--success)' : undefined }}>
        {done && <Check size={18} strokeWidth={2.25} />}{said}
      </p>
    </section>
  );
}

/** Ein Zahlfeld je Seite – der Dienst erlaubt nur eines; ein neues schliesst das offene (`close`). */
let openField: { close: () => void } | null = null;

/**
 * ►► **Mit Karte bezahlen** (E3, eingebettet) – ein Klick holt die Bezahlung vom Server (offener Betrag,
 * Währung der Rechnung), lädt erst dann Stripe.js und setzt das Zahlfeld **unter den Knopf**: der Kunde
 * bleibt auf unserer Seite. Nach dem Bezahlen kommt er mit `?bezahlt=…&sitzung=…` zurück (`Returned`);
 * gebucht wird am Server, was beim Dienst bezahlt ist. Ohne `pay` (beglichen, kein Zahlungsdienst) nichts. ◄◄
 */
function PayByCard({ token, view }: { token: string; view: View }) {
  const t = useT();
  const { busy, error, run } = useAction();
  const box = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState(false);
  const field = useRef<{ destroy: () => void } | null>(null);

  const close = useCallback(() => {
    field.current?.destroy();
    field.current = null;
    setShown(false);
  }, []);
  useEffect(() => () => { field.current?.destroy(); }, []);

  const pay = view.pay;
  if (!pay) return null;
  const open = () => run(async () => {
    openField?.close();
    const { client_secret: secret, publishable_key: key } = await api.payDocument(token, view.object_id, currentLang());
    const { loadStripe } = await import('@stripe/stripe-js');
    const stripe = await loadStripe(key);
    if (!stripe || !box.current) throw new Error(t('Das Zahlfeld lässt sich gerade nicht laden. Bitte versuchen Sie es in einem Moment erneut.'));
    const checkout = await stripe.createEmbeddedCheckoutPage({ fetchClientSecret: () => Promise.resolve(secret) });
    checkout.mount(box.current);
    field.current = checkout;
    openField = { close };
    setShown(true);
  });
  return (
    <>
      {!shown && (
        <div className={css.acts}>
          <button type="button" className={`${css.btn} ${css.main}`} disabled={busy} onClick={() => void open()}>
            <CreditCard size={18} strokeWidth={2.25} />
            {t('Mit Karte bezahlen: {betrag}', { betrag: `${pay.currency} ${formatAmount(pay.open)}` })}
          </button>
        </div>
      )}
      <div ref={box} className={css.checkout} role="region" aria-label={t('Zahlfeld')} />
      {shown && (
        <div className={css.acts}>
          <button type="button" className={`${css.btn} ${css.quiet}`} onClick={close}>{t('Abbrechen')}</button>
        </div>
      )}
      {error && <p className={css.err} role="alert">{error}</p>}
    </>
  );
}

/** Warum sich eine Offerte nicht annehmen lässt – in der Sprache der Seite (der Satz des ERP ist deutsch). */
function useOfferWhy() {
  const t = useT();
  return (o: NonNullable<View['offer']>): string => {
    if (o.state === 'superseded') {
      return o.replaced_by
        ? t('Diese Offerte ist ersetzt durch die Offerte {neu}.', { neu: o.replaced_by })
        : t('Diese Offerte ist durch eine neuere ersetzt.');
    }
    if (o.state === 'expired') return t('Diese Offerte ist am {tag} abgelaufen.', { tag: day(o.valid_until) });
    return t('Diese Offerte gilt nicht mehr – sie wird neu gestellt.');
  };
}

/**
 * ►► **Offerte annehmen** (E4) – mit dem eigenen Namen, darunter das Total wie auf dem Papier (mit Steuer) und direkt
 * daran der Knopf «Zahlungspflichtig annehmen» (Richtlinie 2011/83/EU Art. 8 Abs. 2). Danach «Angenommen von … am …». Lässt sie sich nicht annehmen (ersetzt,
 * abgelaufen, verändert), steht der Grund mit dem Telefon. Ohne `offer` (kein Angebot) nichts. ◄◄
 */
function AcceptOffer({ token, view, name, onMail }: {
  token: string; view: View; name: string | null | undefined; onMail: (m: Mail) => void;
}) {
  const t = useT();
  const why = useOfferWhy();
  const [who, setWho] = useState(name ?? '');
  const { busy, error, run } = useAction();
  const o = view.offer;
  if (!o) return null;
  const sum = `${o.currency} ${formatAmount(o.gross)}`;
  if (o.state === 'accepted') {
    return (
      <>
        <p className={css.noteText} role="status" style={{ textAlign: 'center', margin: '32px auto 0', display: 'flex',
          alignItems: 'center', justifyContent: 'center', gap: 8, color: 'var(--success)' }}>
          <Check size={18} strokeWidth={2.25} />
          {t('Angenommen von {name} am {tag}', { name: o.accepted_by ?? '', tag: day(o.accepted_at) })}
        </p>
        <Withdraw token={token} view={view} onMail={onMail} />
      </>
    );
  }
  if (o.state === 'rejected') {
    return (
      <p className={css.noteText} role="status" style={{ textAlign: 'center', margin: '32px auto 0', display: 'flex',
        alignItems: 'center', justifyContent: 'center', gap: 8 }}>
        <Ban size={18} strokeWidth={2.25} />
        {t('Abgelehnt von {name} am {tag}', { name: o.rejected_by ?? '', tag: day(o.rejected_at) })}
      </p>
    );
  }
  if (o.state !== 'open') {
    return (
      <>
        <div className={css.note}>
          <h2 className={css.noteTitle}>{why(o)}</h2>
          {o.phone && (
            <p className={css.noteText}>
              {t('Bitte rufen Sie uns an:')} <a href={`tel:${o.phone.replace(/\s/g, '')}`} style={{ color: 'inherit' }}>{o.phone}</a>
            </p>
          )}
        </div>
        {o.may_reject && <RejectOffer token={token} view={view} name={name} onMail={onMail} />}
      </>
    );
  }
  if (o.staff) {
    // Der Satz kommt vom Server und ist deutsch – ihn liest nur, wer im ERP arbeitet.
    return (
      <div className={css.note}>
        <p className={css.noteText}>{o.staff}</p>
        <p className={css.noteText}><a href={`/erp?open=${o.order}`} className={css.link}>Auftrag öffnen</a></p>
      </div>
    );
  }
  const accept = () => run(async () => { onMail(await api.acceptDocument(token, view.object_id, who.trim())); });
  return (
    <div style={{ maxWidth: 460, margin: '40px auto 0', display: 'flex', flexDirection: 'column', gap: 16 }}>
      <p className={css.noteText} style={{ textAlign: 'center' }}>
        {t('Mit Ihrem Namen nehmen Sie die Offerte {nr} an.', { nr: o.number })}
        {' '}{t('Gültig bis {tag}.', { tag: day(o.valid_until) })}
      </p>
      <Field name="name" label={t('Ihr Name')} value={who} onChange={setWho} maxLength={200} required
        autoComplete="name" onEnter={() => { if (who.trim()) void accept(); }} />
      <p className={`${css.total} ix-tnum`}><span>{t('Total')}</span><span>{sum}</span></p>
      <button type="button" className={`${css.btn} ${css.agree} ${css.pledge}`} disabled={busy || !who.trim()} onClick={() => void accept()}>
        <Handshake size={18} strokeWidth={2.25} />{t('Zahlungspflichtig annehmen')}
      </button>
      {error && <p className={css.err} role="alert">{error}</p>}
      {o.may_reject && <RejectOffer token={token} view={view} name={who || name} onMail={onMail} />}
    </div>
  );
}

/**
 * ►► **«Vertrag widerrufen»** (Richtlinie 2011/83/EU Art. 11a) – solange der Server es sagt (`withdrawal.may`), gut
 * sichtbar unter der Zusage: Name, die Erklärung im Wortlaut, wohin die Bestätigung geht, dann «Widerruf bestätigen».
 * Danach, wann er einging. Es gibt keinen Grund anzugeben und nichts, was davon abhält. ◄◄
 */
function Withdraw({ token, view, onMail }: { token: string; view: View; onMail: (m: Mail) => void }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const w = view.offer?.withdrawal;
  const [who, setWho] = useState(view.offer?.accepted_by ?? '');
  const { busy, error, run } = useAction();
  if (!w) return null;
  if (w.at) {
    return (
      <div className={css.note} role="status">
        <p className={css.noteText}>
          {t('Der Widerruf von {name} ist eingegangen: {zeit}.', { name: w.by ?? '', zeit: whenTitle(w.at) ?? '' })}
          {w.mail_to && <>{' '}{t('Die Bestätigung geht an {adresse}.', { adresse: w.mail_to })}</>}
        </p>
      </div>
    );
  }
  if (!open) {
    return (
      <div className={css.acts}>
        <button type="button" className={`${css.btn} ${css.neutral}`} onClick={() => setOpen(true)}>
          <Undo2 size={18} strokeWidth={2.25} />{t('Vertrag widerrufen')}
        </button>
      </div>
    );
  }
  const lang = currentLang();
  const send = () => run(async () => {
    onMail(await api.withdrawDocument(token, view.object_id, { name: who.trim(), lang }));
  });
  return (
    <div style={{ maxWidth: 460, margin: '32px auto 0', display: 'flex', flexDirection: 'column', gap: 16 }}>
      <p className={css.noteText} style={{ textAlign: 'center' }}>«{w.statement[lang] ?? w.statement.de}»</p>
      <Field name="withdraw_name" label={t('Ihr Name')} value={who} onChange={setWho} maxLength={200} required
        autoComplete="name" />
      {w.mail_to && (
        <p className={css.noteText} style={{ textAlign: 'center' }}>
          {t('Die Bestätigung geht an {adresse}.', { adresse: w.mail_to })}
        </p>
      )}
      <button type="button" className={`${css.btn} ${css.main}`} disabled={busy || !who.trim()} onClick={() => void send()}>
        <Undo2 size={18} strokeWidth={2.25} />{t('Widerruf bestätigen')}
      </button>
      <button type="button" className={`${css.btn} ${css.quiet}`} disabled={busy} onClick={() => setOpen(false)}>
        {t('Abbrechen')}
      </button>
      {error && <p className={css.err} role="alert">{error}</p>}
    </div>
  );
}

/** Die Gründe einer Ablehnung in der Sprache der Seite – der Schlüssel kommt vom Server (`reasons`). */
function useReasonWords(): Record<string, string> {
  const t = useT();
  return {
    price: t('Preis'), date: t('Termin'), competitor: t('Anderer Anbieter'), postponed: t('Verschoben'),
    other: t('Anderer Grund'),
  };
}

/**
 * ►► **Offerte ablehnen** (D5) – leise unter dem Annehmen, ein Textlink (R1): erst ein Klick öffnet Name, den freiwilligen Grund
 * und einen Satz dazu. Danach «Abgelehnt von … am …»; bei uns wird daraus eine offene Nachricht. ◄◄
 */
function RejectOffer({ token, view, name, onMail }: {
  token: string; view: View; name: string | null | undefined; onMail: (m: Mail) => void;
}) {
  const t = useT();
  const words = useReasonWords();
  const [open, setOpen] = useState(false);
  const [who, setWho] = useState(name ?? '');
  const [reason, setReason] = useState<string | null>(null);
  const [note, setNote] = useState('');
  const { busy, error, run } = useAction();
  const o = view.offer;
  if (!o) return null;
  if (!open) {
    return (
      <div style={{ textAlign: 'center', marginTop: 24 }}>
        <button type="button" className={css.link} onClick={() => setOpen(true)}>{t('Offerte ablehnen')}</button>
      </div>
    );
  }
  const reject = () => run(async () => {
    onMail(await api.rejectDocument(token, view.object_id, { name: who.trim(), reason: (reason || null) as Reason | null, note: note.trim() || null }));
  });
  return (
    <div style={{ maxWidth: 460, margin: '24px auto 0', display: 'flex', flexDirection: 'column', gap: 12 }}>
      <p className={css.noteText} style={{ textAlign: 'center' }}>
        {t('Schade. Wenn Sie mögen, sagen Sie uns warum – freiwillig.')}
      </p>
      <Field name="reject_name" label={t('Ihr Name')} value={who} onChange={setWho} maxLength={200} required autoComplete="name" />
      <div role="group" aria-label={t('Grund')} style={{ display: 'flex', flexWrap: 'wrap', gap: 8, justifyContent: 'center' }}>
        {(o.reasons ?? []).map((k) => (
          <button key={k} type="button" className={css.pick} aria-pressed={reason === k}
            onClick={() => setReason(reason === k ? null : k)}>
            {reason === k && <Check size={16} strokeWidth={2.5} aria-hidden />}{words[k] ?? k}
          </button>
        ))}
      </div>
      <Field name="reject_note" label={t('Ein Satz dazu (freiwillig)')} value={note} onChange={setNote} maxLength={500} rows={2} />
      <button type="button" className={`${css.btn} ${css.neutral}`} disabled={busy || !who.trim()} onClick={() => void reject()}>
        <Ban size={18} strokeWidth={2.25} />{t('Offerte ablehnen')}
      </button>
      {error && <p className={css.err} role="alert">{error}</p>}
    </div>
  );
}

/** Das Papier: A4-HTML, wie es hinausging; ein PDF Seite für Seite, ein Bild, wie es ist; sonst ein Knopf. */
function Body({ view }: { view: View }) {
  const t = useT();
  if (view.html) {
    return <Paper html={view.html} label={titleOf(view)} pdf={view.pdf_url} payable={!view.replaced}
      bank={!!view.pay && view.html.includes('class="slip"')} />;
  }
  if (!view.url) return null;
  if (view.mime === 'application/pdf') {
    return (
      <div className={css.wrap} style={{ marginTop: 32 }}>
        <PdfPages url={assetUrl(view.url)} name={view.filename ?? view.art} label={titleOf(view)} />
      </div>
    );
  }
  return (
    <div className={css.wrap} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 16, marginTop: 32 }}>
      {/^image\/(jpeg|png|webp|gif|svg\+xml|avif)$/.test(view.mime) && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={assetUrl(view.url)} alt={view.name} style={{ maxWidth: '100%', border: '1px solid var(--border-1)' }} />
      )}
      <a className={`${css.btn} ${css.quiet} ${css.pdfOpen}`} href={assetUrl(view.url)} target="_blank" rel="noreferrer">
        <span>{t('{name} öffnen', { name: view.filename ?? view.art })}</span>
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
