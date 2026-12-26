'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Check, Loader2, Plus, X } from 'lucide-react';
import { DocCamera } from '@/components/scan/doc-camera';
import { BTN, BTN_MAIN } from '@/components/scan/doc-look';
import { type PageAct, PageCrop, PageReview, PageStrip } from '@/components/scan/doc-pages';
import { useDialog } from '@/lib/use-dialog';
import { type Cv, type Quad, loadCv } from '@/lib/doc-scan';
import { type ScanPage, changed, newPage, pageOf, tooBig } from '@/lib/scan-page';

/** Wo man gerade ist: an der Kamera (vielleicht, um eine Seite zu ersetzen), bei der Kontrolle, beim Zuschneiden. */
type At = { k: 'camera'; instead?: number } | { k: 'review'; page: number | null } | { k: 'crop'; page: number };

const count = (n: number) => (n === 1 ? '1 Seite' : `${n} Seiten`);

/**
 * ►►► **Der Dokumentscanner** – ein Blatt nach dem anderen, am Schluss alles gross zur Kontrolle. ◄◄◄
 *
 * Liegt das Blatt ruhig, nimmt er es von selbst auf, ohne Rückfrage je Seite; dasselbe Blatt kommt nicht zweimal. Die Seiten
 * stehen unten als kleine Bilder. **Vor dem Übernehmen sieht man jede Seite gross** (ein dunkler Briefkopf auf dunklem Tisch
 * wird leicht mit abgeschnitten) und kann sie drehen, zuschneiden, neu aufnehmen, löschen, verschieben. Seiten gehen nie
 * still verloren: Schliessen fragt nach. Ohne Kamera wählt man Fotos; ohne OpenCV bleibt es ein Fotoapparat.
 *
 * `start` = Seiten, die schon da sind (zurück aus dem Entwurf): dann beginnt es bei der Kontrolle.
 */
export function DocScanner({ start, onDone, onCancel }: {
  start?: ScanPage[]; onDone: (pages: ScanPage[]) => void; onCancel: () => void;
}) {
  const [cv, setCv] = useState<Cv | null>(null);
  const [cvFailed, setCvFailed] = useState(false);
  const [pages, setPages] = useState<ScanPage[]>(start ?? []);
  const [at, setAt] = useState<At>(start?.length ? { k: 'review', page: null } : { k: 'camera' });
  /** Die Kamera läuft ab dem ersten Mal durch, auch hinter der Kontrolle. */
  const [camera, setCamera] = useState(!start?.length);
  /** Woran gerade gerechnet wird: 0 = eine neue Seite, sonst ihre Nummer. */
  const [working, setWorking] = useState<number | null>(null);
  const [problem, setProblem] = useState('');
  const [ask, setAsk] = useState<{ text: string; yes: string; run: () => void } | null>(null);
  const [fresh, setFresh] = useState(0);
  const picker = useRef<HTMLInputElement>(null);
  /** Die Seite, deren Blatt vielleicht noch unter der Kamera liegt. */
  const last = useRef<number | null>(null);
  /** Der Riegel zu `working` – der gilt erst nach dem nächsten Zeichnen, ein Tippen kann schneller sein. */
  const locked = useRef(false);
  const instead = at.k === 'camera' ? at.instead : undefined;
  const touched = pages !== start && (pages.length > 0 || !!start?.length);

  function close() {
    if (ask) setAsk(null);
    else if (at.k === 'crop') setAt({ k: 'review', page: at.page });
    else if (instead !== undefined) setAt({ k: 'review', page: instead });
    else if (!touched && working === null) onCancel();
    else if (start) setAsk({ text: 'Änderungen an den Seiten verwerfen?', yes: 'Verwerfen', run: onCancel });
    else setAsk({ text: `${count(Math.max(1, pages.length))} verwerfen?`, yes: 'Verwerfen', run: onCancel });
  }
  // Ein Dialog wie jeder (`lib/use-dialog`): Escape und «Zurück» gehen eine Stufe zurück; der Fokus bleibt am Blatt (Kamera).
  const dialog = useDialog(close, { focus: 'self' });

  useEffect(() => {
    let gone = false;
    loadCv().then(({ cv: m }) => { if (!gone) setCv(m); }).catch(() => { if (!gone) setCvFailed(true); });
    return () => { gone = true; };
  }, []);

  const failed = useCallback((e: unknown) => setProblem(e instanceof Error && e.message ? e.message : 'Das ging nicht. Bitte noch einmal.'), []);
  /** Eine Seite rechnen – der Grund steht da, wenn es nicht geht. */
  const work = useCallback(async (on: number, run: () => Promise<void>) => {
    if (locked.current) return;
    locked.current = true;
    setWorking(on);
    setProblem('');
    // Erst zeigen, dass gerechnet wird, dann rechnen (das Geradeziehen hält den Browser kurz an).
    await new Promise((ok) => { setTimeout(ok, 30); });
    try { await run(); } catch (e) { failed(e); } finally { locked.current = false; setWorking(null); }
  }, [failed]);

  /** Eine neue Seite: hinten an – oder an die Stelle der einen, dann zurück zur Kontrolle. */
  const add = useCallback((page: ScanPage) => {
    if (instead === undefined) { setPages((all) => [...all, page]); return; }
    setPages((all) => all.map((p) => (p.id === instead ? page : p)));
    setAt({ k: 'review', page: page.id });
  }, [instead]);
  /** Das zuletzt aufgenommene Blatt darf noch einmal: seine Seite gibt es nicht (mehr), oder genau sie wird ersetzt. */
  const again = useCallback(() => setFresh((n) => n + 1), []);
  const shoot = useCallback((photo: HTMLCanvasElement, quad: Quad | null) => {
    void work(0, async () => {
      try {
        const page = await newPage(cv, photo, quad);
        last.current = page.id;
        add(page);
      } catch (e) { again(); throw e; }
    });
  }, [cv, work, add, again]);

  function pick(list: FileList | null) {
    const files = Array.from(list ?? []);
    if (!files.length) return;
    void work(0, async () => {
      const one = instead !== undefined;
      const lost: string[] = [];
      for (const f of one ? files.slice(0, 1) : files) await pageOf(cv, f).then(add, () => lost.push(f.name));
      if (!one && lost.length < files.length) setAt({ k: 'review', page: null });
      if (lost.length) throw new Error(`Nicht lesbar, bitte als JPEG: ${lost.join(', ')}`);
    });
  }

  function toCamera(next: At) {
    setCamera(true);
    setProblem('');
    setAt(next);
  }

  function act(page: ScanPage, what: PageAct) {
    if (what === 'crop') setAt({ k: 'crop', page: page.id });
    else if (what === 'again') { if (page.id === last.current) again(); toCamera({ k: 'camera', instead: page.id }); }
    else if (what === 'turn') void work(page.id, async () => replace(await changed(cv, page, { turn: page.turn + 1 })));
    else if (what === 'drop') {
      setAsk({ text: `Seite ${pages.indexOf(page) + 1} löschen?`, yes: 'Löschen', run: () => {
        setAsk(null);
        const left = pages.filter((p) => p.id !== page.id);
        setPages(left);
        if (page.id === last.current) again();
        if (!left.length) toCamera({ k: 'camera' });
      } });
    } else {
      const i = pages.indexOf(page), to = i + (what === 'up' ? -1 : 1);
      const next = [...pages];
      [next[i], next[to]] = [next[to], next[i]];
      setPages(next);
      setAt({ k: 'review', page: page.id });
    }
  }
  const replace = (page: ScanPage) => setPages((all) => all.map((p) => (p.id === page.id ? page : p)));

  function done() {
    const no = tooBig(pages.map((p) => p.sheet.size));
    if (no) setProblem(no);
    else if (touched) onDone(pages);
    else onCancel();
  }

  const cropping = at.k === 'crop' ? pages.find((p) => p.id === at.page) : undefined;
  const title = cropping ? 'Zuschneiden: an den Ecken ziehen' : at.k === 'review' ? 'Alles drauf und lesbar?'
    : instead !== undefined ? `Seite ${pages.findIndex((p) => p.id === instead) + 1} neu aufnehmen` : 'Dokument scannen';
  return createPortal(
    <div ref={dialog.ref} onKeyDown={dialog.onKeyDown} role="dialog" aria-modal="true" aria-label="Dokument scannen" tabIndex={-1}
      style={{ position: 'fixed', inset: 0, zIndex: 70, background: '#0b0b0c', color: '#fff', outline: 'none', display: 'flex',
               flexDirection: 'column', padding: 'env(safe-area-inset-top, 0px) 0 env(safe-area-inset-bottom, 0px)' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '8px 14px' }}>
        <button type="button" onClick={close} aria-label="Schliessen" style={{ ...BTN, padding: 0 }}><X size={18} /></button>
        <b style={{ flex: 1, fontSize: 15 }}>{title}</b>
        {working !== null && <Loader2 size={18} className="animate-spin" aria-label="Rechnet" />}
      </div>
      {problem && <div role="alert" style={{ margin: '0 14px 8px', padding: '8px 12px', borderRadius: 'var(--r)', background: '#fff', color: 'var(--danger)', fontSize: 14 }}>{problem}</div>}
      <input ref={picker} type="file" accept="image/*" multiple hidden onChange={(e) => { pick(e.target.files); e.target.value = ''; }} />
      <div style={{ flex: 1, minHeight: 0, position: 'relative' }}>
        {camera && (
          <div style={{ position: 'absolute', inset: 0 }}>
            <DocCamera cv={cv} cvFailed={cvFailed} paused={at.k !== 'camera' || !!ask} busy={working !== null} fresh={fresh}
              onShot={shoot} onPick={() => picker.current?.click()} onFail={failed}>
              {pages.length > 0 && instead === undefined && (
                <div style={{ display: 'flex', alignItems: 'end', gap: 8, width: '100%' }}>
                  <div style={{ flex: 1, minWidth: 0 }}><PageStrip pages={pages} onOpen={(page) => setAt({ k: 'review', page })} /></div>
                  <button type="button" disabled={working !== null} onClick={() => setAt({ k: 'review', page: null })}
                    style={{ ...BTN_MAIN, margin: '0 14px 14px 0' }}>Prüfen ({pages.length})</button>
                </div>
              )}
            </DocCamera>
          </div>
        )}
        {at.k === 'review' && (
          <div style={{ position: 'absolute', inset: 0, background: '#0b0b0c' }}>
            <PageReview pages={pages} at={at.page} working={working} canCrop={!!cv} onAct={act} />
          </div>
        )}
        {cropping && (
          <div style={{ position: 'absolute', inset: 0, background: '#0b0b0c' }}>
            <PageCrop page={cropping} busy={working !== null} onTake={(quad) => void work(cropping.id, async () => {
              replace(await changed(cv, cropping, { quad }));
              setAt({ k: 'review', page: cropping.id });
            })} />
          </div>
        )}
      </div>
      {at.k === 'review' && !ask && (
        <div style={{ display: 'flex', gap: 8, padding: '10px 14px', justifyContent: 'center' }}>
          <button type="button" disabled={working !== null} onClick={() => toCamera({ k: 'camera' })} style={BTN}><Plus size={18} aria-hidden style={{ flex: 'none' }} /> Seite</button>
          <button type="button" disabled={working !== null} onClick={done} style={{ ...BTN_MAIN, flex: '0 1 320px' }}>
            <Check size={18} aria-hidden /> {count(pages.length)} übernehmen
          </button>
        </div>
      )}
      {ask && (
        <div role="alertdialog" aria-label={ask.text} style={{ position: 'absolute', inset: 0, zIndex: 1, display: 'grid', placeItems: 'center', background: 'rgba(0,0,0,.7)', padding: 24 }}>
          <div style={{ display: 'grid', gap: 16, justifyItems: 'center', textAlign: 'center' }}>
            <b style={{ fontSize: 17 }}>{ask.text}</b>
            <div style={{ display: 'flex', gap: 8 }}>
              <button type="button" onClick={() => setAsk(null)} style={BTN}>Behalten</button>
              <button type="button" onClick={ask.run} style={BTN_MAIN}>{ask.yes}</button>
            </div>
          </div>
        </div>
      )}
    </div>,
    document.body,
  );
}
