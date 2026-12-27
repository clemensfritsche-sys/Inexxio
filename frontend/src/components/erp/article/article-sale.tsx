'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Box, Check, Globe, Languages, Trash2 } from 'lucide-react';
import { ApiError, api, assetUrl } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { useAutosaveValue } from '@/lib/use-autosave';
import { formatAmount } from '@/lib/utils';
import { Card } from '@/components/erp/detail-frame';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { Field, SelectField } from '@/components/form/field';
import { DocumentField } from '@/components/erp/document-field';
import { colors } from '@/components/erp/model-view';
import { toWebModel, type Body } from '@/lib/model';
import type { ArticleSale, Wordings } from '@/types';

/**
 * ►►► **Verkauf** – was die Website von diesem Artikel zeigt. ◄◄◄ Bei einem Produkt mit Wahl (Heukran, Trommel) gehören
 * Fragen und Bilder der Website, hier steht die Preisspanne. Ein **Teil** steht ganz hier: Preis, Satz, «Passt zu», Bilder und
 * Übersetzungen. Alles speichert selbst (Auto-Save) und ist wenige Minuten später öffentlich – darum sagt ein Satz, was die
 * Website zeigt. Nur die Übersetzungen übernimmt der Mensch ausdrücklich: die KI schlägt sie bloss vor.
 */
export function ArticleSaleCard({ articleId, step }: { articleId: number; step: number | null }) {
  const { data } = useQuery({
    queryKey: qk.articleSale(articleId),
    queryFn: ({ signal }) => api.articleSale(articleId, { signal }),
    meta: { what: 'Verkauf' },
  });
  return data ? <SaleForm key={articleId} articleId={articleId} sale={data} step={step} /> : null;
}

const str = (v: unknown): string => (v == null ? '' : String(Number(v)));
const amount = (v: string): string | null => (v.trim() ? v.trim().replace(/['’\s]/g, '').replace(',', '.') : null);
/** Ganze Zentimeter; was keine ganze Zahl ist, geht unverändert hinaus und der Server sagt es am Feld. */
const whole = (v: string): number | null => (v.trim() ? Number(v.trim().replace(',', '.')) : null);
const GRID = { display: 'grid', gap: 16, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 240px), 1fr))' } as const;

function SaleForm({ articleId, sale, step }: { articleId: number; sale: ArticleSale; step: number | null }) {
  const qc = useQueryClient();
  const [form, setForm] = useState({
    place: sale.place ?? '', low: str(sale.price_from), high: str(sale.price_to), sentence: sale.sentence ?? '', fits: sale.fits ?? '',
    weight: str(sale.weight_kg), length: str(sale.length_cm), width: str(sale.width_cm), height: str(sale.height_cm), eur: str(sale.price_eur),
  });
  const [wrong, setWrong] = useState<{ field?: string; message: string } | null>(null);
  const shelf = sale.places.some((p) => p.key === form.place && p.shelf);
  const value = useMemo(() => form, [form]);
  const { status, errorMsg } = useAutosaveValue(value, async (v) => {
    try {
      const saved = await api.updateArticleSale(articleId, {
        place: v.place || null, price_from: amount(v.low), price_to: shelf ? null : amount(v.high),
        sentence: v.sentence || null, fits: v.fits || null,
        weight_kg: amount(v.weight), length_cm: whole(v.length), width_cm: whole(v.width), height_cm: whole(v.height), price_eur: shelf ? amount(v.eur) : null,
      });
      qc.setQueryData(qk.articleSale(articleId), saved);
      setWrong(null);
    } catch (e) {
      if (e instanceof ApiError) setWrong({ field: e.field ?? undefined, message: e.message });
      throw e;
    }
  });
  const set = (p: Partial<typeof form>) => { setForm((x) => ({ ...x, ...p })); setWrong(null); };
  const at = (field: string) => (wrong?.field === field ? wrong.message : null);
  return (
    <Card title="Verkauf" icon={Globe} jump anchor="verkauf" right={<SaveStatusIndicator status={status} errorMsg={errorMsg} />}
      info="Was die öffentliche Website zu diesem Artikel zeigt – nach dem Speichern in wenigen Minuten.">
      <div style={GRID}>
        <SelectField name="place" label="Auf der Website als" value={form.place} onChange={(place) => set({ place })} error={at('place')}
          options={[{ value: '', label: 'Nicht auf der Website' }, ...sale.places.map((p) => ({ value: p.key, label: p.label }))]}
          info="Kran und Trommel: je Platz ein Artikel; sichtbar, sobald alle drei Plätze einen Preis haben. Teile: so viele Sie wollen." />
        <Field name="price_from" label={shelf ? 'Preis' : 'Preis von'} value={form.low} onChange={(low) => set({ low })} currency="CHF"
          error={at('price_from')} info={shelf ? 'Inkl. MWST. Leer = «Preis auf Anfrage».' : 'Inkl. MWST und Montage, so wie er auf der Website steht.'} />
        {!shelf && <Field name="price_to" label="Preis bis" value={form.high} onChange={(high) => set({ high })} currency="CHF"
          error={at('price_to')} info="Höchstens das Vierfache von «von», damit kein Tippfehler hinausgeht." />}
        {shelf && <Field name="price_eur" label="Preis in EUR" value={form.eur} onChange={(eur) => set({ eur })} currency="EUR"
          error={at('price_eur')} info={`Ohne MWST, für Kunden im Ausland. Leer = keiner.${
            sale.eur_suggestion ? ` Zum Monatskurs wären es EUR ${formatAmount(sale.eur_suggestion)}.` : ''}`} />}
        {shelf && <Field name="fits" label="Passt zu" value={form.fits} onChange={(fits) => set({ fits })} maxLength={160}
          error={at('fits')} info="Marken und Typen, z. B. «Liebherr HTM 904». Wird nicht übersetzt." />}
      </div>
      {shelf && (
        <div style={{ display: 'grid', gap: 16, marginTop: 16 }}>
          <Field name="sentence" label="Satz" value={form.sentence} onChange={(sentence) => set({ sentence })} maxLength={120}
            error={at('sentence')} info="Was das Teil für den Kunden tut, in einem Satz." />
          <div style={GRID}>
            <Field name="weight_kg" label="Gewicht verpackt in kg" value={form.weight} onChange={(weight) => set({ weight })} decimals={3}
              error={at('weight_kg')} info="Ein Stück samt Verpackung. Mit den Massen ergibt sich der Versand." />
            {([['length', 'Länge verpackt in cm'], ['width', 'Breite verpackt in cm'], ['height', 'Höhe verpackt in cm']] as const).map(([k, label]) => (
              <Field key={k} name={`${k}_cm`} label={label} value={form[k]} onChange={(v) => set({ [k]: v })} decimals={0} error={at(`${k}_cm`)} />
            ))}
          </div>
          <div style={GRID}><Pictures articleId={articleId} sale={sale} /></div>
          <Translations key={JSON.stringify(sale.translations)} articleId={articleId} sale={sale} />
        </div>
      )}
      <div style={{ ...GRID, marginTop: 16 }}><Manual articleId={articleId} sale={sale} /></div>
      {sale.place && <div style={{ ...GRID, marginTop: 16 }}><WebModel articleId={articleId} sale={sale} step={step} /></div>}
      <p className="ix-tnum" style={{ marginTop: 12, fontSize: 13, color: 'var(--fg-2)' }}>
        {sale.problem ?? (shelf
          ? `Auf der Website steht: ${sale.price_from == null ? 'Preis auf Anfrage' : `CHF ${formatAmount(sale.price_from)}`}.`
          : sale.waiting_for.length ? `Noch nicht auf der Website. Es fehlt der Preis für: ${sale.waiting_for.join(', ')}.`
            : `Auf der Website steht: CHF ${formatAmount(sale.price_from)} bis ${formatAmount(sale.price_to)}.`)}
      </p>
      {shelf && !sale.problem && (
        <p className="ix-tnum" style={{ marginTop: 4, fontSize: 13, color: 'var(--fg-2)' }}>
          {sale.direct_problem ? `Direkt bestellen geht noch nicht: ${sale.direct_problem}`
            : `Direkt bestellbar, sobald zwei Stück frei sind (jetzt ${sale.free}). Versand: ${sale.shipped_as}.`}
        </p>
      )}
    </Card>
  );
}

/**
 * ►► **Das 3D-Modell für Website und Geräteseite** ◄◄ – gerechnet hier im Browser aus dem STEP der gültigen Fassung: nur eine grobe
 * Hülle. Bevor sie hinausgeht, sieht ein Mensch sie an; das STEP selbst bleibt im Haus.
 */
function WebModel({ articleId, sale, step }: { articleId: number; sale: ArticleSale; step: number | null }) {
  const qc = useQueryClient();
  const [made, setMade] = useState<{ file: Blob; body: Body } | null>(null);
  const { busy, error, run } = useAction('Nicht gerechnet.');
  const compute = () => void run(async () => {
    const doc = await api.getDocument(step!);
    if (!doc.file_url) throw new Error('Das 3D-Modell hat keine Datei');
    const res = await fetch(assetUrl(doc.file_url));
    if (!res.ok) throw new Error('Die Datei lässt sich nicht laden');
    setMade(await toWebModel(await res.arrayBuffer()));
  });
  const keep = (call: () => Promise<ArticleSale>) => void run(async () => {
    qc.setQueryData(qk.articleSale(articleId), await call());
    setMade(null);
  });
  return (
    <div style={{ display: 'grid', gap: 12, gridColumn: '1 / -1' }}>
      <span style={{ fontSize: 13, color: 'var(--fg-2)' }}>
        {made ? `Sieht das gut aus? Hinaus geht nur diese grobe Hülle (${Math.ceil(made.file.size / 1000)} KB), nie die Konstruktionsdatei.`
          : sale.model ? 'Die Website zeigt das 3D-Modell zum Drehen.'
            : step ? 'Noch kein 3D-Modell auf der Website.' : 'Ein 3D-Modell braucht zuerst eine freigegebene Fassung mit STEP.'}
      </span>
      {made && <Look body={made.body} />}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
        {made && <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy}
          onClick={() => keep(() => api.setSaleModel(articleId, made.file))}><Check size={14} /> Auf der Website zeigen</button>}
        {made && <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy} onClick={() => setMade(null)}>Verwerfen</button>}
        {!made && step && <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy} onClick={compute}>
          <Box size={14} /> {busy ? 'Rechnet …' : sale.model ? 'Neu rechnen' : '3D-Modell rechnen'}</button>}
        {!made && sale.model && <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy}
          onClick={() => keep(() => api.dropSaleModel(articleId))}><Trash2 size={14} /> Wegnehmen</button>}
      </div>
      {error && <span style={{ fontSize: 12, color: 'var(--danger)' }}>{error}</span>}
    </div>
  );
}

/** Der grobe Körper zum Drehen – dieselbe Szene wie am Dokument, ohne Masse. */
function Look({ body }: { body: Body }) {
  const el = useRef<HTMLDivElement>(null);
  useEffect(() => {
    let gone = false;
    let end = () => {};
    void import('@/lib/model-scene').then(async ({ mount }) => {
      if (gone || !el.current) return;
      const scene = await mount(el.current, colors(el.current), () => {});
      if (gone) { scene.dispose(); return; }
      end = scene.dispose;
      scene.body(body);
    });
    return () => { gone = true; end(); };
  }, [body]);
  return <div ref={el} style={{ height: 'clamp(200px, 50vw, 340px)', maxWidth: 640, border: '1px solid var(--border-1)', borderRadius: 'var(--r)',
    background: 'var(--bg-2)', overflow: 'hidden', touchAction: 'none' }} />;
}

/** Die Anleitung, die der QR am Schild offen zeigt – für alle Stücke dieses Artikels. */
function Manual({ articleId, sale }: { articleId: number; sale: ArticleSale }) {
  const qc = useQueryClient();
  return (
    <DocumentField value={sale.manual} label="Anleitung für die Geräteseite" field="Anleitung" required={false}
      target={{ object_id: articleId, field: 'device.manual', extra: {}, label: 'Artikel' }}
      onChange={() => void qc.invalidateQueries({ queryKey: qk.articleSale(articleId) })} />
  );
}

const VIEWS = [['frei', 'Bild'], ['masse', 'Bild mit Massen'], ['eingebaut', 'Bild eingebaut']] as const;

/** Die Bilder des Teils: Dokumente am Artikel. Ohne das erste steht das Teil nicht auf der Website. */
function Pictures({ articleId, sale }: { articleId: number; sale: ArticleSale }) {
  const qc = useQueryClient();
  return VIEWS.map(([view, label]) => (
    <DocumentField key={view} value={sale.pictures[view]} label={label} field={label} required={view === 'frei'}
      target={{ object_id: articleId, part: `article:${view}`, field: 'article.picture', extra: {}, label }}
      onChange={() => void qc.invalidateQueries({ queryKey: qk.articleSale(articleId) })} />
  ));
}

const LANGS = [['fr', 'Französisch'], ['en', 'Englisch'], ['it', 'Italienisch']] as const;
const EMPTY: Wordings = { fr: { name: '', sentence: '' }, en: { name: '', sentence: '' }, it: { name: '', sentence: '' } };

/** Name und Satz je Sprache: die KI schlägt vor, der Mensch übernimmt. Bis dahin steht auf der Website das Deutsche. */
function Translations({ articleId, sale }: { articleId: number; sale: ArticleSale }) {
  const qc = useQueryClient();
  const [said, setSaid] = useState<Wordings>(sale.translations ?? EMPTY);
  const [touched, setTouched] = useState(false);
  const { busy, error, run } = useAction();
  const full = LANGS.every(([l]) => said[l].name.trim());
  const suggest = () => void run(async () => { setSaid(await api.suggestSaleTranslations(articleId)); setTouched(true); });
  const accept = () => void run(async () => {
    qc.setQueryData(qk.articleSale(articleId), await api.setSaleTranslations(articleId, said));
    setTouched(false);
  });
  const change = (l: keyof Wordings, p: Partial<Wordings['fr']>) => { setSaid((x) => ({ ...x, [l]: { ...x[l], ...p } })); setTouched(true); };
  return (
    <div style={{ display: 'grid', gap: 12 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
        <span style={{ flex: '1 1 min(100%, 240px)', fontSize: 13, color: 'var(--fg-2)' }}>
          {touched ? 'Noch nicht übernommen.' : sale.translated ? 'Übersetzt in alle Sprachen der Website.'
            : sale.translations ? 'Name oder Satz haben sich geändert: In den anderen Sprachen steht wieder Deutsch.'
              : 'Noch nicht übersetzt: In den anderen Sprachen steht Deutsch.'}
        </span>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy} onClick={suggest}><Languages size={14} /> Übersetzen</button>
        {full && (touched || !sale.translated) && (
          <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy} onClick={accept}><Check size={14} /> Übernehmen</button>
        )}
      </div>
      {error && <span style={{ fontSize: 12, color: 'var(--danger)' }}>{error}</span>}
      {(full || touched) && LANGS.map(([l, word]) => (
        <div key={l} style={GRID}>
          <Field name={`${l}.name`} label={`Name ${word}`} value={said[l].name} onChange={(name) => change(l, { name })} maxLength={120} />
          <Field name={`${l}.sentence`} label={`Satz ${word}`} value={said[l].sentence} onChange={(sentence) => change(l, { sentence })} maxLength={120} />
        </div>
      ))}
    </div>
  );
}
