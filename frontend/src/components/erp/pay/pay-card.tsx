'use client';

/**
 * ►►► **Lohn – EIN Bereich im Personendatensatz** (Lohn-Bauplan §11, Durchlauf 1). ◄◄◄ Drei Kacheln: Anstellung,
 * Personalangaben, Abrechnungen.
 *
 * Oben die **Anstellung** – die Verträge der Zeiterfassung: ein Vertrag ist eine Anstellung, mit
 * Lohn trägt er Funktion, Pensum, Monatslohn, Fristen (`time/time-contracts.Contracts`). Darunter
 * die **Personalangaben** (`StaffFacts`) mit ihrem Stand. Sichtbar wie «Zeit»: nur im eigenen
 * Datensatz und für den Admin (der Server prüft es, `staff_facts.may_see`).
 *
 * **Der Arbeitsvertrag** ist ein gewöhnliches Dokument: «Vertrag verfassen» öffnet den Entwurf
 * (Verfassen, Art «Arbeitsvertrag», Pflichtfeld `staff.contract` am Teil `staff:<Id>`), die Fakten
 * der Anstellung gehen in jede Runde (`compose.contract`). **Unterschrieben** ist er erst mit dem
 * von Hand gezeichneten Scan – das sagt der Vertrag selbst (`contract_document` · `contract_signed`),
 * nach derselben Regel wie die Aufgabe `pay-contract:<Id>` des Admins.
 *
 * Darunter die **Lohnabrechnungen** und die **Zeilen von Hand** (Durchlauf 2a, `pay-lines`), die
 * **Spesenquittungen** und – für den Admin – die **Anmeldungen** EO und Suva (Durchlauf 2b, `pay-time`),
 * der **Austritt** mit seinen Aufgaben, die **Ferienkürzung** (`pay-leaving`) und der **Lohnausweis**
 * (Durchlauf 3, `pay-year`).
 */

import { useCallback, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Banknote, FileSignature, IdCard, ReceiptText } from 'lucide-react';
import { Card, SectionSep, TileRow, TileStack, TodoChip } from '@/components/erp/detail-frame';
import { DraftSheet } from '@/components/erp/document-draft';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { Skeleton } from '@/components/erp/skeleton';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { factOf, todoChanged } from '@/lib/todo';
import type { PersonPayView, StaffFactIn, StaffFactsView, TimeContract, TimeContractIn, TimeView, TodoItem } from '@/types';
import { Contracts } from '../time/time-contracts';
import { HR } from '../time/time-ui';
import { PayCut, PayLeaving } from './pay-leaving';
import { PayLines } from './pay-lines';
import { PayRegistrations } from './pay-time';
import { rejection } from './pay-ui';
import { PayCertificate } from './pay-year';
import { StaffFacts } from './staff-facts';

/**
 * **Nach dem Austritt** (Rolle `user`) bleibt «Lohn» für den Admin, solange die Person Lohnpapiere
 * hat – gefragt wird nur, wenn sie kein Personal mehr ist (`ask`).
 */
export function useFormerPay(person: number | null | undefined, ask: boolean) {
  const { data } = useQuery({
    queryKey: qk.paySlips(person ?? 0),
    queryFn: ({ signal }) => api.personPay(person ?? 0, { signal }),
    enabled: ask && person != null,
    meta: { what: 'Lohnabrechnungen' },
  });
  return !!data && data.slips.length > 0;
}

const INFO = 'Anstellung und Personalangaben für die Lohnabrechnung – sichtbar nur für die Person selbst und '
  + 'die Administration. Was die Person meldet, gilt mit der Bestätigung der Administration.';

/** Steht schon etwas da – eine Abrechnung, eine Zeile, eine Quittung, ein Ausweis oder eine offene Meldung? */
export function hasPay(v: PersonPayView | undefined): boolean {
  return !!v && [v.slips, v.lines, v.expenses, v.registrations, v.certificates, v.vacation_cut].some((x) => (x?.length ?? 0) > 0);
}

export function PayCard({ person, me, todo }: {
  person: number;
  /** Wer gerade arbeitet – unterschreibt den Arbeitsvertrag für die Firma. */
  me?: number | null;
  todo?: TodoItem[];
}) {
  const qc = useQueryClient();
  const time = useQuery({
    queryKey: qk.time(person),
    queryFn: ({ signal }) => api.timeView(person, undefined, { signal }),
    meta: { what: 'Anstellung' },
  });
  const facts = useQuery({
    queryKey: qk.pay(person),
    queryFn: ({ signal }) => api.staffFacts(person, { signal }),
    meta: { what: 'Personalangaben' },
  });
  const [allFacts, setAllFacts] = useState(false);
  const factsShown = allFacts || !!time.data?.contracts.length || !!facts.data?.facts.length || !!todo?.length;
  const pay = useQuery({
    queryKey: qk.paySlips(person),
    queryFn: ({ signal }) => api.personPay(person, { signal }),
    meta: { what: 'Lohnabrechnungen' },
  });
  // ►► **Vor dem ersten Vertrag** gibt es weder Abrechnung noch Spesen noch Lohnausweis: ein Satz statt leerer Kästen. ◄◄
  const begun = !!time.data?.contracts.length || !!todo?.length || !!pay.error || hasPay(pay.data);
  const [compose, setCompose] = useState<TimeContract | null>(null);
  const showTime = useCallback((v: TimeView) => qc.setQueryData(qk.time(person), v), [qc, person]);
  const showFacts = useCallback((v: StaffFactsView) => qc.setQueryData(qk.pay(person), v), [qc, person]);
  /** Eine Handlung – `null` = gespeichert, sonst die Abweisung, wie sie kam. */
  const act = <V,>(fn: () => Promise<V>, show: (v: V) => void) => async (): Promise<unknown> => {
    try {
      show(await fn());
      todoChanged();
      return null;
    } catch (e) {
      return e;
    }
  };
  // Jedes Zeichen steht, wo es zu tun ist: was eine Personalangabe meint, bei den Personalangaben.
  const onFacts = (i: TodoItem) => !!factOf(i) || i.key.startsWith('pay-confirm:');
  const mark = (items: TodoItem[] | undefined) => (items?.length ? <TodoChip items={items} /> : undefined);
  const extra = mark(todo?.filter((i) => !onFacts(i)));
  const failed = time.error ?? facts.error;
  const head = <SectionSep label="Lohn" icon={Banknote} jump anchor="lohn" />;
  if (!time.data || !facts.data) {
    return (
      <>
        {head}
        <Card title="Anstellung" icon={FileSignature} info={INFO} extra={extra}>
          {failed ? <ErrorText msg={rejection(failed, 'Keine Verbindung – nicht geladen.').msg ?? 'Nicht geladen.'} />
            : <Skeleton block={120} lines={4} label="Lohn wird geladen" />}
        </Card>
      </>
    );
  }
  const admin = facts.data.may_admin;
  return (
    <>
      {head}
      <TileRow cols="6-6">
        <TileStack>
          <Card title="Anstellung" icon={FileSignature} info={time.data.vocab.texts.contract} extra={extra}>
            <Contracts view={time.data}
              onContract={(c: TimeContractIn) => act(() => api.timeContract(person, c), showTime)()}
              paper={admin ? { onCompose: setCompose } : undefined} />
            {admin && <>
              <PayRegistrations person={person} todo={todo ?? []} />
              <PayLeaving person={person} me={me} facts={facts.data} time={time.data} todo={todo ?? []} />
              <PayCut person={person} todo={todo ?? []} onTime={showTime} />
            </>}
          </Card>
          {begun && (
            <Card title="Abrechnungen" icon={ReceiptText}>
              <PayLines person={person} admin={admin} todo={todo} />
              {admin && <>
                {HR}
                <PayCertificate person={person} companies={time.data.employers ?? []} todo={todo ?? []} />
              </>}
            </Card>
          )}
        </TileStack>
        <Card title="Personalangaben" icon={IdCard} info={INFO} extra={mark(todo?.filter(onFacts))}>
          {!factsShown ? (
            // Ohne Vertrag braucht der Lohn nichts: eine Zeile statt lauter leerer Angaben.
            <Quiet>Personalangaben, Abrechnungen, Spesen und Lohnausweis beginnen mit dem ersten Vertrag.{' '}
              <button type="button" className="erp-linkbtn" onClick={() => setAllFacts(true)}>Schon eintragen</button></Quiet>
          ) : (
            <StaffFacts view={facts.data} docs={{ person }}
              onWrite={(b: StaffFactIn) => act(() => api.writeStaffFact(person, b), showFacts)()}
              onConfirm={(id: number) => act(() => api.confirmStaffFact(person, id), showFacts)()} />
          )}
        </Card>
      </TileRow>
      {compose && (
        <DraftSheet onCancel={() => setCompose(null)}
          seed={{ source: 'compose', art: 'Arbeitsvertrag',
                  target: { object_id: person, part: `staff:${compose.id}`, field: 'staff.contract', extra: {},
                            label: 'Anstellung', lock: 'Arbeitsvertrag' },
                  compose: { turns: [{ who: 'user', text: 'Arbeitsvertrag für diese Anstellung.' }], current: null,
                             signers: [...(me != null && me !== person ? [me] : []), person], contract: compose.id } }}
          onFiled={() => { setCompose(null); todoChanged(); }} />
      )}
    </>
  );
}
