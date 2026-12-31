'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ClipboardList, Globe, LayoutDashboard, Receipt } from 'lucide-react';
import { api } from '@/lib/api';
import { ASKED, useAction, fieldsOf } from '@/lib/use-action';
import { dayInText, NOTHING } from '@/lib/when';
import { qk } from '@/lib/queries';
import { formatObjectId } from '@/lib/utils';
import { Card, DetailBody, DetailHeader, HeaderAction, TileRow, TileStack, TILES_PANE } from '@/components/erp/detail-frame';
import { AnywayButton, Label, Segmented } from '@/components/erp/controls';
import { ObjectSelect } from '@/components/erp/object-select';
import { DayField, Field } from '@/components/form/field';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { findPiece } from '@/components/erp/piece/piece-ui';
import { NO_REMOVALS, removalsOf, removalsOut } from '@/lib/removal-draft';
import { linesOf, linesOut } from '@/lib/order-draft-lines';
import { Removals } from './new-order-removals';
import { FIRST_UNIT, NewOrderLines } from './new-order-lines';
import { ProposalLeft } from '@/components/erp/capture/proposal-left';
import { IdentText } from '@/components/erp/ident-text';
import { joined } from '@/lib/words';
import { leftOver, type Proposal } from '@/lib/proposal';
import { findArticles, findOrders, findPeople, type Choice as Found } from '@/lib/find';
import type { Order } from '@/types';

type OrderLines = NonNullable<Parameters<typeof api.createOrder>[0]['lines']>;

type Currency = 'CHF' | 'EUR';
const CURRENCIES: { value: Currency; label: string }[] = [{ value: 'CHF', label: 'CHF' }, { value: 'EUR', label: 'EUR' }];

/** Ein Datensatz zur Wahl – die Form, die `ObjectSelect` kennt. */
type Choice = Found & { nr?: string };

/** **Nur Vorlagen mit Fassung** – nach einer ohne kann kein Auftrag laufen (R24). Gemeint ist die
 *  jüngste Fassung, nach der der Auftrag laufen wird: «100000202-2 Rechnung Test 1» – ihre Nummer
 *  mit Strich (`version_nr`, R4) und ihr Name (der Name gehört zur Fassung). */
const findTemplates = (q: string): Promise<Choice[]> => api.templates(q).then((rows) => rows
  .filter((t) => t.versions.length > 0)
  .map((t) => {
    const last = t.versions[t.versions.length - 1];
    return { object_id: t.object_id, name: last.name, nr: last.version_nr };
  }));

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
export function NewOrder({ initial, proposal, onSaved }: {
  onSaved: (o: Order) => void;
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
  /** Die Anfrage der Website, aus der er entsteht – ihr Text steht hier zum Nachlesen. */
  const inquiry = idOf(initial?.inquiry);
  const chosen = useQuery({
    queryKey: qk.template(template ?? 0), enabled: template != null,
    queryFn: ({ signal }) => api.template(template!, { signal }), meta: { what: 'Vorlage' },
  });
  const asked = useQuery({
    queryKey: qk.inquiry(inquiry ?? 0), enabled: inquiry != null,
    queryFn: ({ signal }) => api.inquiryDraft(inquiry!, { signal }), meta: { what: 'Anfrage' },
  });
  const start = chosen.data?.draft?.start as { pieces?: string } | undefined;
  /** Verlangt die Vorlage Geld vorher (Zusage oder Anzahlung), entstehen neue Stücke erst danach, am Auftrag. */
  const billing = String(chosen.data?.draft?.billing ?? '');
  const later = start?.pieces === 'new' && (billing === 'offer' || billing === 'deposit');
  const makes = start?.pieces === 'new' && !later;
  const takes = start?.pieces === 'existing';
  const from = start?.pieces === 'from';
  const removals = removalsOut(out);
  const { busy, error, run } = useAction('Anlegen nicht möglich.');
  const missing = [!template && 'Vorlage', !party && 'Person', makes && !article && 'Artikel',
    makes && !(Number(count) >= 1) && 'Anzahl', from && !piece && 'Gerät', from && !removals.length && 'was ausgebaut wird',
    lines.some((l) => !l.price.trim()) && 'Preis'].filter(Boolean) as string[];
  // Artikel, Anzahl, Stück und Gerät gibt es nur mit dem passenden Start – solange die Vorlage lädt, ist das offen.
  const known = !!chosen.data || template == null;
  const last = chosen.data?.versions.at(-1);
  const lost = leftOver(proposal, ['template', 'party', 'title', 'due', 'deadline', 'business', 'not_before', 'belongs_to', 'company', 'lines', 'currency', 'inquiry',
    ...(!known || makes ? ['article', 'count'] : []), ...(!known || takes ? ['piece'] : []),
    ...(!known || from ? ['device', 'removals'] : []),
    // Der Auftrag läuft immer nach der jüngsten Fassung.
    ...(!known || last?.version_nr === `${template}-${initial?.version}` ? ['version'] : [])]);
  const create = (sure = false) => run(async () => {
    if (!template || !party) return;
    setRefused({});
    onSaved(await api.createOrder({ sure, template, party, title: title.trim() || null, due: due || null,
      ...(business ? { business: business === 'true' } : {}), not_before: notBefore || null, belongs_to: belongs, company,
      ...(lines.length ? { lines: linesOut(lines) as OrderLines, currency } : {}),
      ...(makes ? { article, count: Number(count) } : {}), ...(takes && piece ? { piece } : {}),
      ...(from ? { device: piece, removals } : {}), ...(deadline ? { deadline } : {}), ...(inquiry ? { inquiry } : {}) }));
  }, (e) => setRefused(fieldsOf(e)));
  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="order" title={title.trim() || null} placeholder="Neuer Auftrag"
        objectIdText={NOTHING} objectIdHint="Die Objektnummer entsteht beim Anlegen."
        actions={<HeaderAction label="Anlegen" disabled={busy || missing.length > 0}
          hint={missing.length ? `Es fehlt: ${missing.join(', ')}.` : undefined}
          onClick={() => void create()} />} />
      <div style={TILES_PANE}>
        <DetailBody tiles>
          {error && <ErrorText msg={error} />}
          {refused[ASKED] && (
            <div><AnywayButton label="Trotzdem anlegen" busy={busy} onClick={() => void create(true)} /></div>
          )}
          <ProposalLeft items={lost} missing={missing} />
          {deadline && <Quiet>Für die Frist aus dem Dokument <IdentText text={formatObjectId(deadline)} /> – solange der Auftrag läuft, ruht sie.</Quiet>}
          <TileRow cols="5-7">
            <TileStack>
              <DraftOverview title={title} due={due} missing={missing} flow={last?.version_nr ?? null} />
              {asked.data && (
                <Card title="Anfrage" icon={Globe}>
                  <div style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{asked.data.text}</div>
                </Card>
              )}
            </TileStack>
            <TileStack>
              <Card title="Auftrag" icon={ClipboardList}>
                <div className="kt-grid2">
                  <div style={{ gridColumn: '1 / -1' }}>
                    <ObjectSelect<Choice> label="Vorlage" value={template} find={findTemplates} required
                      placeholder="Nummer oder Name" onChange={(id) => setTemplate(id)} />
                  </div>
                  <div style={{ gridColumn: '1 / -1' }}>
                    <ObjectSelect<Choice> label="Für" value={party} find={findPeople} kind="user" scanLabel="Person" required
                      placeholder="Nummer oder Name" onChange={(id) => setParty(id)} />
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
                    <ObjectSelect<Choice> label="Gehört zu" value={belongs} find={findOrders} emptyOption="Keinem Auftrag"
                      placeholder="Nummer oder Name" onChange={(id) => setBelongs(id)} />
                  )}
                  {initial?.company && (
                    <ObjectSelect<Choice> label="Unsere Gesellschaft" value={company} find={findOwn} required
                      placeholder="Nummer oder Name" onChange={(id) => setCompany(id)} />
                  )}
                  {makes && (
                    <ObjectSelect<Choice> label="Artikel" value={article} find={findArticles} required
                      placeholder="Nummer oder Name" onChange={(id) => setArticle(id)} />
                  )}
                  {makes && (
                    <Field name="count" label="Neue Stücke" value={count} onChange={setCount} decimals={0} required
                      info="So viele Stücke entstehen mit dem Auftrag am Artikel (1–500) – Herkunft «Im Auftrag entstanden»." />
                  )}
                  {(takes || from) && (
                    <ObjectSelect<Choice> label={from ? 'Gerät' : 'Stück'} value={piece} find={findPiece} kind="object" scanLabel="Stück" required={from}
                      placeholder="Nummer oder Name" emptyOption={from ? undefined : 'Später am Auftrag greifen'}
                      onChange={(id) => { setPiece(id); setOut(NO_REMOVALS); }} />
                  )}
                </div>
                {later && <Quiet>Die neuen Stücke entstehen erst nach der {billing === 'deposit' ? 'Anzahlung' : 'Zusage'}, am Auftrag mit «Stücke anlegen».</Quiet>}
                {from && piece && <Removals device={piece} draft={out} onChange={setOut} findArticles={findArticles} />}
              </Card>
              {lines.length > 0 && (
                <Card title="Positionen" icon={Receipt}>
                  <div style={{ marginBottom: 16 }}>
                    <Label>Währung der Preise</Label>
                    <Segmented value={currency} onChange={(v) => setCurrency(v === 'EUR' ? 'EUR' : 'CHF')} options={CURRENCIES} />
                  </div>
                  <NewOrderLines lines={lines} onChange={setLines} currency={currency} refused={refused} />
                </Card>
              )}
            </TileStack>
          </TileRow>
        </DetailBody>
      </div>
    </div>
  );
}

/** Der Überblick des Entwurfs: was bis «Anlegen» noch fehlt – am Handy gibt es keinen Hover am Knopf. */
function DraftOverview({ title, due, missing, flow }: { title: string; due: string; missing: string[]; flow: string | null }) {
  return (
    <Card title="Überblick" icon={LayoutDashboard} dark>
      <div className="erp-who"><div>
        <b>{title.trim() || 'Neuer Auftrag'}</b>
        <span className="erp-lab"><IdentText text={joined([flow ? `nach ${flow}` : null, due ? `fertig bis ${dayInText(due)}` : null])} /></span>
      </div></div>
      <div className="erp-nums">
        <div><span className="erp-big">{missing.length || 'Bereit'}</span>
          <span className="erp-lab">{missing.length ? `${missing.length === 1 ? 'Angabe fehlt' : 'Angaben fehlen'} noch: ${missing.join(', ')}`
            : 'zum Anlegen'}</span></div>
      </div>
    </Card>
  );
}
