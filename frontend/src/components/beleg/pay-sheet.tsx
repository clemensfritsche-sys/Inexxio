'use client';

import { useEffect, useId, useRef, useState } from 'react';
import { Lock, X } from 'lucide-react';
import type { StripeCheckoutConfirmResult } from '@stripe/stripe-js';
import { Field } from '@/components/form/field';
import { api } from '@/lib/api';
import { currentLang, useT } from '@/lib/lang';
import { openPayField, type PayField } from '@/lib/pay-field';
import { useAction } from '@/lib/use-action';
import { useDialog } from '@/lib/use-dialog';
import { usePullDown } from '@/lib/use-pull-down';
import { useVisualFrame } from '@/lib/use-visual-frame';
import doc from './beleg.module.css';
import css from './pay-sheet.module.css';

export type PayState = 'paid' | 'pending' | 'open' | 'unknown';

/** Der Knopf, in dem eine Karte steckt: sie hebt sich heraus, sobald man ihn berührt. */
export function CardButton({ sum, open, onClick }: { sum: string; open: boolean; onClick: () => void }) {
  const t = useT();
  return (
    <div className={doc.acts}>
      <button type="button" className={`${css.pay} ${open ? css.out : ''}`} aria-haspopup="dialog" onClick={onClick}>
        <span>{t('Mit Karte bezahlen')}</span>
        <strong>{sum}</strong>
        <i aria-hidden />
      </button>
    </div>
  );
}

/** Steht die Seite hinter dem Blatt still (nur am Handy – am Computer spränge sie um die Breite des Rollbalkens). */
function useStillPage(): void {
  useEffect(() => {
    if (!window.matchMedia('(max-width: 640px)').matches) return undefined;
    const page = document.documentElement;
    const before = page.style.overflow;
    page.style.overflow = 'hidden';
    return () => { page.style.overflow = before; };
  }, []);
}

/** Das Zahlfeld laden und einsetzen: oben Apple Pay und Google Pay, wo das Gerät sie kennt, darunter die übrigen Zahlarten. */
function usePayField(token: string, nr: number, onWallet: (event: never) => void) {
  const t = useT();
  const { error, run } = useAction();
  const wallets = useRef<HTMLDivElement>(null);
  const methods = useRef<HTMLDivElement>(null);
  const [field, setField] = useState<PayField | null>(null);
  const [ready, setReady] = useState(false);
  const [quick, setQuick] = useState(false);
  const wallet = useRef(onWallet);
  wallet.current = onWallet;

  useEffect(() => {
    let gone = false;
    const undo: (() => void)[] = [];
    const trouble = t('Das Zahlfeld lässt sich gerade nicht laden. Bitte versuchen Sie es in einem Moment erneut.');
    void run(async () => {
      const got = await openPayField(token, nr, currentLang(), trouble);
      if (gone || !wallets.current || !methods.current) return;
      const express = got.sdk.createExpressCheckoutElement({
        buttonHeight: 50, buttonTheme: { applePay: 'black', googlePay: 'black' },
        buttonType: { applePay: 'plain', googlePay: 'plain' }, layout: { maxColumns: 2, maxRows: 1, overflow: 'auto' },
        paymentMethodOrder: ['applePay', 'googlePay'],
        paymentMethods: { applePay: 'auto', googlePay: 'auto', link: 'never', amazonPay: 'never', paypal: 'never', klarna: 'never' },
      });
      express.on('ready', (e) => {
        const has = e.availablePaymentMethods;
        setQuick(!!has && (has.applePay || has.googlePay));
      });
      express.on('confirm', (e) => wallet.current(e as never));
      const pay = got.sdk.createPaymentElement({
        layout: { type: 'accordion', defaultCollapsed: false, radios: 'never', spacedAccordionItems: true },
        paymentMethodOrder: ['card', 'twint'], wallets: { applePay: 'never', googlePay: 'never', link: 'never' },
      });
      undo.push(() => express.destroy(), () => pay.destroy());
      await new Promise<void>((done, fail) => {
        pay.on('ready', () => done());
        pay.on('loaderror', () => fail(new Error(trouble)));
        undo.push(done);
        express.mount(wallets.current!);
        pay.mount(methods.current!);
      });
      if (gone) return;
      setField(got);
      setReady(true);
    });
    return () => { gone = true; undo.forEach((f) => f()); };
  }, [token, nr, run, t]);
  return { wallets, methods, field, ready, quick, error };
}

/**
 * ►►► **Das Zahlblatt** – am Handy ein Blatt von unten, das sich nach unten wegziehen lässt, am Computer ein Fenster in der
 * Mitte. ◄◄◄ Dahinter steht die Rechnung. Die Zahlarten und ihre Zeichen (Apple Pay, Google Pay, TWINT, Karte) zeichnet der
 * Dienst selbst (Stripe Elements), in unseren Farben. Karte und Apple Pay bleiben auf der Seite; TWINT und manche Bank wechseln
 * in ihre App und kommen mit `?bezahlt=…&sitzung=…` zurück.
 *
 * Während bezahlt wird, lässt es sich nicht schliessen. `onPaid` bekommt den Stand vom Server – er liest ihn beim Dienst und
 * bucht dabei, was der Webhook noch nicht gebucht hat.
 */
export function PaySheet({ token, nr, sum, title, onClose, onPaid }: {
  token: string; nr: number; sum: string; title: string; onClose: () => void; onPaid: (state: PayState) => void;
}) {
  const t = useT();
  const id = useId();
  const { busy, error, run } = useAction();
  const [mail, setMail] = useState('');
  const scrim = useRef<HTMLDivElement>(null);
  const head = useRef<HTMLDivElement>(null);
  const close = busy ? undefined : onClose;
  const { ref: sheet, onKeyDown } = useDialog(close, { focus: 'self' });
  usePullDown(head, () => sheet.current, close, !busy);
  useVisualFrame(scrim, true);
  useStillPage();

  const finish = (confirm: (f: PayField) => Promise<StripeCheckoutConfirmResult>) => run(async () => {
    if (!field) return;
    const done = await confirm(field);
    if (done.type === 'error') throw new Error(done.error.message);
    // Bezahlt ist bezahlt: antwortet unser Server jetzt nicht, bucht die Meldung des Dienstes.
    const { state } = await api.payState(token, nr, done.session.id).catch(() => ({ state: 'pending' as const }));
    onPaid(state === 'open' ? 'pending' : state);
  });
  const { wallets, methods, field, ready, quick, error: failed } = usePayField(token, nr, (event) => {
    void finish((f) => f.actions.confirm({ expressCheckoutConfirmEvent: event, redirect: 'if_required' }));
  });
  const pay = () => finish((f) => f.actions.confirm({ redirect: 'if_required', ...(f.email ? {} : { email: mail.trim() }) }));

  // Aus der App der Bank mit «Zurück» statt über den Rückweg: der Browser zeigt die alte Seite, mitten im Bezahlen.
  useEffect(() => {
    const back = (e: PageTransitionEvent) => { if (e.persisted) window.location.reload(); };
    window.addEventListener('pageshow', back);
    return () => window.removeEventListener('pageshow', back);
  }, []);

  return (
    <div ref={scrim} className={css.scrim} onClick={(e) => { if (e.target === e.currentTarget) close?.(); }}>
      <div ref={sheet} role="dialog" aria-modal="true" aria-labelledby={id} aria-busy={busy || !ready} tabIndex={-1}
        className={css.sheet} onKeyDown={onKeyDown}>
        <div ref={head} className={css.head}>
          <h2 id={id}><span>{title}</span>{sum}</h2>
          <button type="button" className={css.close} onClick={close} disabled={busy} aria-label={t('Schliessen')}><X aria-hidden /></button>
        </div>
        {failed ? <p className={doc.err} role="alert">{failed}</p> : !ready && <div className={css.wait}><span className="ix-spinner ix-spinner--ink" /></div>}
        <div className={css.field} data-ready={ready || undefined}>
          <div className={css.wallets} data-on={quick || undefined}><div ref={wallets} /><p>{t('oder')}</p></div>
          {field && !field.email && (
            <Field name="email" label={t('E-Mail-Adresse')} type="email" value={mail} onChange={setMail} autoComplete="email" />
          )}
          <div ref={methods} />
          {error && <p className={doc.err} role="alert">{error}</p>}
          <button type="button" className={`${doc.btn} ${doc.main} ${css.go}`} disabled={busy || !ready} onClick={() => void pay()}>
            {busy ? <span className="ix-spinner" /> : <Lock size={16} strokeWidth={2.25} aria-hidden />}
            {busy ? t('Wird bezahlt …') : t('{betrag} bezahlen', { betrag: sum })}
          </button>
        </div>
        <p className={css.by}>{t('Sicher bezahlt über Stripe. INEXXIO sieht Ihre Kartennummer nie.')}</p>
      </div>
    </div>
  );
}
