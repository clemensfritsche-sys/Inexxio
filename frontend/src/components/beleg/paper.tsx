'use client';

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Download } from 'lucide-react';
import { useT } from '@/lib/lang';
import { api } from '@/lib/api';
import { paperFit } from '@/lib/paper-fit';
import { useAction } from '@/lib/use-action';
import css from './beleg.module.css';

/**
 * **Der Kopf der Seite: das Wort, blass und gross** (wie `StageHero` der Website) – kein
 * Titel, kein Lead. Die Schrift richtet sich nach der Länge (`--n`), damit auch
 * «Auftragsbestätigung» in einer Zeile steht.
 */
export function StageWord({ word }: { word: string }) {
  return (
    <section className={css.stage} style={{ '--n': Math.max(word.length, 4) } as React.CSSProperties}>
      <h1 className={css.word}>{word}</h1>
    </section>
  );
}

/**
 * Nur für den Bildschirm: Luft um die Blätter, damit ihr Schatten nicht am Rand des iframe
 * endet.
 */
const FRAME_STYLE =
  '<style>@media screen{body{padding:32px 0 48px}}' +
  '@media screen and (max-width:860px){body{padding:16px 16px 32px}}' +
  'html{-webkit-text-size-adjust:100%;text-size-adjust:100%}</style>';

/** Das iPhone macht sonst aus IBAN, Referenz und Nummern blaue Telefon-Links. */
const NO_PHONE_LINKS = '<meta name="format-detection" content="telephone=no,date=no,address=no,email=no">';

/** Eine ersetzte Rechnung fordert nichts mehr: ihr Zahlteil steht nicht mehr da – im PDF lässt ihn der Server weg. */
const NO_SLIP = '<style>.slip{display:none!important}</style>';

function framed(html: string, payable: boolean): string {
  const style = payable ? FRAME_STYLE : FRAME_STYLE + NO_SLIP;
  const at = html.indexOf('</head>');
  const head = NO_PHONE_LINKS + style;
  return at === -1 ? head + html : html.slice(0, at) + head + html.slice(at);
}

/**
 * **«Als PDF speichern»** – zuerst holen (der Server braucht einen Moment, und scheitert es, steht hier der Grund statt
 * einer leeren Seite), dann lädt der Browser die Adresse selbst: nur so legt auch Safari auf dem iPhone die Datei
 * mit ihrem Namen ab. Als Download, nicht als Seitenwechsel: scheitert der zweite Abruf, bleibt die Seite stehen.
 */
function SavePdf({ url, bank }: { url: string; bank: boolean }) {
  const t = useT();
  const { busy, error, run } = useAction();
  const save = () => run(async () => {
    const link = document.createElement('a');
    link.href = await api.readyPdf(url);
    link.download = '';
    document.body.append(link);
    link.click();
    link.remove();
  });
  return (
    <>
      {error && (
        <p className={css.err} role="alert" style={{ margin: '0 auto 24px', padding: '0 64px' }}>
          {t('Das PDF lässt sich gerade nicht erstellen. Bitte laden Sie die Seite neu und versuchen Sie es noch einmal.')}
        </p>
      )}
      <button type="button" className={css.dl} onClick={() => void save()} disabled={busy} aria-busy={busy}
        aria-label={t('Als PDF speichern')} data-tip={t('Als PDF speichern')} data-tip-pos="left">
        {busy ? <span className="ix-spinner ix-spinner--ink" /> : <Download size={22} strokeWidth={1.75} />}
        <span className={css.dlWord}>{t('Als PDF speichern')}</span>
      </button>
      {bank && <p className={css.bank}>{t('Mit der Banking-App bezahlen: PDF speichern und dort hochladen oder teilen.')}</p>}
    </>
  );
}

/**
 * ►►► **Das Papier – das Dokument, wie der Server es eingefroren hat.** ◄◄◄
 *
 * Hier wird nichts nachgebaut: das A4-HTML (`services/a4.py`) steht in einem
 * `<iframe srcdoc>`, so hoch wie sein Inhalt, alle Seiten untereinander. Ohne Skripte
 * (`sandbox`), am Handy als Ganzes verkleinert (`lib/paper-fit`); «Als PDF speichern» lädt das PDF, das der Server aus demselben HTML macht (`services/paper_pdf`) –
 * nie der Druck des Browsers: das iPhone setzt dort eigene Ränder, das Blatt bricht um. **EIN Betrachter** für die Dokumentseite `/dokument`
 * und das ERP (`document-detail.DocumentPaper`: Datensatz, Entwurf, Vorschau eines Belegs).
 */
export function Paper({ html, label, pdf, payable = true, bank = false }: {
  html: string; label: string;
  /** «Als PDF speichern» – die Adresse vom Server (`pdf_url`); ein Entwurf oder eine Vorschau hat keine. */
  pdf?: string | null;
  /** `false`: ohne Zahlteil – eine ersetzte Rechnung auf der Seite des Links. */
  payable?: boolean;
  /** Offen und mit Zahlteil: am Handy steht unter dem Knopf, wie man mit der Banking-App bezahlt. */
  bank?: boolean;
}) {
  const box = useRef<HTMLDivElement | null>(null);
  const [fit, setFit] = useState(() => paperFit(0));
  const frame = useRef<HTMLIFrameElement | null>(null);
  // Eine A4-Seite als Platz von Anfang an – der Inhalt verschiebt beim Laden nichts darunter.
  const [height, setHeight] = useState(1180);
  const doc = useMemo(() => framed(html, payable), [html, payable]);

  const measure = useCallback(() => {
    const body = frame.current?.contentDocument?.body;
    if (!body) return;
    const h = Math.ceil(body.getBoundingClientRect().height);
    if (h > 0) setHeight(h);
  }, []);

  // Der Platz des Blatts, nicht das Fenster: im ERP ändert er sich auch neben der Liste.
  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return undefined;
    const take = () => setFit((was) => {
      const now = paperFit(el.clientWidth);
      return was.width === now.width && was.scale === now.scale ? was : now;
    });
    take();
    const seen = new ResizeObserver(take);
    seen.observe(el);
    return () => seen.disconnect();
  }, []);
  // Eine andere Breite im Rahmen: andere Höhe.
  useEffect(measure, [measure, fit.width]);

  const onLoad = useCallback(() => {
    measure();
    // Die Schrift kommt nach dem Laden – sie ändert die Zeilen, also die Höhe.
    frame.current?.contentDocument?.fonts?.ready.then(measure).catch(() => undefined);
  }, [measure]);

  return (
    <div className={css.paperZone}>
      <div className={css.paper}>
        {pdf && <SavePdf url={pdf} bank={bank} />}
        <div ref={box} className={css.fit} style={{ height: height * fit.scale }}>
          <iframe ref={frame} title={label} srcDoc={doc} onLoad={onLoad} sandbox="allow-same-origin allow-modals"
            className={css.frame} style={{ height, width: fit.width, transform: fit.scale < 1 ? `scale(${fit.scale})` : undefined }} />
        </div>
      </div>
    </div>
  );
}
