import type { Stripe, StripeCheckoutElementsSdk, StripeCheckoutLoadActionsSuccess } from '@stripe/stripe-js';
import { api } from '@/lib/api';
import type { Lang } from '@/lib/lang';

/** Ein geladenes Zahlfeld: seine Bausteine und was es kann. */
export interface PayField {
  sdk: StripeCheckoutElementsSdk;
  actions: StripeCheckoutLoadActionsSuccess;
  /** Kennt der Dienst schon eine E-Mail? Ohne sie nimmt er keine Zahlung an. */
  email: string | null;
}

/** Unsere Farben, Schrift und Rundung im Zahlfeld – gelesen aus den Tokens, nie abgeschrieben. */
function appearance() {
  const css = getComputedStyle(document.documentElement);
  const v = (name: string) => css.getPropertyValue(name).trim();
  return {
    theme: 'stripe' as const,
    variables: {
      colorPrimary: v('--gray-950'), colorBackground: v('--bg-1'), colorText: v('--gray-950'),
      colorTextSecondary: v('--gray-600'), colorDanger: v('--red-600'), borderRadius: v('--r'),
      fontFamily: v('--font-body'), fontSizeBase: '16px',
    },
    rules: {
      '.Input': { border: `1px solid ${v('--gray-300')}`, boxShadow: 'none' },
      '.Input:focus': { border: `1px solid ${v('--gray-950')}`, boxShadow: `0 0 0 1px ${v('--gray-950')}` },
      '.AccordionItem': { border: `1px solid ${v('--gray-300')}`, boxShadow: 'none' },
      '.AccordionItem--selected': { border: `1px solid ${v('--gray-950')}`, color: v('--gray-950') },
    },
  };
}

/**
 * ►► **Das Zahlfeld einer Rechnung holen** – die Bezahlung vom Server (offener Betrag, Währung der Rechnung), erst dann
 * Stripe.js. ◄◄ Die Kartennummer sieht nur der Dienst: seine Felder stehen in seinen eigenen Rahmen auf unserer Seite.
 */
export async function openPayField(token: string, nr: number, lang: Lang, trouble: string): Promise<PayField> {
  const { client_secret: clientSecret, publishable_key: key } = await api.payDocument(token, nr, lang);
  const { loadStripe } = await import('@stripe/stripe-js');
  const stripe: Stripe | null = await loadStripe(key, { locale: lang }).catch(() => { throw new Error(trouble); });
  if (!stripe) throw new Error(trouble);
  const sdk = stripe.initCheckoutElementsSdk({
    clientSecret,
    elementsOptions: {
      appearance: appearance(),
      fonts: [{ family: 'Inter', src: `url(${window.location.origin}/fonts/inter-latin-wght-normal.woff2)`, weight: '100 900' }],
    },
  });
  const loaded = await sdk.loadActions();
  if (loaded.type === 'error') throw new Error(trouble);
  return { sdk, actions: loaded.actions, email: loaded.actions.getSession().email };
}
