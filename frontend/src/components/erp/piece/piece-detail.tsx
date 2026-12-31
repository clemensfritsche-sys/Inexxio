'use client';

import { useContext, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowRightLeft, Ban, Combine, ExternalLink, FileSignature, LockKeyhole, MapPin, Printer, QrCode, ReceiptText, Scissors, Tag, Trash2, Undo2, Unlock, X } from 'lucide-react';
import { api, ApiError, type PieceUpdate } from '@/lib/api';
import { qk } from '@/lib/queries';
import { fieldOf, refusalOf, useAction, type Refusal } from '@/lib/use-action';
import { useAutosaveValue } from '@/lib/use-autosave';
import { printHtml } from '@/lib/print-paper';
import { PIECE_WORDS, lookup } from '@/lib/vocab';
import { joined, SEP } from '@/lib/words';
import { NOTHING, day, formatWhen, today } from '@/lib/when';
import { formatAmount } from '@/lib/utils';
import { Card, DetailBody, DetailHeader, ReadField, RecordPane, TileRow, TileStack, TodoChip } from '@/components/erp/detail-frame';
import { IdentText } from '@/components/erp/ident-text';
import { Label } from '@/components/erp/controls';
import { DocumentField } from '@/components/erp/document-field';
import { GateLock } from '@/components/erp/gate-lock';
import { HistoryCard } from '@/components/erp/history';
import { Pinned } from '@/components/erp/pinned';
import { TodoContext, useTodoAt } from '@/lib/todo';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { ObjectSelect } from '@/components/erp/object-select';
import { TodoTiles } from '@/components/erp/overview-ui';
import { RecallCard } from '@/components/erp/recall-card';
import { DetailSkeleton } from '@/components/erp/skeleton';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { DayField, Field } from '@/components/form/field';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { Deadlines } from '@/components/erp/deadlines';
import { PieceAssetCard } from './piece-asset';
import { PieceConformityCard } from './piece-conformity';
import { PieceOverview, useConformity } from './piece-overview';
import { findHolder, findParty, LinePick } from './piece-ui';
import { pieceStatus } from '@/lib/record-status';
import { byUse } from '@/lib/step-work';
import type { Piece } from '@/types';

/**
 * ►►► **Ein Stück** – ein Ding mit eigener Nummer (Neubau E9, Zielbild Teil 4): was es ist (Artikel, Fassung, Inhalt,
 * Los), woher (Lieferant, Kunde, gefunden), was es kostete (Einstand), wo es ist (die Kette der Halter) – und was man
 * mit ihm tun kann: umlagern, sperren, verschrotten (ab einem Verlust mit der zweiten Person, T12). ◄◄◄
 */
export function PieceDetail({ objectId, isAdmin, me }: { objectId: number; isAdmin: boolean; me: number | null }) {
  const query = useQuery({
    queryKey: qk.piece(objectId),
    queryFn: ({ signal }) => api.piece(objectId, { signal }),
    meta: { what: 'Stück' },
  });
  if (!query.data) {
    return query.error
      ? <div className="flex-1 flex items-center justify-center text-sm" style={{ color: 'var(--danger)' }}>{query.error.message}</div>
      : <DetailSkeleton tiles />;
  }
  return <PiecePage key={objectId} piece={query.data} isAdmin={isAdmin} me={me} />;
}

/** Verschrottet oder «gab es nie»: an ihm geschieht nichts mehr. */
const isGone = (piece: Piece) => piece.state === 'scrapped' || piece.state === 'void';

/** Was «Starten» vorbelegt: das Stück – und an einem, das uns gehört, mich («Für», änderbar). */
const startOf = (piece: Piece, me: number | null): Record<string, string> =>
  ({ piece: String(piece.object_id), ...(me && piece.owner?.object_id === piece.company?.object_id ? { party: String(me) } : {}) });

/** Die Seite: Überblick, daneben, was man mit dem Stück tut (Ort, Abteilen, Fristen, Sperren); darunter, was es ist, dann
 *  Mappe, Verbautes und Anlage in einer Reihe, der Verlauf. */
function PiecePage({ piece, isAdmin, me }: { piece: Piece; isAdmin: boolean; me: number | null }) {
  const qc = useQueryClient();
  const put = (p: Piece) => qc.setQueryData(qk.piece(p.object_id), p);
  const label = useAction('Etikett nicht gedruckt.');
  const todo = useContext(TodoContext).get(piece.object_id)?.items ?? [];
  // Mit ihren Punkten braucht die Mappe die ganze Breite, sonst teilt sie die Reihe. Dasselbe Bauteil, nichts beginnt neu.
  const wide = !!useConformity(piece.object_id).data?.points.length;
  const linked = [piece.inside, piece.contains, piece.lot_inside, piece.removed, piece.removed_from].some((x) => x.length > 0);
  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="piece" title={piece.name} objectId={piece.object_id}
        status={pieceStatus(piece.state)}
        actions={(
          <Steady>
            <ActionButton icon={Printer} label="Etikett" disabled={label.busy}
              onClick={() => void label.run(async () => printHtml(await api.pieceLabel(piece.object_id)))} />
          </Steady>
        )} />
      <RecordPane tiles>
        <DetailBody tiles>
          <Pinned objectId={piece.object_id} />
          {label.error && <ErrorText msg={label.error} />}
          <TileRow cols="5-7">
            <PieceOverview piece={piece} />
            <TileStack>
              <Card title="Ort" icon={MapPin} jump anchor="ort" info="Wo das Stück liegt – der direkte Halter, bis zur Person oder Firma. Ein Lagerplatz ist selbst ein Stück.">
                <Place piece={piece} onChanged={put} />
              </Card>
              <Deadlines objectId={piece.object_id} piece called={piece.designation} start={startOf(piece, me)} />
              {piece.may_split && (
                <Card title="Abteilen" icon={Scissors} jump info="Einen Teil als eigenes Stück abteilen – etwa für den Verkauf ab Lager, oder im Auftrag 3 von 100, die nicht gut sind. Der Rest bleibt in diesem Stück. Das neue liegt am selben Ort, mit demselben Zeugnis und allem, was am Ganzen schon gemacht und geprüft ist.">
                  <Split piece={piece} onChanged={put} />
                </Card>
              )}
              {(piece.may_block || piece.may_unblock || piece.may_scrap || piece.scrap_problem || piece.mark_reason) && (
                <Marks piece={piece} onChanged={put} />
              )}
            </TileStack>
          </TileRow>
          <TodoTiles items={todo} />
          <RecallCard objectId={piece.object_id} />
          {piece.may_return && <Returned piece={piece} onChanged={put} />}
          <PieceCard piece={piece} onChanged={put} />
          <div className={wide ? 'erp-tilerow is-fit is-wide' : 'erp-tilerow is-fit'}>
            <PieceConformityCard piece={piece.object_id} name={piece.name} />
            {linked && (
              <Card title="Verbaut" icon={Combine} jump anchor="verbaut" info="Woraus dieses Stück genommen wurde und was in ihm steckt – aus den erledigten Schritten; dazu, was ausgebaut wurde.">
                <Links piece={piece} />
              </Card>
            )}
            {!isGone(piece) && <Plates piece={piece} />}
            {isAdmin && <PieceAssetCard piece={piece.object_id} />}
          </div>
          <HistoryCard objectId={piece.object_id} name={piece.name} />
        </DetailBody>
      </RecordPane>
    </div>
  );
}

/** Die Kachel «Stück»: zuoberst, wie es heisst – frei, änderbar, solange es nicht verschrottet ist; darunter, was es ist. */
function PieceCard({ piece, onChanged }: { piece: Piece; onChanged: (p: Piece) => void }) {
  const [name, setName] = useState(piece.designation ?? '');
  const { status, errorMsg } = useAutosaveValue(name, async (v) => {
    onChanged(await api.updatePiece(piece.object_id, { designation: v.trim() || null }));
  }, piece.object_id);
  return (
    <Card title="Stück" icon={Tag} jump anchor="stueck" extra={<SaveStatusIndicator status={status} errorMsg={errorMsg} />}>
      {isGone(piece) ? piece.designation && <ReadField label="Bezeichnung" value={piece.designation} /> : (
        <div style={{ maxWidth: 520 }}>
          <Field name="designation" label="Bezeichnung" value={name} onChange={setName} maxLength={120}
            info="Etwa «Halle 2, 5 t». Steht auch auf Lieferschein und Prüfprotokoll. Internes gehört in eine Notiz." />
        </div>
      )}
      {piece.may_own && <Owner piece={piece} onChanged={onChanged} />}
      <Facts piece={piece} />
      {piece.may_line && <LateLine piece={piece} onChanged={onChanged} />}
    </Card>
  );
}

/** **Die Rechnung kam nach der Ware**: die Belegzeile zum Nachtragen – daraus kommt der Einstand. Ohne offene Zeile steht nichts da. */
function LateLine({ piece, onChanged }: { piece: Piece; onChanged: (p: Piece) => void }) {
  const party = piece.party?.object_id ?? null;
  const company = piece.company?.object_id ?? null;
  const lines = useQuery({
    queryKey: [...qk.openLines(piece.article.object_id, party), company],
    queryFn: () => api.openLines(piece.article.object_id, party as number, company),
    enabled: party != null,
    meta: { what: 'Belegzeilen' },
  }).data ?? [];
  const [line, setLine] = useState('');
  const { busy, error, setError, run } = useAction('Nicht gespeichert.');
  if (!lines.length) return null;
  return (
    <div style={{ marginTop: 16, display: 'grid', gap: 8, justifyItems: 'start' }}>
      <LinePick lines={lines} value={line} onChange={(v) => { setLine(v); setError(null); }} error={error ?? undefined} />
      <ActionButton icon={ReceiptText} label="Einstand übernehmen" disabled={busy || !line}
        onClick={() => void run(async () => onChanged(await api.updatePiece(piece.object_id, { line: Number(line) })))} />
    </div>
  );
}

/** **Wem es gehört, und seit wann** – leer ist uns; gesetzt, wenn Teile oder eine Maschine von jemand anderem bei uns liegen. Das
 *  Inventar per 31.12. nennt den Besitzer jenes Tages; ist es schon unterschrieben, fragt der Server nach. */
function Owner({ piece, onChanged }: { piece: Piece; onChanged: (p: Piece) => void }) {
  const { busy, run } = useAction('Nicht gespeichert.');
  const [refusal, setRefusal] = useState<Refusal>(null);
  const [asked, setAsked] = useState<PieceUpdate | null>(null);
  const save = (body: PieceUpdate) => {
    setRefusal(null);
    setAsked(null);
    void run(async () => onChanged(await api.updatePiece(piece.object_id, body)), (e) => {
      setRefusal(refusalOf(e, 'Nicht gespeichert.'));
      if (fieldOf(e) === 'sure') setAsked(body);
    });
  };
  const at = (field: string) => (refusal?.field === field ? refusal.msg : null);
  const owner = piece.belongs?.object_id ?? null;
  // Nach einem Verkauf gilt nur ein früherer Tag: der Besitzer geht erst mit ihm hinaus.
  const [draft, setDraft] = useState<number | null | undefined>(undefined);
  const chosen = draft === undefined ? owner : draft;
  return (
    <div style={{ maxWidth: 520, marginTop: 16, display: 'grid', gap: 8 }}>
      <ObjectSelect label={piece.gone ? 'Gehörte vorher' : 'Gehört'} value={chosen} selected={piece.belongs} find={findParty} kind="object"
        opens emptyOption={piece.company} error={at('owner') ?? undefined}
        onChange={(next) => (piece.gone ? setDraft(next) : save({ owner: next }))} />
      {(piece.belongs_since || chosen !== null) && (
        <DayField name="since" label="Seit" value={piece.belongs_since ?? ''} max={today()} error={at('since')}
          info="Der Tag, ab dem Nutzen und Gefahr übergingen, nicht der Tag der Rechnung. Das Inventar per 31.12. nennt den Besitzer jenes Tages."
          onChange={(since) => { if (since) save({ owner: chosen, since }); }} />
      )}
      {asked && refusal && (
        <div style={{ display: 'grid', gap: 8, justifyItems: 'start' }}>
          <Quiet>{refusal.msg}</Quiet>
          <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy} onClick={() => save({ ...asked, sure: true })}>Trotzdem eintragen</button>
        </div>
      )}
      {refusal && !['owner', 'since', 'sure'].includes(refusal.field ?? '') && <ErrorText msg={refusal.msg} />}
      <Quiet>Nur, wenn es jemand anderem gehört und bei uns liegt. Dann zählt es nicht zum Bestand und steht im Inventar ohne Wert. Abgeteilte Stücke haben ihre eigene Angabe.</Quiet>
    </div>
  );
}

/** ►► **Schild und Geräteseite** (Produkte, Stufe 3) ◄◄ – was der QR öffnet, die Anleitung dazu, und die Schilder zum Drucken.
 *  Ein Schild, dem etwas fehlt, sagt was: gedruckt wird nie eines mit Lücke. */
function Plates({ piece }: { piece: Piece }) {
  const list = useQuery({
    queryKey: qk.piecePlates(piece.object_id),
    queryFn: ({ signal }) => api.piecePlates(piece.object_id, { signal }),
    meta: { what: 'Schilder' },
  }).data ?? [];
  const { busy, error, run } = useAction('Schild nicht gedruckt.');
  return (
    <Card title="Schild und Geräteseite" icon={QrCode} jump="Schild" anchor="schild"
      info="Der QR auf Schild und Etikett öffnet die Geräteseite: anrufen, Teil finden, Anleitung lesen. Die sechs Zeichen dahinter kennt nur, wer davor steht.">
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <a className="erp-actbtn erp-actbtn-neutral" style={{ alignSelf: 'flex-start' }} href={piece.tag} target="_blank" rel="noreferrer">
          <ExternalLink size={14} /> Geräteseite öffnen</a>
        <DocumentField value={piece.manual?.object_id ?? null} label="Anleitung" field="Anleitung" required={false}
          target={{ object_id: piece.object_id, field: 'device.manual', extra: {}, label: 'Stück' }} />
        <Quiet>Leer = die Anleitung aus der Mappe, sonst die vom Artikel.</Quiet>
        {list.map((p) => (
          <div key={p.kind} style={{ display: 'flex', gap: 12, alignItems: 'center' }}>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontSize: 14, fontWeight: 600, color: 'var(--fg-1)' }}>{p.name} <span className="ix-tnum" style={{ fontWeight: 400, color: 'var(--fg-3)' }}>{p.size}</span></div>
              <div style={{ fontSize: 13, color: 'var(--fg-2)' }}>{p.problem ?? p.use}</div>
            </div>
            {!p.problem && (
              <ActionButton icon={Printer} label={`${p.name} drucken`} disabled={busy}
                onClick={() => void run(async () => printHtml(await api.piecePlate(piece.object_id, p.kind)))} />
            )}
          </div>
        ))}
        {error && <ErrorText msg={error} />}
      </div>
    </Card>
  );
}

/** Was es ist und woher – nur gelesen; das Zeugnis als Dokument im Feld `piece.certificate`. */
function Facts({ piece }: { piece: Piece }) {
  const origin = lookup(PIECE_WORDS.origin_all, piece.origin) ?? piece.origin;
  const w = formatWhen(piece.created_at);
  return (
    <div className="erp-facts">
      <ReadField label="Artikel" value={<span><ObjId value={piece.article.object_id} /> {piece.article.name}</span>} />
      <ReadField label="Fassung" value={<IdentText text={piece.version_nr} />} mono
        autoHint="Nach dieser Fassung entstand das Stück – sie bleibt seine (R25)." />
      {piece.version_locked && (
        <ReadField label="Fassung gesperrt" value="Zählt nicht als Bestand"
          autoHint="Diese Fassung ist gesperrt: das Stück geht in keinen Auftrag und wird nicht verbaut (T10). Verschrotten oder als Muster behalten." />
      )}
      <ReadField label="Inhalt" value={String(Number(piece.content))} unit={piece.unit} mono />
      {Number(piece.rest) !== Number(piece.content) && (
        <ReadField label="Rest" value={String(Number(piece.rest))} unit={piece.unit} mono
          autoHint="Inhalt weniger, was Schritte daraus genommen haben (E12). Bei 0 ist das Stück aufgebraucht." />
      )}
      <ReadField label="Los / Charge-Nr." value={piece.lot ?? NOTHING} />
      <ReadField label="Herkunft" value={[origin, piece.reason].filter(Boolean).join(SEP)} />
      <ReadField label={piece.origin === 'customer' ? 'Kunde' : 'Lieferant'}
        value={piece.party ? <span><ObjId value={piece.party.object_id} /> {piece.party.name}</span> : NOTHING} />
      {(!piece.may_own || piece.gone) && (
        <ReadField label="Gehört" value={piece.owner ? <span><ObjId value={piece.owner.object_id} /> {piece.owner.name}</span> : NOTHING}
          autoHint="Ein Stück vom Kunden bleibt seins, auch bei uns (R15) – es zählt nie zum Bestand." />
      )}
      <ReadField label="Eingang" value={<span data-tip={w.title}>{w.text}</span>} />
      <ReadField label="Einstand" value={piece.cost == null ? 'Ohne Preis' : `CHF ${formatAmount(piece.cost)}`} mono
        autoHint={piece.line ? `Aus der Belegzeile: ${piece.line}` : 'Ohne Belegzeile einer Lieferantenrechnung – kein Einstand. Kommt die Rechnung nach der Ware, steht ihre Zeile darunter zur Wahl.'} />
      {piece.bill && (
        <ReadField label="Lieferantenrechnung" value={<span><ObjId value={piece.bill.object_id} /> {piece.bill.name}</span>}
          autoHint="Das Papier, aus dessen Ware-Zeile das Stück eingegangen ist." />
      )}
      {piece.unchecked && (
        <ReadField label="Hinaus mit Grund" value={<IdentText text={piece.unchecked} />}
          autoHint="Es ging hinaus, obwohl etwas dagegen sprach: der Grund, was es war, von wem und wann." />
      )}
      {piece.delivered && <ReadField label="Geliefert" value={day(piece.delivered)} />}
      {piece.legal_until && (
        <ReadField label="Gewährleistung bis" value={day(piece.legal_until)}
          autoHint="Die gesetzliche Gewährleistung, ab der Lieferung." />
      )}
      {piece.warranty_until && (
        <ReadField label="Garantie bis" value={day(piece.warranty_until)}
          autoHint="Unsere Garantie, zusätzlich zur Gewährleistung – mit Verlängerungen." />
      )}
      {piece.work_until && (
        <ReadField label="Letzte Reparatur gedeckt bis" value={day(piece.work_until)}
          autoHint={`Nur die Arbeit der Reparatur vom ${day(piece.work_from)}. Das Gerät selbst zählt ab der Lieferung.`} />
      )}
      {piece.rented && (
        <ReadField label="Vermietet seit" value={<span><ObjId value={piece.rented.object_id} /> {joined([piece.rented.name, piece.rented_since ? day(piece.rented_since) : null])}</span>}
          autoHint="Der Mietvertrag ist der Auftrag, unter dem das Gerät zum Kunden ging." />
      )}
      {piece.order && (
        <ReadField label="Im Auftrag" value={<span><ObjId value={piece.order.object_id} /> {piece.order.name}</span>} />
      )}
      <div className="is-two"><DocumentField value={piece.certificate?.object_id ?? null} label="Zeugnis" field="Zeugnis"
        required={piece.needs_certificate} seed={{ art: 'Zeugnis' }}
        target={{ object_id: piece.object_id, field: 'piece.certificate', extra: {}, label: 'Stück' }} /></div>
    </div>
  );
}

/** **Abteilen** – eine Menge wird ein neues Stück (gleicher Artikel, gleiche Fassung, gleiches Los). */
function Split({ piece, onChanged }: { piece: Piece; onChanged: (p: Piece) => void }) {
  const [quantity, setQuantity] = useState('');
  const [made, setMade] = useState<number | null>(null);
  const act = useAction('Nicht abgeteilt.');
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
        <div style={{ flex: '1 1 160px', minWidth: 0, maxWidth: 260 }}>
          <Field name="quantity" label={`Menge (${piece.unit})`} value={quantity} onChange={setQuantity}
            info="Weniger als der Rest – das neue Stück bekommt diese Menge." />
        </div>
        <Steady>
          <ActionButton icon={Scissors} label="Abteilen" worded height={ACT_H.main} disabled={act.busy || !quantity.trim()}
            onClick={() => void act.run(async () => {
              const made = await api.splitPiece(piece.object_id, quantity.trim());
              setMade(made.object_id);
              setQuantity('');
              onChanged(await api.piece(piece.object_id));
            })} />
        </Steady>
      </div>
      {made != null && <Quiet>Abgeteilt als <ObjId value={made} />.</Quiet>}
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** **Der Ort**: die Kette der Halter, darunter «Umlagern» – ein Lagerplatz (Stück), eine Person oder Firma. */
function Place({ piece, onChanged }: { piece: Piece; onChanged: (p: Piece) => void }) {
  const [to, setTo] = useState<number | null>(null);
  /** Was dagegen spricht (offene Arbeit, Geld, keine gute Prüfung) – der Satz des Servers; dann gehört ein Grund dazu. */
  const [ask, setAsk] = useState<string | null>(null);
  const [reason, setReason] = useState('');
  const { busy, error, setError, run } = useAction('Nicht umgelagert.');
  const close = () => { setAsk(null); setReason(''); setError(null); };
  const go = () => void run(async () => {
    onChanged(await api.movePiece(piece.object_id, { holder: to as number, scanned: false, reason: reason.trim() || null }));
    setTo(null); close();
  }, (e) => { if (e instanceof ApiError && e.field === 'reason') { setAsk(e.message); setError(null); } });
  const final = isGone(piece);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {piece.chain.length ? (
        <div style={{ fontSize: 14, color: 'var(--fg-2)', display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'baseline' }}>
          {piece.chain.map((h, i) => (
            <span key={h.object_id} style={{ display: 'inline-flex', gap: 6, alignItems: 'baseline' }}>
              {i > 0 && <span style={{ color: 'var(--fg-4)' }}>in</span>}
              <ObjId value={h.object_id} /> <span style={{ color: 'var(--fg-1)' }}><IdentText text={h.name} /></span>
            </span>
          ))}
        </div>
      ) : <Quiet>Noch an keinem Ort.</Quiet>}
      {!final && (
        <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <div style={{ flex: '1 1 260px', minWidth: 0 }}>
            <ObjectSelect label="Umlagern nach" value={to} onChange={(id) => { setTo(id); close(); }} find={findHolder} kind="object"
              placeholder="Lagerplatz, Person oder Firma – Nummer oder Name" scanLabel="Ort" />
          </div>
          <Steady>
            <ActionButton icon={ask ? X : ArrowRightLeft} label={ask ? 'Schliessen' : 'Umlagern'} tone={ask ? undefined : 'primary'}
              height={ACT_H.main} disabled={busy || to == null} onClick={ask ? close : go} />
          </Steady>
        </div>
      )}
      {ask && (
        <div className="erp-box">
          <span style={{ fontSize: 13.5, color: 'var(--fg-1)' }}>{ask}</span>
          <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={500} required
            info="Steht mit Ihrem Namen im Verlauf." />
          <Steady>
            <ActionButton icon={ArrowRightLeft} label="Trotzdem umlagern" worded tone="primary" height={ACT_H.main}
              disabled={busy || !reason.trim()} onClick={go} />
          </Steady>
        </div>
      )}
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/**
 * **Sperren, Sperre aufheben, verschrotten** – je mit Grund. Nach dem Verschrotten geschieht am Stück nichts mehr
 * (R7); ein Versehen wird zurückgenommen, mit Grund. Ab einem Verlust über der
 * Grenze braucht es die zweite Person (T12, wie beim Lohn): der Auftrag zum Verschrotten als Papier, das sie
 * unterschreibt – bis dahin steht der Satz des Servers statt des Knopfs.
 */
function Marks({ piece, onChanged }: { piece: Piece; onChanged: (p: Piece) => void }) {
  const [reason, setReason] = useState('');
  const [also, setAlso] = useState<number[]>([]);
  const act = useAction('Nicht gespeichert.');
  const go = (fn: (why: string) => Promise<Piece>) =>
    void act.run(async () => { onChanged(await fn(reason.trim())); setReason(''); setAlso([]); });
  const paper = () => void act.run(async () => {
    await api.scrapPaper(piece.object_id, reason.trim());
    onChanged(await api.piece(piece.object_id));
  });
  const final = isGone(piece);
  const todo = useTodoAt('sperre', piece.object_id);
  return (
    <Card title={final ? (piece.state === 'void' ? 'Gab es nie' : 'Verschrottet') : 'Sperren und verschrotten'} icon={LockKeyhole} jump={final ? true : 'Sperren'} anchor="sperre"
      extra={todo.length > 0 && <> <TodoChip items={todo} /></>}>
      {piece.mark_reason && (
        <div style={{ fontSize: 14, color: 'var(--fg-2)', overflowWrap: 'anywhere' }}>
          {final ? piece.mark_reason : `Gesperrt: ${piece.mark_reason}`}
        </div>
      )}
      {piece.release_note && <Quiet>{piece.release_note}</Quiet>}
      {piece.unblock_problem && <GateLock sentence={piece.unblock_problem} />}
      {piece.paper && (
        <div style={{ fontSize: 13, color: 'var(--fg-2)' }}>
          Auftrag zum Verschrotten <ObjId value={piece.paper.object_id} />
          {SEP}{PAPER_WORDS[piece.paper_state] ?? piece.paper_state}
        </div>
      )}
      {!final && (
        <>
          <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={500}
            info="Pflicht – steht am Stück und im Verlauf." />
          {piece.may_block && <Related piece={piece} also={also} set={setAlso} />}
          <Steady>
            <div className="ix-actions" style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              {piece.may_block && <ActionButton icon={Ban} label="Sperren" worded height={ACT_H.inline}
                disabled={act.busy || !reason.trim()} onClick={() => go((r) => api.blockPiece(piece.object_id, r, also))} />}
              {piece.may_unblock && <ActionButton icon={Unlock} label="Sperre aufheben" worded height={ACT_H.inline}
                disabled={act.busy || !reason.trim()} onClick={() => go((r) => api.unblockPiece(piece.object_id, r))} />}
              {piece.may_paper && <ActionButton icon={FileSignature} label="Auftrag zum Verschrotten erstellen" worded
                height={ACT_H.inline} disabled={act.busy || !reason.trim()} onClick={paper} />}
              {piece.may_scrap && <ActionButton icon={Trash2} label="Verschrotten" worded tone="danger" height={ACT_H.inline}
                tip="Danach geschieht am Stück nichts mehr. Ein Versehen lässt sich mit Grund zurücknehmen."
                disabled={act.busy || !reason.trim()} onClick={() => go((r) => api.scrapPiece(piece.object_id, r))} />}
            </div>
          </Steady>
          {!piece.may_scrap && piece.scrap_problem && <GateLock sentence={piece.scrap_problem} />}
        </>
      )}
      {piece.may_restore && (
        <>
          <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={500} required placeholder="Falsches Stück angetippt"
            info="Beides bleibt im Verlauf, und das Stück ist wieder, wo es davor war." />
          <Steady>
            <ActionButton icon={Undo2} label="Zurücknehmen" worded height={ACT_H.inline} disabled={act.busy || !reason.trim()}
              onClick={() => go((r) => api.restorePiece(piece.object_id, r))} />
          </Steady>
        </>
      )}
      {piece.restore_problem && <GateLock sentence={piece.restore_problem} />}
      {act.error && <ErrorText msg={act.error} />}
    </Card>
  );
}

/** ►► **Was mitgesperrt werden kann** ◄◄ – was früher davon abgeteilt wurde, und die übrigen Stücke desselben Loses. Nichts ist
 *  vorgewählt: wer 3 schlechte von 97 guten abteilt, meint nur die 3. */
function Related({ piece, also, set }: { piece: Piece; also: number[]; set: (nrs: number[]) => void }) {
  if (!piece.related?.length) return null;
  return (
    <div data-field="also" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <Label>Beim Sperren auch</Label>
      {piece.related.map((r) => (
        <label key={r.object_id} style={{ display: 'flex', gap: 8, alignItems: 'baseline', cursor: 'pointer', fontSize: 14 }}>
          <input type="checkbox" checked={also.includes(r.object_id)}
            onChange={(e) => set(e.target.checked ? [...also, r.object_id] : also.filter((x) => x !== r.object_id))} />
          <span style={{ minWidth: 0, overflowWrap: 'anywhere' }}>
            {Number(r.content)} {r.unit} <ObjId value={r.object_id} />
            {r.place && <>{SEP}<span style={{ fontWeight: r.outside ? 600 : undefined }}>{r.place.name}</span></>}
          </span>
        </label>
      ))}
    </div>
  );
}

/**
 * ►► **Zurückgenommen** – der Kunde gab ein geliefertes Stück zurück. ◄◄ Ab jetzt gehört es wieder uns und liegt bei uns; gut
 * zum Verkaufen oder gesperrt, entscheidet der Mensch. Das Geld geht getrennt zurück (Gutschrift am Auftrag).
 */
function Returned({ piece, onChanged }: { piece: Piece; onChanged: (p: Piece) => void }) {
  const [reason, setReason] = useState('');
  const act = useAction('Nicht zurückgenommen.');
  const go = (blocked: boolean) => void act.run(async () => {
    onChanged(await api.returnPiece(piece.object_id, { reason: reason.trim(), blocked, scanned: false }));
  });
  return (
    <Card title="Zurückgenommen?" icon={Undo2} jump="Zurück" anchor="zurueck"
      info="Der Kunde gab das Stück zurück. Es gehört danach wieder uns. Das Geld geht getrennt zurück: Gutschrift am Auftrag.">
      {piece.sold_order != null && <Quiet>Geliefert mit Auftrag <ObjId value={piece.sold_order.object_id} label={piece.sold_order.name} /></Quiet>}
      <Field name="reason" label="Warum kam es zurück?" value={reason} onChange={setReason} maxLength={500} required
        info="Steht mit Ihrem Namen im Verlauf." />
      <Steady>
        <div className="ix-actions" style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <ActionButton icon={Undo2} label="Zurück, gut" worded tone="primary" height={ACT_H.main} disabled={act.busy || !reason.trim()} onClick={() => go(false)} />
          <ActionButton icon={Ban} label="Zurück, gesperrt" worded height={ACT_H.main} disabled={act.busy || !reason.trim()} onClick={() => go(true)} />
        </div>
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </Card>
  );
}

const PAPER_WORDS: Record<string, string> = {
  none: NOTHING, waiting: 'wartet auf die Unterschrift', signed: 'unterschrieben', declined: 'abgelehnt',
};

type Link = Piece['inside'][number];

/** **Steckt in · Enthält · Wo steckt das Los** (R11, R72) – je Entnahme das andere Stück (oder der Auftrag), Menge, wann. */
function Links({ piece }: { piece: Piece }) {
  // Ein Betriebsmittel steckt in nichts: es hat geholfen (ohne Menge, `lib/step-work.byUse`).
  const [inside, contains] = [byUse(piece.inside), byUse(piece.contains)];
  const groups: [string, Link[]][] = [['Steckt in', inside.material], ['Gebraucht für', inside.tools],
    ['Enthält', contains.material], ['Gemacht mit', contains.tools],
    ['Ausgebaut', piece.removed], ['Ausgebaut aus', piece.removed_from],
    [`Wo steckt das Los ${piece.lot ?? ''}`.trim(), piece.lot_inside]];
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {groups.filter(([, rows]) => rows.length).map(([title, rows]) => (
        <div key={title} style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          <span className="ix-micro">{title}</span>
          {rows.map((l, k) => {
            const w = formatWhen(l.at);
            return (
              <div key={k} style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 13.5 }}>
                {l.piece ? <span><ObjId value={l.piece.object_id} /> <IdentText text={l.piece.name} /></span> : <span>am Auftrag</span>}
                <span style={{ color: 'var(--fg-3)' }}>
                  {l.quantity != null ? `${Number(l.quantity)} ${l.unit}` : 'belegt'}{SEP}Auftrag <ObjId value={l.order.object_id} />
                </span>
                <span style={{ color: 'var(--fg-3)', fontSize: 12.5 }} data-tip={w.title}>{w.text}</span>
              </div>
            );
          })}
        </div>
      ))}
    </div>
  );
}
