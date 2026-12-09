'use client';

import { useEffect, useRef, useState } from 'react';
import { Eraser, Check, Loader2, PenLine, ImageUp } from 'lucide-react';
import { api, attachmentUrl } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { tell } from '@/lib/notice';
import { useT } from '@/lib/lang';
import { drawPhoto, IMAGE_TYPES, paperSignature } from '@/lib/signature-ink';
import { ErrorText } from '@/components/erp/hints';

/**
 * Digitale Unterschrift: auf die Fläche zeichnen (Maus/Finger) **oder ein Foto der Unterschrift
 * nehmen** (`lib/signature-ink`: Papier weg, zugeschnitten, auf die Fläche), «Übernehmen» lädt sie
 * als Bild-Attachment hoch und meldet die URL. Ist bereits eine Unterschrift gesetzt (``value``),
 * wird sie nur noch angezeigt.
 *
 * **Die hinterlegte Unterschrift** (`offer`, Inhaber 07.12.2026): wer angemeldet ist und für sich
 * selbst unterschreibt, sieht sie gleich in der Fläche – ein Klick, oder «Anders unterschreiben».
 * Ohne hinterlegte bietet das Häkchen «Für weitere Unterschriften merken» an (nie vorgewählt). Die
 * Unterschrift gehört der Person (`/auth/me/signature`); am Papier liegt immer eine Kopie.
 *
 * **Festes Seitenverhältnis 3:1** (interne Auflösung 600×200). Gezeichnet wird auf Weiss; was
 * hinausgeht, macht `paperSignature` daraus: **nur die Tinte auf durchsichtigem Grund**,
 * eng auf die Tinte zugeschnitten – das Papier setzt sie bis 16 mm hoch auf die Linie, ihr tiefster
 * Punkt berührt sie, deckt sie nie (Inhaber 09.12.2026). Wird sie ein JPEG (Datenerfassung), setzt der Server den Grund weiss.
 */
const SIG_W = 600;   // interne Zeichenauflösung (px)
const SIG_H = 200;   // 3:1
const SIG_ASPECT = `${SIG_W} / ${SIG_H}`;

const SMALL_BTN: React.CSSProperties = { display: 'inline-flex', alignItems: 'center', gap: 5, padding: '6px 11px', borderRadius: 8, border: '1px solid var(--border-2)', background: 'var(--bg-1)', color: 'var(--fg-3)', fontSize: 12.5, fontWeight: 600, cursor: 'pointer' };
const MAIN_BTN: React.CSSProperties = { display: 'inline-flex', alignItems: 'center', gap: 6, padding: '6px 13px', borderRadius: 8, border: 'none', background: 'var(--fg-1)', color: 'var(--bg-1)', fontSize: 12.5, fontWeight: 700, cursor: 'pointer' };
const LINK_BTN: React.CSSProperties = { display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12.5, color: 'var(--accent)', background: 'none', border: 'none', cursor: 'pointer', padding: 0 };
const AREA: React.CSSProperties = { width: '100%', maxWidth: 420, aspectRatio: SIG_ASPECT, borderRadius: 10, background: 'var(--bg-1)' };

/** Ein Bild als `data:`-URL – so reist eine Unterschrift zum Server. */
export function pngDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result));
    r.onerror = () => reject(new Error('Die Unterschrift liess sich nicht lesen.'));
    r.readAsDataURL(blob);
  });
}

/** Die hinterlegte Unterschrift als Bild (sie kommt als `data:`-URL). */
async function savedImage(src: string): Promise<HTMLImageElement> {
  const img = new Image();
  img.src = src;
  await img.decode();
  return img;
}

/** Die Tinte ist die Textfarbe des Hauses – aufgelöst, denn ein Canvas kennt kein `var()`. */
function ink(): string {
  return getComputedStyle(document.documentElement).getPropertyValue('--fg-1').trim() || 'black';
}

/** Weisser Grund + Stift-Setup (feste interne Auflösung → konstante Proportion). */
function prime(ctx: CanvasRenderingContext2D) {
  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, SIG_W, SIG_H);
  ctx.lineWidth = 3; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  ctx.strokeStyle = ink();
}

/** Meine hinterlegte Unterschrift – nur gefragt, wenn sie angeboten werden darf. */
function useSaved(offer: boolean) {
  const [saved, setSaved] = useState<string | null>(null);
  useEffect(() => {
    if (!offer) return;
    let gone = false;
    api.mySignature()
      .then((r) => { if (!gone) setSaved(r.image ?? null); })
      .catch(tell('Ihre hinterlegte Unterschrift'));
    return () => { gone = true; };
  }, [offer]);
  return saved;
}

export function SignaturePad({ value, onChange, disabled = false, signerHint, onSigned, offer = false }: {
  value: string | null;
  onChange: (url: string | null) => void;
  disabled?: boolean;
  signerHint?: string;   // «nur … darf unterschreiben» / Hinweis
  /** **Statt hochzuladen**: der Zug als PNG an den Aufrufer (die Seite eines Dokuments nach
   *  aussen – dort unterschreibt jemand ohne Anmeldung). Dieselbe Fläche, ein Zeichenweg. */
  onSigned?: (png: Blob) => Promise<void>;
  /** Die angemeldete Person unterschreibt für sich selbst: ihre hinterlegte Unterschrift anbieten
   *  und «merken» erlauben. */
  offer?: boolean;
}) {
  const t = useT();
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const fileRef = useRef<HTMLInputElement | null>(null);
  const drawing = useRef(false);
  const dirty = useRef(false);
  const saved = useSaved(offer);
  const [drawn, setDrawn] = useState(false);   // «Anders unterschreiben» gewählt
  const [keep, setKeep] = useState(false);
  const { busy, error: err, setError: setErr, run } = useAction(t('Unterschrift konnte nicht gespeichert werden'));
  const useSavedOne = !!saved && !drawn;

  useEffect(() => {
    const c = canvasRef.current;
    if (!c || value || useSavedOne) return;
    const ctx = c.getContext('2d');
    if (ctx) prime(ctx);
  }, [value, useSavedOne]);

  // Zeigerkoordinaten (Anzeige) → interne Zeichenkoordinaten (600×200) umrechnen.
  function pos(e: React.PointerEvent) {
    const r = canvasRef.current!.getBoundingClientRect();
    return { x: ((e.clientX - r.left) / r.width) * SIG_W, y: ((e.clientY - r.top) / r.height) * SIG_H };
  }
  function down(e: React.PointerEvent) {
    if (disabled) return;
    drawing.current = true; dirty.current = true;
    setDrawn(true);   // wer zu zeichnen beginnt, behält seinen Zug – auch wenn die hinterlegte später kommt
    const ctx = canvasRef.current!.getContext('2d')!;
    const p = pos(e); ctx.beginPath(); ctx.moveTo(p.x, p.y);
    (e.target as Element).setPointerCapture?.(e.pointerId);
  }
  function move(e: React.PointerEvent) {
    if (!drawing.current) return;
    const ctx = canvasRef.current!.getContext('2d')!;
    const p = pos(e); ctx.lineTo(p.x, p.y); ctx.stroke();
  }
  function up() { drawing.current = false; }

  function clear() {
    const c = canvasRef.current;
    if (!c) return;
    prime(c.getContext('2d')!);
    dirty.current = false; setErr(null);
  }

  /** Ein Foto der Unterschrift auf die Fläche – was übrig bleibt, sieht man vor «Übernehmen». */
  async function photo(file: File | undefined) {
    const c = canvasRef.current;
    if (!file || !c) return;
    clear();
    await run(async () => {
      const result = await drawPhoto(c, file, ink());
      if (result === 'drawn') dirty.current = true;
      else if (result === 'no-ink') setErr(t('Auf diesem Bild ist keine Unterschrift zu erkennen.'));
      else setErr(t('Dieses Bild lässt sich nicht öffnen. Bitte als JPG, PNG oder SVG wählen.'));
    });
  }

  async function accept() {
    if (!useSavedOne && !dirty.current) { setErr(t('Bitte zuerst unterschreiben.')); return; }
    await run(async () => {
      // Fürs Papier immer dieselbe Form: nur Tinte, zugeschnitten, gleich gross, unten auf der Linie –
      // auch eine ältere hinterlegte Unterschrift (weiss, mit Rand) wird so.
      const source = useSavedOne ? await savedImage(saved!) : canvasRef.current!;
      const sheet = paperSignature(source, SIG_W, SIG_H);
      if (!sheet) { setErr(t('Bitte zuerst unterschreiben.')); return; }
      const blob: Blob = await new Promise((res, rej) => sheet.toBlob((b) => (b ? res(b) : rej()), 'image/png'));
      // Zuerst merken, dann unterschreiben – scheitert das Merken, ist noch nichts unterschrieben.
      if (!useSavedOne && offer && keep) await api.keepMySignature(await pngDataUrl(blob));
      if (onSigned) { await onSigned(blob); return; }
      const { url } = await api.uploadAttachment(new File([blob], 'unterschrift.png', { type: 'image/png' }));
      onChange(url);
    });
  }

  if (value) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={attachmentUrl(value)} alt={t('Unterschrift')}
          style={{ width: 180, aspectRatio: SIG_ASPECT, objectFit: 'contain', border: '1px solid var(--border-1)', borderRadius: 8, background: 'var(--bg-1)' }} />
        {!disabled && (
          <button type="button" onClick={() => onChange(null)} style={LINK_BTN}>
            <Eraser size={13} /> {t('Neu zeichnen')}
          </button>
        )}
      </div>
    );
  }

  const takeBtn = (
    <button type="button" onClick={accept} disabled={disabled || busy} style={MAIN_BTN}>
      {busy ? <Loader2 size={13} className="animate-spin" /> : <Check size={13} />} {t('Übernehmen')}
    </button>
  );

  if (useSavedOne) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {signerHint && <span style={{ fontSize: 11.5, color: 'var(--fg-4)' }}>{signerHint}</span>}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={saved!} alt={t('Meine Unterschrift')}
          style={{ ...AREA, objectFit: 'contain', border: '1px solid var(--border-1)' }} />
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
          <button type="button" onClick={() => { setErr(null); setDrawn(true); }} disabled={busy} style={{ ...LINK_BTN, flex: 1 }}>
            <PenLine size={13} /> {t('Anders unterschreiben')}
          </button>
          {takeBtn}
        </div>
        {err && <ErrorText msg={err} />}
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {signerHint && <span style={{ fontSize: 11.5, color: 'var(--fg-4)' }}>{signerHint}</span>}
      <canvas ref={canvasRef} width={SIG_W} height={SIG_H}
        onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerLeave={up}
        style={{ ...AREA, border: '1px dashed var(--border-2)', touchAction: 'none', cursor: disabled ? 'not-allowed' : 'crosshair' }} />
      <input ref={fileRef} type="file" accept={IMAGE_TYPES} hidden
        onChange={(e) => { void photo(e.target.files?.[0]); e.target.value = ''; }} />
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 11.5, color: 'var(--fg-4)', flex: 1 }}>
          <PenLine size={13} /> {t('Hier unterschreiben')}
        </span>
        <button type="button" onClick={() => fileRef.current?.click()} disabled={disabled || busy} style={SMALL_BTN}>
          <ImageUp size={13} /> {t('Foto oder Datei')}
        </button>
        <button type="button" onClick={clear} disabled={disabled || busy} style={SMALL_BTN}>
          <Eraser size={13} /> {t('Löschen')}
        </button>
        {takeBtn}
      </div>
      {offer && (
        <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5, color: 'var(--fg-2)' }}>
          <input type="checkbox" checked={keep} onChange={(e) => setKeep(e.target.checked)} />
          {saved ? t('Als meine Unterschrift merken') : t('Für weitere Unterschriften merken')}
        </label>
      )}
      {saved && (
        <button type="button" onClick={() => { setErr(null); setDrawn(false); }} disabled={busy} style={LINK_BTN}>
          {t('Hinterlegte nehmen')}
        </button>
      )}
      {err && <ErrorText msg={err} />}
    </div>
  );
}
