'use client';

import { useState } from 'react';
import { DETAIL_PANE, DetailBody, DetailHeader, HeaderAction } from '@/components/erp/detail-frame';
import { ErrorText } from '@/components/erp/hints';
import { Segmented } from '@/components/erp/controls';
import { DocumentPaper } from '@/components/erp/document-detail';
import { Sheet } from '@/components/erp/document-draft';
import type { PaperOut } from '@/types';
import { useAction } from '@/lib/use-action';
import { NOTHING } from '@/lib/when';

/**
 * ►►► **Die Vorschau eines Papiers – vor der Freigabe.** ◄◄◄ Genau das Papier, das die
 * Handlung hinausgäbe (vom Server in einem zurückgerollten Lauf gerechnet). **Hinaus geht es aus
 * der Eingabe an der Person** («Freigeben und senden», Senden U20) – dort ist dieses Blatt die
 * Vorschau. Nur wo keine Mail gehen kann (kein Postfach der Gesellschaft), legt `onFile` es ab.
 * Gehen mehrere (eine Offerte an zwei Kunden), stehen sie als Wahl nebeneinander.
 */
export function PaperSheet({ papers, onCancel, onFile }: {
  papers: PaperOut[]; onCancel: () => void;
  /** «Nur ablegen»: das Papier entsteht, es geht keine Mail hinaus. Ohne: nur ansehen. */
  onFile?: () => Promise<void>;
}) {
  const [at, setAt] = useState(0);
  const { busy, error, run } = useAction();
  const shown = papers[Math.min(at, papers.length - 1)];
  const title = `${shown.word}${shown.number ? ` ${shown.number}` : ''}`;

  return (
    <Sheet label={title} onClose={onCancel}>
      <DetailHeader type="document" title={title} objectIdText={NOTHING}
        objectIdHint="Die Nummer entsteht mit der Freigabe." onBack={onCancel}
        actions={onFile && <HeaderAction label={busy ? 'Ablegen…' : 'Nur ablegen'} disabled={busy}
          hint="Wird ein Dokument und liegt ab – es geht keine Mail hinaus (kein Postfach verbunden)"
          onClick={() => void run(onFile)} />} />
      <div style={DETAIL_PANE}>
        <DetailBody gap={18}>
          {error && <ErrorText msg={error} />}
          {papers.length > 1 && (
            <Segmented value={String(at)} onChange={(v) => setAt(Number(v))}
              options={papers.map((p, i) => ({ value: String(i), label: `${p.word} ${i + 1}` }))} />
          )}
          <DocumentPaper url={null} mime="text/html" html={shown.html} />
        </DetailBody>
      </div>
    </Sheet>
  );
}
