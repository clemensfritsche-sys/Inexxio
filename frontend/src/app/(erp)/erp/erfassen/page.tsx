'use client';

import { useEffect, useState } from 'react';
import { ErpNavContext } from '@/components/erp/obj-id';
import type { PinHost } from '@/components/erp/capture/capture-sheet';
import { Plus } from '@/components/erp/capture/plus';
import { PLUS } from '@/lib/wave';
import { CaptureContext, CREATABLE_OF, type CaptureActions } from '@/components/erp/capture/capture-context';

/** Wer die Seite einbettet (die Website, gleicher Ursprung) – hört auf `ready` und `close`. */
const SOURCE = 'inexxio-capture';

/**
 * ►►► **Das «+» zum Einbetten** – die Website zeigt es Personal über jeder Seite
 * (`website/src/scripts/capture.ts`) in einem Rahmen. ◄◄◄
 *
 * Es ist dasselbe «+» wie im ERP (`capture/plus`): es steht gleich offen dort, wo die Website ihre graue Form zeigt, und
 * meldet sich erst ab, wenn es wieder darin ist (`close`) – mit derselben Anmeldung (ERP-Layout,
 * `AuthGate staffOnly`) – das Gespräch, Foto und Datei laufen hier im Rahmen. Nur die Wege nach
 * draussen gehen ins Fenster dahinter: die Stecknadel zeigt auf die Website (gleicher Ursprung),
 * «Neu anlegen» und «Entwurf öffnen» öffnen das ERP (`/erp?neu=…&handgriff=…`, `/erp?open=…`),
 * Kopf und Fuss der Seite selbst sind aus (`html[data-embed]`).
 *
 * Ohne Rahmen (direkt aufgerufen) gibt es nichts einzubetten: dann geht es ins ERP.
 */
export default function EmbeddedCapture() {
  const [inFrame, setInFrame] = useState<boolean | null>(null);
  const [open, setOpen] = useState(true);
  useEffect(() => {
    const framed = window.parent !== window && sameOrigin();
    if (!framed) { window.location.replace('/erp'); return; }
    document.documentElement.setAttribute('data-embed', '');
    // Erst mit dem Gespräch zeigen – bis dahin steht auf der Website die graue Form. Fehlt es, meldet es `Plus`.
    const show = () => setInFrame(true);
    import('@/components/erp/capture/capture-sheet').then(show, show);
  }, []);
  // Bereit ist es erst, wenn das «+» gezeichnet ist – sonst blitzte zwischen der grauen Form und ihm die Seite durch.
  useEffect(() => {
    if (!inFrame) return undefined;
    const t = window.setTimeout(() => tellParent('ready'), 80);
    return () => window.clearTimeout(t);
  }, [inFrame]);
  if (!inFrame) return null;

  const top = window.parent;
  const go = (path: string) => { top.location.href = path; };
  const host: PinHost = {
    doc: top.document,
    win: top,
    hide: () => { window.frameElement?.setAttribute('style', 'visibility:hidden'); },
    show: () => { window.frameElement?.removeAttribute('style'); },
  };
  const actions: CaptureActions = {
    // Nur die Nummer reist: die Feed-Seite liest den Vorschlag selbst (`draftFrom`) – dieselben
    // Werte wie im ERP, auch die Zeilen eines Auftrags.
    openDraft: (d) => go(`/erp?${new URLSearchParams({
      neu: CREATABLE_OF[d.kind], handgriff: String(d.handgriff) })}`),
  };
  return (
    <ErpNavContext.Provider value={(objectId) => go(`/erp?open=${objectId}`)}>
      <CaptureContext.Provider value={actions}>
        <Plus shape={SHAPE} open={open} onOpen={setOpen} onGone={() => tellParent('close')} hint={null} host={host}
          onCreate={(type) => go(`/erp?neu=${type}`)} />
      </CaptureContext.Provider>
    </ErpNavContext.Provider>
  );
}

/** Die Höhe ohne die Leisten des Browsers misst die Website – im Rahmen gibt es sie nicht. */
const SHAPE = { ...PLUS, at: (h: number) => PLUS.at(
  Math.min(h, window.parent.document.querySelector<HTMLElement>('.ix-capture-tall')?.clientHeight || h)) };

function sameOrigin(): boolean {
  try { return window.parent.location.origin === window.location.origin; } catch { return false; }
}

function tellParent(what: 'ready' | 'close') {
  window.parent.postMessage({ source: SOURCE, what }, window.location.origin);
}
