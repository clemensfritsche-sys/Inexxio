'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Download } from 'lucide-react';
import { useT } from '@/lib/lang';
import { printFrame } from '@/lib/print-paper';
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
 * endet. Der Druck bleibt das Dokument des Servers, unverändert.
 */
const FRAME_STYLE =
  '<style>@media screen{body{padding:32px 0 48px}}' +
  '@media screen and (max-width:860px){body{padding:16px 16px 32px}}</style>';

/** Eine ersetzte Rechnung fordert nichts mehr: ihr Zahlteil steht nicht mehr da, auch nicht im Druck. */
const NO_SLIP = '<style>.slip{display:none!important}</style>';

function framed(html: string, payable: boolean): string {
  const style = payable ? FRAME_STYLE : FRAME_STYLE + NO_SLIP;
  const at = html.indexOf('</head>');
  return at === -1 ? style + html : html.slice(0, at) + style + html.slice(at);
}

/**
 * ►►► **Das Papier – das Dokument, wie der Server es eingefroren hat.** ◄◄◄
 *
 * Hier wird nichts nachgebaut: das A4-HTML (`services/a4.py`) steht in einem
 * `<iframe srcdoc>`, so hoch wie sein Inhalt, alle Seiten untereinander. Ohne Skripte
 * (`sandbox`); «Als PDF speichern» ist der Druck des Browsers über genau diesen Rahmen (die
 * Vorlage trägt ihren A4-Druckstil selbst). **EIN Betrachter** für die Dokumentseite `/dokument`
 * und das ERP (`document-detail.DocumentPaper`: Datensatz, Entwurf, Vorschau eines Belegs).
 */
export function Paper({ html, label, printable = true, payable = true }: {
  html: string; label: string;
  /** «Als PDF speichern» – nur ein ausgestelltes Papier, nie ein Entwurf oder eine Vorschau. */
  printable?: boolean;
  /** `false`: ohne Zahlteil – eine ersetzte Rechnung auf der Seite des Links. */
  payable?: boolean;
}) {
  const t = useT();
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

  useEffect(() => {
    window.addEventListener('resize', measure);
    return () => window.removeEventListener('resize', measure);
  }, [measure]);

  const onLoad = useCallback(() => {
    measure();
    // Die Schrift kommt nach dem Laden – sie ändert die Zeilen, also die Höhe.
    frame.current?.contentDocument?.fonts?.ready.then(measure).catch(() => undefined);
  }, [measure]);

  const print = useCallback(() => { if (frame.current) printFrame(frame.current); }, []);

  return (
    <div className={css.paperZone}>
      <div className={css.paper}>
        {printable && (
          <button type="button" className={css.dl} onClick={print}
            aria-label={t('Als PDF speichern')} data-tip={t('Als PDF speichern')} data-tip-pos="left">
            <Download size={22} strokeWidth={1.75} />
          </button>
        )}
        <iframe ref={frame} title={label} srcDoc={doc} onLoad={onLoad}
          sandbox="allow-same-origin allow-modals" className={css.frame} style={{ height }} />
      </div>
    </div>
  );
}
