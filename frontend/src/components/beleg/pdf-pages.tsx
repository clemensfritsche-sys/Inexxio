'use client';

import { useEffect, useRef, useState } from 'react';
import { ExternalLink } from 'lucide-react';
import type { PDFDocumentProxy, PDFPageProxy } from 'pdfjs-dist';
import { useT } from '@/lib/lang';
import { NotFetched, openPdf, scaleOf } from '@/lib/pdf-view';
import css from './beleg.module.css';

/** So viele Seiten stehen zuerst da – ein Handbuch mit 200 Seiten schiebt sonst alles darunter weg. */
const FIRST = 10;
/** Eine Seite A4, bis die wirkliche Grösse da ist. */
const A4 = '595 / 842';
const ratioOf = (page: PDFPageProxy) => { const v = page.getViewport({ scale: 1 }); return `${v.width} / ${v.height}`; };

/** Worin gescrollt wird: im ERP die Spalte des Datensatzes, sonst die Seite – nur dort wirkt das Vorladen. */
function scrollerOf(el: HTMLElement): HTMLElement | null {
  for (let up = el.parentElement; up && up !== document.body; up = up.parentElement) {
    if (/auto|scroll/.test(getComputedStyle(up).overflowY)) return up;
  }
  return null;
}

/**
 * ►►► **Ein fremdes PDF – alle Seiten untereinander, auf jedem Gerät.** ◄◄◄ (Scan, Lieferantenrechnung, Vertrag)
 *
 * Darüber ein Knopf, der die Datei selbst öffnet (suchen, kopieren, drucken). Lässt sich das PDF hier nicht zeichnen
 * (Kennwort, kaputt, alter Browser), steht der Rahmen des Browsers da wie früher, mit einem Satz: er zeigt am Handy
 * nicht alles. Ein anderes PDF ist eine neue Ansicht (`key`) – ein Fehler des alten trifft sie nie.
 */
export function PdfPages(props: PdfProps) {
  return <Pages key={props.url} {...props} />;
}

interface PdfProps {
  url: string;
  /** Im Entwurf die Datei selbst. */
  file?: Blob;
  /** Wie die Datei heisst – steht am Knopf. */
  name: string; label: string; maxWidth?: number;
}

function Pages({ url, file, name, label, maxWidth = 880 }: PdfProps) {
  const t = useT();
  const [doc, setDoc] = useState<{ pdf: PDFDocumentProxy; ratio: string } | null>(null);
  const [failed, setFailed] = useState<'gone' | 'unreadable' | null>(null);
  const [all, setAll] = useState(false);

  useEffect(() => {
    const stop = new AbortController();
    openPdf({ url, file }, stop.signal)
      .then(async (pdf) => {
        const ratio = ratioOf(await pdf.getPage(1));   // alle Seiten starten so hoch wie die erste – sonst springt es
        if (!stop.signal.aborted) setDoc({ pdf, ratio });
      })
      .catch((e) => { if (!stop.signal.aborted) { console.warn('PDF nicht gezeichnet', e); setFailed(e instanceof NotFetched ? 'gone' : 'unreadable'); } });
    return () => stop.abort();
  }, [url, file]);

  const total = doc?.pdf.numPages ?? 0;
  const shown = all ? total : Math.min(total, FIRST);
  return (
    <div className={css.pdf} style={{ maxWidth }}>
      <a className={`${css.btn} ${css.quiet} ${css.pdfOpen}`} href={url} target="_blank" rel="noreferrer">
        <ExternalLink size={18} strokeWidth={2} aria-hidden /><span>{t('{name} öffnen', { name })}</span>
      </a>
      {failed && (
        <p className={css.err} role="alert" style={{ margin: 0 }}>
          {failed === 'gone' ? t('Das PDF lässt sich gerade nicht laden. Bitte laden Sie die Seite neu.')
            : t('Das PDF lässt sich hier vielleicht nicht ganz anzeigen. Bitte öffnen Sie es mit dem Knopf.')}
        </p>
      )}
      {failed === 'gone' ? null : failed ? <iframe title={label} src={url} className={css.pdfFrame} />
        : !doc ? <div className={css.pdfPage} style={{ aspectRatio: A4 }} aria-busy="true"><span className="ix-spinner ix-spinner--ink" /></div>
          : Array.from({ length: shown }, (_, i) => (
            <Sheet key={i} doc={doc.pdf} first={doc.ratio} n={i + 1} label={t('Seite {n} von {total}', { n: i + 1, total })} />
          ))}
      {!failed && total > shown && (
        <button type="button" className={`${css.btn} ${css.neutral}`} onClick={() => setAll(true)}>
          {t('Alle {total} Seiten zeigen', { total })}
        </button>
      )}
    </div>
  );
}

/** Eine Seite: gezeichnet, wenn sie in die Nähe kommt, und wieder freigegeben, wenn sie weit weg ist (Speicher am Handy). */
function Sheet({ doc, first, n, label }: { doc: PDFDocumentProxy; first: string; n: number; label: string }) {
  const box = useRef<HTMLDivElement | null>(null);
  const [near, setNear] = useState(false);
  const t = useT();
  const [failed, setFailed] = useState(false);
  const [ratio, setRatio] = useState(first);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const seen = new IntersectionObserver((all) => setNear(all[all.length - 1].isIntersecting), { root: scrollerOf(el), rootMargin: '150% 0px' });
    seen.observe(el);
    return () => seen.disconnect();
  }, []);

  useEffect(() => {
    const el = box.current;
    if (!near || !el) return;
    let stop: (() => void) | null = null;
    let dead = false;
    let page: PDFPageProxy | null = null;
    const canvas = document.createElement('canvas');
    (async () => {
      page = await doc.getPage(n);
      if (dead) return;
      const one = page.getViewport({ scale: 1 });
      setRatio(ratioOf(page));
      const viewport = page.getViewport({ scale: scaleOf(one, el.clientWidth, window.devicePixelRatio || 1) });
      canvas.width = Math.floor(viewport.width);
      canvas.height = Math.floor(viewport.height);
      const task = page.render({ canvas, viewport });
      stop = () => task.cancel();
      await task.promise;
      if (!dead) el.replaceChildren(canvas);
    })().catch((e) => { if (!dead) { console.warn(`PDF Seite ${n} nicht gezeichnet`, e); setFailed(true); } });
    return () => {
      dead = true;
      stop?.();
      page?.cleanup();   // die Bilder der Seite: ein Scan hält sonst je Seite rund 30 MB
      canvas.remove();
      canvas.width = 0; canvas.height = 0;
    };
  }, [near, doc, n]);

  return (
    <div className={css.pdfPage} style={{ aspectRatio: ratio }}>
      <div ref={box} role="img" aria-label={label} hidden={failed} />
      {failed && <p className={css.err} role="alert">{t('Seite {n} lässt sich hier nicht zeigen. Bitte öffnen Sie das PDF mit dem Knopf.', { n })}</p>}
    </div>
  );
}
