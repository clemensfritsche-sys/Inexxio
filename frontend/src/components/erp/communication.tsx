'use client';

/**
 * ►►► **Kommunikation – der Verlauf und die eine Eingabe** (CRM Schritt 2). ◄◄◄
 *
 * Alles ist eine Nachricht, und die Oberfläche kennt keine Art: jede hat dieselbe Zeile
 * (`timeline.MessageRow`: Symbol aus dem Kanal, Betreff und wer, Stand, Uhrzeit), der Text darunter –
 * **bläulich**, was von uns hinausging (`ours`). Ob sie offen oder überfällig ist, sagt der Server;
 * gerechnet wird hier nichts.
 *
 * Die Eingabe hat für E-Mail, Anruf und Intern **dieselbe Form** (Von → An → Betreff → Text →
 * Zeitpunkt). Die drei Knöpfe wählen nur den Kanal und belegen vor. **Geschrieben wird nur
 * im eigenen Namen** – oder, bei einer E-Mail, in dem einer eigenen Gesellschaft: «Von»
 * ist ein Chip wie «An» und wählt unter den **verbundenen** Postfächern.
 *
 * Wer an wen, mit Adressen, steht im Hover. Ein «Antwort auf» gibt es nicht: «Antworten» belegt den
 * **festen** Betreff («Re: » davor, wie Gmail) und **alle** Beteiligten vor (`reply_all`); nur der Absender
 * lässt sich nicht entfernen. Die Antwort erledigt alle offenen Nachrichten dieses Betreffs – das sagt der
 * Server. **Der Zustand steht an der Nachricht** als Etikett: gelb offen, rot überfällig.
 *
 * **Jede Nachricht hat einen Betreff** – eine Regel für alles, der Dienst verlangt ihn.
 * Steht eine Nachricht offen, ist die Eingabe schon die Antwort darauf (✕ = neu).
 * **Intern heisst intern**: angeboten werden nur Mitarbeiter.
 *
 * **Jede Nachricht wartet drei Sekunden** – Mail, Anruf, Intern («Rückgängig», wie Gmail),
 * und zwar **dort, wo sie hingehört**: blass zuoberst im Verlauf, mit Uhr und «Rückgängig»; die
 * Eingabe ist so lange gesperrt. Im Browser, nicht auf dem Server – wer die Ansicht
 * verlässt, schickt sie sofort.
 *
 * **Ein Anruf hat genau zwei**: mich und die Person dieses Datensatzes – wählbar ist nur
 * die Richtung. **Cc/Bcc wie in Gmail**: ein Klick klappt das Feld auf, leer verlassen klappt
 * es zu. **Intern stehen die Empfänger vorne im Text** («@Lea Beispiel …») – aus dem «An».
 *
 * **E-Mail geht über das Postfach einer eigenen Gesellschaft oder über die eigene Adresse** (U85), verbunden an
 * ihrem Datensatz bzw. an der eigenen Person. Was über die eigene Adresse läuft, sehen nur die Beteiligten
 * (`communication/sign`), bis jemand es öffnet. Gmail ist der Speicher, abgeglichen wird im Hintergrund (`erp/page`).
 *
 * An einer **Firma** ist der Verlauf ein Spiegel: dieselbe Liste, kein offen/überfällig –
 * geschrieben wird immer von Person zu Person; intern geht auch hier (`communication/record-composer.tsx`).
 *
 * ►►► **Die Liste IST der Verlauf des Datensatzes** (`components/erp/history.tsx`): Nachrichten,
 * Dokumente und Änderungen in Seiten. Hier kommen nur die Eingabe, das Postfach und die
 * Handlungen an einer Nachricht dazu. ◄◄◄
 *
 * ►►► **Drei Versandarten einer E-Mail: Mail · Rundschreiben · Newsletter.** ◄◄◄ Bcc bleibt
 * Bcc. Alle fünf Arten stehen in EINER Leiste (`KindBar`): Mail · Rundschreiben · Newsletter |
 * Anruf · Intern. Ein **Rundschreiben** geht an jede Person einzeln, mit ihrer Anrede – Information,
 * keine Werbung. Ein **Newsletter** ebenso, aber nur an Angemeldete und mit Abmeldelink;
 * das Tor sitzt im Dienst. Die Anrede («Guten Tag Vorname Name») und der Fuss des Newsletters
 * stehen fest in der Eingabe – man sieht, wie es hinausgeht. Im Verlauf steht beides **einmal** («Rundschreiben · an 23»),
 * bei jeder Empfängerin ihre eigene Kopie. Gewählt wird ausdrücklich, Vorgabe ist Mail.
 */

import { useEffect, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { MESSAGES_CHANGED } from '@/lib/feed';
import { qk } from '@/lib/queries';
import type { Mailbox, Message, MessageChannel } from '@/types';
import { History, entriesOf, loadedMessages, useHistory, type HistoryKind } from '@/components/erp/history';
import { Person } from '@/components/erp/communication/shared';
import { Sending } from '@/components/erp/communication/timeline';
import { Composer, Target } from '@/components/erp/communication/composer';
import { Mailboxes } from '@/components/erp/communication/mailboxes';
import { errorText } from '@/lib/use-action';
import { RecordComposer } from '@/components/erp/communication/record-composer';
import { ErrorText } from '@/components/erp/hints';

// ─── Die Ansicht ────────────────────────────────────────────────────────────

export function Communication({ person, company, companyName, ownCompany, me, kind = null }: {
  /** Was der Verlauf zeigt (`history.HistoryCard`) – die Eingabe liest immer die Nachrichten. */
  kind?: HistoryKind | null;
  /** Person: Verlauf mit Eingabe. */
  person?: Person;
  /** Firma: der Verlauf ihrer Personen, nur lesend. */
  company?: number;
  companyName?: string;
  /** Eine eigene Gesellschaft – dann steht hier ihr Postfach (nur sie hat eines). */
  ownCompany?: boolean;
  me?: Person | null;
}) {
  // ►►► **Der Verlauf ist eine Query** – geschlüsselt nach der Nummer (`useHistory`, dieselbe,
  // die `History` liest). Neues aus dem Abgleich und Gesendetes laden über `MESSAGES_CHANGED`
  // nach (`lib/use-feed.ts`). Was die Eingabe braucht (Offenes, Anliegen), liest sie aus den
  // geladenen Seiten. ◄◄◄
  const personId = person?.object_id;
  const objectId = (personId ?? company)!;
  const history = useHistory(objectId, 'message', !!person);
  const messages: Message[] | null = history.data
    ? loadedMessages(entriesOf(history.data.pages)) : null;
  // Ein Postfach steht an der eigenen Gesellschaft und an der eigenen Person, sonst nirgends.
  const own = !!me && personId === me.object_id;
  const channels: MessageChannel[] = useQuery({
    queryKey: qk.senders(), queryFn: ({ signal }) => api.messageChannels({ signal }),
    enabled: !!personId, meta: { what: 'Absender' },
  }).data ?? [];
  const mailboxes: Mailbox[] = useQuery({
    queryKey: qk.mailboxes(objectId),
    queryFn: ({ signal }) => api.mailboxes(company ? { company } : { person: personId }, { signal }),
    enabled: company ? !!ownCompany : own, meta: { what: 'Postfach' },
  }).data ?? [];
  const [error, setError] = useState<string | null>(null);
  const [target, setTarget] = useState<Target | null>(null);
  const [sending, setSending] = useState<Sending | null>(null);
  const changed = () => window.dispatchEvent(new Event(MESSAGES_CHANGED));
  // «Erledigt ohne Antwort» – eine stille interne Nachricht mit demselben Betreff, die den
  // Absender betrifft: dieselbe Regel wie jede Antwort, kein Sonderfall.
  const done = (m: Message) => {
    if (!person) return;
    api.createMessage({ channel: 'intern', about: [m.sender.object_id], subject: m.reply_subject || null,
      body: '', incoming: false, delivery: 'mail', answers: m.id })
      .then(changed).catch((e) => setError(errorText(e, 'Konnte nicht gespeichert werden.')));
  };
  const writable = !!person && !!me && channels.length > 0;
  // ►►► Steht etwas offen, ist die Eingabe schon die Antwort darauf – die jüngste offene,
  // einmal beim Öffnen und ohne Sprung (✕ macht daraus eine neue Nachricht). ◄◄◄
  const primed = useRef(false);
  useEffect(() => {
    if (primed.current || !writable || !messages) return;
    primed.current = true;
    const open = messages.filter((m) => m.open);
    if (open.length) setTarget({ m: open[open.length - 1], n: Date.now(), quiet: true });
  }, [messages, writable]);
  // Die Anliegen dieser Person – zur Auswahl im Betreff, das jüngste zuerst.
  const topics = [...new Set((messages ?? []).map((m) => m.topic).filter(Boolean).reverse())];

  return (
    <div>
      {error && <ErrorText msg={error} />}
      <Mailboxes boxes={mailboxes} />
      {company && <RecordComposer objectId={company} name={companyName || String(company)} onSending={setSending} />}
      {writable && person && me && messages && (
        <Composer person={person} me={me} channels={channels}
          target={target} topics={topics} onSent={changed} onSending={setSending} />
      )}
      {/* Kein eigener `key` für Verlauf und Eingabe: ein Datensatz ist ein Bauteil – das
          Detail darüber ist je Datensatz geschlüsselt (`detail-pane`). */}
      <History objectId={objectId} mirror={!person} kind={kind} sending={sending}
        onReply={writable ? (m) => setTarget({ m, n: Date.now() }) : undefined}
        onDone={writable ? done : undefined} />
    </div>
  );
}
