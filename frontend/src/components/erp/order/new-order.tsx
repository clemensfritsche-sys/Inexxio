'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api, ApiError } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { NOTHING } from '@/lib/when';
import { qk } from '@/lib/queries';
import { formatObjectId } from '@/lib/utils';
import { Card, DETAIL_PANE, DetailBody, DetailHeader, HeaderAction } from '@/components/erp/detail-frame';
import { Label, Segmented } from '@/components/erp/controls';
import { ObjectSelect } from '@/components/erp/object-select';
import { DayField, Field } from '@/components/form/field';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { findPiece } from '@/components/erp/piece/piece-ui';
import { NO_REMOVALS, removalsOf, removalsOut } from '@/lib/removal-draft';
import { linesOf, linesOut } from '@/lib/order-draft-lines';
import { Removals } from './new-order-removals';
import { FIRST_UNIT, NewOrderLines } from './new-order-lines';
import { findOrders } from './find-orders';
import { ProposalLeft } from '@/components/erp/capture/proposal-left';
import { leftOver, type Proposal } from '@/lib/proposal';
import type { Order } from '@/types';

type OrderLines = NonNullable<Parameters<typeof api.createOrder>[0]['lines']>;

type Currency = 'CHF' | 'EUR';
const CURRENCIES: { value: Currency; label: string }[] = [{ value: 'CHF', label: 'CHF' }, { value: 'EUR', label: 'EUR' }];

/** Ein Datensatz zur Wahl – die Form, die `ObjectSelect` kennt. */
interface Choice { object_id: number; name: string; nr?: string }

/** **Nur Vorlagen mit Fassung** – nach einer ohne kann kein Auftrag laufen (R24). Gemeint ist die
 *  jüngste Fassung, nach der der Auftrag laufen wird: «100000202-2 Rechnung Test 1» – ihre Nummer
 *  mit Strich (`version_nr`, R4) und ihr Name (der Name gehört zur Fassung). */
const findTemplates = (q: string): Promise<Choice[]> => api.templates(q).then((rows) => rows
  .filter((t) => t.versions.length > 0)
  .map((t) => {
    const last = t.versions[t.versions.length - 1];
    return { object_id: t.object_id, name: last.name, nr: last.version_nr };
  }));

const findPeople = (q: string): Promise<Choice[]> => api.searchPeople(q)
  .then((rows) => rows.map((p) => ({ object_id: p.object_id, name: p.name ?? '' })));

const findArticles = (q: string): Promise<Choice[]> => api.articles(q)
  .then((rows) => rows.map((a) => ({ object_id: a.object_id, name: a.name })));

const findOwn = (q: string): Promise<Choice[]> => api.searchCompanies(q)
  .then((rows) => rows.filter((c) => c.is_own).map((c) => ({ object_id: c.object_id, name: c.legal_name })));

const idOf = (raw: string | undefined): number | null => (Number(raw) > 0 ? Number(raw) : null);

/**
 * ►►► **Einen Auftrag anlegen – Anlegen ist Freigeben** (Zielbild 5.2, R24). ◄◄◄ Bis «Anlegen»
 * lebt der Entwurf im Browser: Vorlage (nur mit Fassung, es gilt die jüngste), Person, Titel,
 * fertig bis; beginnt die Vorlage mit neuen Stücken (E10a), dazu Artikel und Anzahl; mit «Aus einem Stück» (E14)
 * das Gerät und was herauskommt; mit vorhandenen gleich eines, wer mag. «Starten» an einer Frist füllt vor (`deadline`). Die Gesellschaft ist die der handelnden Person; alles Weitere am Datensatz.
 * `initial` füllt aus einem Vorschlag vor («Entwurf öffnen»).
 */
export function NewOrder({ initial, proposal, onSaved, onBack }: {
  onSaved: (o: Order) => void; onBack: () => void;
  initial?: Record<string, string> | null;
  /** Der ganze Vorschlag – für das, was hier keinen Platz hat. */
  proposal?: Proposal | null;
}) {
  const [template, setTemplate] = useState<number | null>(idOf(initial?.template));
  const [party, setParty] = useState<number | null>(idOf(initial?.party));
  const [title, setTitle] = useState(initial?.title ?? '');
  const [due, setDue] = useState(initial?.due ?? '');
  const [article, setArticle] = useState<number | null>(idOf(initial?.article));
  const [count, setCount] = useState(initial?.count ?? '1');
  /** Das vorhandene Stück bzw. das Gerät – dieselbe Nummer, die Vorlage sagt, was sie damit tut. */
  const [piece, setPiece] = useState<number | null>(idOf(initial?.piece) ?? idOf(initial?.device));
  const [out, setOut] = useState(() => removalsOf(proposal?.body));
  const [lines, setLines] = useState(() => linesOf(proposal?.body, FIRST_UNIT));
  /** Die Währung der Preise steht immer da und geht immer mit – sie wechselt nie still mit der Anschrift. */
  const [currency, setCurrency] = useState<Currency>(initial?.currency === 'EUR' ? 'EUR' : 'CHF');
  const [refused, setRefused] = useState<Record<string, string>>({});
  // Was sonst am Datensatz gepflegt wird, steht nur da, wenn der Vorschlag es nennt.
  const [business, setBusiness] = useState(initial?.business ?? '');
  const [notBefore, setNotBefore] = useState(initial?.not_before ?? '');
  const [belongs, setBelongs] = useState<number | null>(idOf(initial?.belongs_to));
  const [company, setCompany] = useState<number | null>(idOf(initial?.company));
  const deadline = idOf(initial?.deadline);
  const chosen = useQuery({
    queryKey: qk.template(template ?? 0), enabled: template != null,
    queryFn: ({ signal }) => api.template(template!, { signal }), meta: { what: 'Vorlage' },
  });
  const start = chosen.data?.draft?.start as { pieces?: string } | undefined;
  const makes = start?.pieces === 'new';
  const takes = start?.pieces === 'existing';
  const from = start?.pieces === 'from';
  const removals = removalsOut(out);
  const { busy, error, run } = useAction('Anlegen nicht möglich.');
  const missing = [!template && 'Vorlage', !party && 'Person', makes && !article && 'Artikel',
    makes && !(Number(count) >= 1) && 'Anzahl', from && !piece && 'Gerät', from && !removals.length && 'was ausgebaut wird'].filter(Boolean) as string[];
  // Artikel, Anzahl, Stück und Gerät gibt es nur mit dem passenden Start – solange die Vorlage lädt, ist das offen.
  const known = !!chosen.data || template == null;
  const last = chosen.data?.versions.at(-1);
  const lost = leftOver(proposal, ['template', 'party', 'title', 'due', 'deadline', 'business', 'not_before', 'belongs_to', 'company', 'lines', 'currency',
    ...(!known || makes ? ['article', 'count'] : []), ...(!known || takes ? ['piece'] : []),
    ...(!known || from ? ['device', 'removals'] : []),
    // Der Auftrag läuft immer nach der jüngsten Fassung.
    ...(!known || last?.version_nr === `${template}-${initial?.version}` ? ['version'] : [])]);
  const create = () => run(async () => {
    if (!template || !party) return;
    setRefused({});
    onSaved(await api.createOrder({ template, party, title: title.trim() || null, due: due || null,
      ...(business ? { business: business === 'true' } : {}), not_before: notBefore || null, belongs_to: belongs, company,
      ...(lines.length ? { lines: linesOut(lines) as OrderLines, currency } : {}),
      ...(makes ? { article, count: Number(count) } : {}), ...(takes && piece ? { piece } : {}),
      ...(from ? { device: piece, removals } : {}), ...(deadline ? { deadline } : {}) }));
  }, (e) => { if (e instanceof ApiError) setRefused(e.fields ?? (e.field ? { [e.field]: e.message } : {})); });
  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="order" title={title.trim() || null} placeholder="Neuer Auftrag"
        objectIdText={NOTHING} objectIdHint="Die Objektnummer entsteht beim Anlegen."
        onBack={onBack}
        actions={<HeaderAction label="Anlegen" disabled={busy || missing.length > 0}
          hint={missing.length ? `Es fehlt: ${missing.join(', ')}.` : undefined}
          onClick={() => void create()} />} />
      <div style={DETAIL_PANE}>
        <DetailBody>
          {error && <ErrorText msg={error} />}
          <ProposalLeft items={lost} />
          {deadline && <Quiet>Für die Frist aus dem Dokument {formatObjectId(deadline)} – solange der Auftrag läuft, ruht sie.</Quiet>}
          <Card title="Auftrag">
            <div className="kt-grid2">
              <div>
                <Label missing={!template}>Vorlage</Label>
                <ObjectSelect<Choice> value={template} find={findTemplates} required
                  placeholder="Vorlage – Nummer oder Name" onChange={(id) => setTemplate(id)} />
              </div>
              <div>
                <Label missing={!party}>Für</Label>
                <ObjectSelect<Choice> value={party} find={findPeople} kind="user" scanLabel="Person" required
                  placeholder="Person – Nummer oder Name" onChange={(id) => setParty(id)} />
              </div>
              <Field name="title" label="Titel" value={title} onChange={setTitle} maxLength={200}
                placeholder="Kran Halle 2 prüfen" />
              <DayField name="due" label="Fertig bis" value={due} onChange={setDue} />
              {initial?.not_before && <DayField name="not_before" label="Nicht vor" value={notBefore} onChange={setNotBefore} />}
              {initial?.business && (
                <div>
                  <Label>Bestellt</Label>
                  <Segmented value={business} onChange={setBusiness}
                    options={[{ value: 'true', label: 'Für die Firma' }, { value: 'false', label: 'Privat' }]} />
                </div>
              )}
              {initial?.belongs_to && (
                <div>
                  <Label>Gehört zu</Label>
                  <ObjectSelect<Choice> value={belongs} find={findOrders} emptyOption="Keinem Auftrag"
                    placeholder="Auftrag – Nummer oder Name" onChange={(id) => setBelongs(id)} />
                </div>
              )}
              {initial?.company && (
                <div>
                  <Label>Unsere Gesellschaft</Label>
                  <ObjectSelect<Choice> value={company} find={findOwn} emptyOption="Meine Gesellschaft"
                    placeholder="Gesellschaft – Nummer oder Name" onChange={(id) => setCompany(id)} />
                </div>
              )}
              {makes && (
                <div>
                  <Label missing={!article}>Artikel</Label>
                  <ObjectSelect<Choice> value={article} find={findArticles} required
                    placeholder="Artikel – Nummer oder Name" onChange={(id) => setArticle(id)} />
                </div>
              )}
              {makes && (
                <Field name="count" label="Neue Stücke" value={count} onChange={setCount} decimals={0} required
                  info="So viele Stücke entstehen mit dem Auftrag am Artikel (1–500) – Herkunft «Im Auftrag entstanden»." />
              )}
              {(takes || from) && (
                <div>
                  <Label missing={from && !piece}>{from ? 'Gerät' : 'Stück'}</Label>
                  <ObjectSelect<Choice> value={piece} find={findPiece} kind="object" scanLabel="Stück" required={from}
                    placeholder="Stück – Nummer oder Name" emptyOption={from ? undefined : 'Später am Auftrag greifen'}
                    onChange={(id) => { setPiece(id); setOut(NO_REMOVALS); }} />
                </div>
              )}
            </div>
            {from && piece && <Removals device={piece} draft={out} onChange={setOut} findArticles={findArticles} />}
          </Card>
          {lines.length > 0 && (
            <Card title="Positionen">
              <div style={{ marginBottom: 16 }}>
                <Label>Währung der Preise</Label>
                <Segmented value={currency} onChange={(v) => setCurrency(v === 'EUR' ? 'EUR' : 'CHF')} options={CURRENCIES} />
              </div>
              <NewOrderLines lines={lines} onChange={setLines} currency={currency} refused={refused} />
            </Card>
          )}
        </DetailBody>
      </div>
    </div>
  );
}
