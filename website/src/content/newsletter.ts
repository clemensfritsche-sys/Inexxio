import { t } from '../i18n/t.mjs';
/**
 * Die Seiten des Newsletters «Post von INEXXIO» – nur noch die Ziele der Links aus den Mails
 * (/newsletter/bestaetigt, /newsletter/abgemeldet). Eine Anmeldeseite gibt es nicht mehr
 * (16.12.2026, Bots – docs/attic.md). Der Wortlaut der Einwilligung und die Mail-Texte stehen in
 * `config/newsletter.mjs` – sie reisen ins ERP.
 */
export const newsletterPages = t('newsletter', {
  description: 'Post von INEXXIO – der Newsletter von INEXXIO: Neues aus Fahrzeugtechnik, Krantechnik und Speziallösungen, nur wenn es etwas zu erzählen gibt.',
  eyebrow: 'Newsletter',
  confirmed: {
    title: 'Schön, dass Sie dabei sind',
    lead: 'Sie erhalten ab jetzt «Post von INEXXIO». Abmelden geht jederzeit mit einem Klick – der Link steht in jeder Ausgabe.',
  },
  unsubscribed: {
    title: 'Sie sind abgemeldet',
    lead: 'Sie erhalten keine «Post von INEXXIO» mehr.',
  },
});
