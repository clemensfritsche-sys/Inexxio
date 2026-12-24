'use client';

import { useState, type ReactNode } from 'react';
import { FilePlus } from 'lucide-react';
import { api } from '@/lib/api';
import { PAPER_WORDS, type InvoiceDraft, type Ref } from '@/lib/mail-draft';
import { day, daySpan } from '@/lib/when';
import { formatAmount } from '@/lib/utils';
import { RefChip } from '@/components/erp/documents';
import { ObjectSelect } from '@/components/erp/object-select';
import { DraftSheet } from '@/components/erp/document-draft';
import { SEP } from '@/lib/words';

/** Eine Zeile der Eingabe – dieselbe Form wie «An», «Cc», «Betreff». */
function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div style={{ display: 'flex', gap: 8, alignItems: 'flex-start', padding: '7px 0',
      borderBottom: '1px solid var(--border-1)' }}>
      <span style={{ width: 84, flex: 'none', fontSize: 12, color: 'var(--fg-3)', paddingTop: 6 }}>{label}</span>
      <div style={{ flex: 1, minWidth: 0, display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
        {children}
      </div>
    </div>
  );
}

/** Dokumente zur Wahl – Nummer, Art oder Name (die Suche des Feeds). Ein vertrauliches nur, wenn
 *  jeder Empfänger in seinem Schloss steht (Entscheid 9 – dieselbe Regel wie `sending.send_problem`). */
const findDocuments = (recipients: number[]) => (q: string) => api.getDocuments(q, 20)
  .then((rows) => rows
    .filter((d) => !d.lock || recipients.every((r) => d.lock!.includes(r)))
    .map((d) => ({ object_id: d.object_id, name: `${d.art}${SEP}${d.name}` })));

/**
 * ►►► **Was eine Mail trägt** (Senden U20): «Betrifft» – die Datensätze, an denen sie im Verlauf
 * steht – und «Dokumente», die sie hinausträgt. Ein vertrauliches Dokument geht nur an Personen in seinem
 * Schloss – die Auswahl bietet es sonst gar nicht an, und der Server weist es am Feld ab.
 * **«Neues ablegen»** öffnet den Entwurf eines Dokuments an der Person; freigegeben steht es hier. ◄◄◄
 */
/** «Betrifft: <Person>» – die Person, an der geschrieben wird, wenn sie nicht Empfänger ist;
 *  `onDrop` = ✕ (fehlt, wenn die Nachricht sonst niemandem gehörte). */
export type HomeChip = { ref: Ref; onDrop: (() => void) | null };

/** Die Zeile «Betrifft»: wo die Nachricht danach steht – sichtbar, nie still angehängt. */
export function Concerns({ home, about, setAbout }: {
  home: HomeChip | null; about: Ref[]; setAbout: (v: Ref[]) => void;
}) {
  if (!home && !about.length) return null;
  return (
    <Row label="Betrifft">
      {home && (
        <RefChip objectId={home.ref.object_id} label={home.ref.name}
          onRemove={home.onDrop ?? undefined} />
      )}
      {about.filter((r) => r.object_id !== home?.ref.object_id).map((r) => (
        <RefChip key={r.object_id} objectId={r.object_id} label={r.name}
          onRemove={() => setAbout(about.filter((x) => x.object_id !== r.object_id))} />
      ))}
    </Row>
  );
}

/**
 * ►►► **Die Zeile «Rechnung» bzw. «Offerte», «Gutschrift», «Storno», die Mahnstufe** – «Rechnung stellen» (Offerte,
 * Anzahlung, Teil; E5a Gutschrift, Storno, Mahnung) am Auftrag legt sie in die Mail: «Senden» heisst
 * dann «Freigeben und senden», die Rechnung bekommt ihre Nummer erst damit (die Vorschau zeigt das
 * Papier ohne Nummer). Das Leistungsdatum steht hier nur als Text – gewählt wird es an EINER Stelle,
 * am Auftrag («Rechnung stellen»), und reist im Entwurf mit. ✕ nimmt sie heraus – dann ist es eine
 * gewöhnliche Mail. ◄◄◄
 */
function InvoiceRow({ invoice, setInvoice }: {
  invoice: InvoiceDraft; setInvoice: (v: InvoiceDraft | null) => void;
}) {
  const paper = invoice.paper ?? 'invoice';
  const service = invoice.service_from
    ? `Leistung ${daySpan(invoice.service_from, invoice.service_to)}`
    : 'Leistung am Rechnungsdatum';
  const share = invoice.percent != null ? `${invoice.percent} %` : invoice.amount ? `CHF ${formatAmount(invoice.amount)}` : '';
  const said = paper === 'offer' ? `gültig bis ${invoice.valid_until ? day(invoice.valid_until) : 'in 30 Tagen'}`
    : paper === 'deposit' ? `${PAPER_WORDS.deposit} ${share}`
      : paper === 'partial' ? `${PAPER_WORDS.partial} ${share}${SEP}${service}`
        : paper === 'credit' ? `zu Rechnung ${invoice.credit?.invoice ?? ''}${SEP}«${invoice.credit?.reason ?? ''}»`
          : paper === 'cancel' ? `Gutschriften${invoice.cancel?.fee ? ' und Rechnung Stornogebühr' : ''}`
            : paper === 'replace' ? `ersetzt die Rechnung ${invoice.replace?.invoice ?? ''}`
            : paper === 'reminder' ? `${invoice.word ?? PAPER_WORDS.reminder} zu Rechnung ${invoice.reminder ?? ''}` : service;
  const label = paper === 'offer' || paper === 'credit' || paper === 'cancel' || paper === 'reminder'
    ? PAPER_WORDS[paper] : PAPER_WORDS.invoice;
  return (
    <Row label={label}>
      <RefChip objectId={invoice.order.object_id} label={invoice.order.name} onRemove={() => setInvoice(null)} />
      <span className="ix-tnum" style={{ fontSize: 12, color: 'var(--fg-3)' }}
        data-tip={`Gewählt am Auftrag unter «${invoice.word ?? PAPER_WORDS[paper]}»`}>
        {said}
      </span>
    </Row>
  );
}

export function AttachedRows({ home, about, setAbout, documents, setDocuments,
  recipients, person, invoice, setInvoice }: {
  home: HomeChip | null;
  about: Ref[]; setAbout: (v: Ref[]) => void;
  documents: Ref[]; setDocuments: (v: Ref[]) => void;
  /** Wer die Mail bekommt (An, Cc, Bcc) – für das Schloss. */
  recipients: number[];
  /** Die Person, an der geschrieben wird – dort hängt ein neues Dokument. */
  person: Ref;
  /** Die Rechnung, die die Mail stellt – `null`: keine. */
  invoice: InvoiceDraft | null; setInvoice: (v: InvoiceDraft | null) => void;
}) {
  const [drafting, setDrafting] = useState(false);
  const add = (id: number | null, opt: Ref | null) => {
    if (id && !documents.some((d) => d.object_id === id)) {
      setDocuments([...documents, { object_id: id, name: opt?.name ?? String(id) }]);
    }
  };
  return (
    <>
      <Concerns home={home} about={about} setAbout={setAbout} />
      {invoice && <InvoiceRow invoice={invoice} setInvoice={setInvoice} />}
      <Row label="Dokumente">
        {documents.map((d) => (
          <RefChip key={d.object_id} objectId={d.object_id} label={d.name}
            onRemove={() => setDocuments(documents.filter((x) => x.object_id !== d.object_id))} />
        ))}
        <span style={{ flex: 1, minWidth: 180 }}>
          <ObjectSelect<Ref> value={null} find={findDocuments(recipients)} kind="object"
            placeholder="Dokument – Nummer oder Name" onChange={add} />
        </span>
        <button type="button" aria-label="Neues ablegen" data-tip="Neues ablegen – Datei, Scan oder Verfassen"
          onClick={() => setDrafting(true)}
          style={{ border: 0, background: 'none', padding: 4, cursor: 'pointer', color: 'var(--fg-3)',
            display: 'inline-flex' }}><FilePlus size={16} /></button>
      </Row>
      {drafting && (
        <DraftSheet seed={{ refs: [{ object_id: person.object_id, label: person.name }] }}
          onCancel={() => setDrafting(false)}
          onFiled={(doc) => { setDrafting(false); add(doc.object_id, { object_id: doc.object_id, name: `${doc.art}${SEP}${doc.name}` }); }} />
      )}
    </>
  );
}
