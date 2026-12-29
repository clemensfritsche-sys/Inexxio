// ⚠ GENERIERT aus backend/app/domain/document_states.py und order_states.py – NICHT EDITIEREN.
//   Neu erzeugen: cd backend && python -m scripts.dump_statuses
//
// **Die Statusliste ist eine Quelle, kein Spiegel.** Was hier steht, steht dort – ein
// neuer Zustand wird ausschliesslich im Backend ergänzt, Beschriftung und Ampelton kommen
// von selbst hier an.

/** Ampelton eines Zustands. Die konkreten Farbwerte stehen in den Design-Tokens. */
export type StatusTone = 'done' | 'pending' | 'danger' | 'closed';


/** Ein Zustand eines Dokuments (abgeleitet, nie gespeichert). */
export interface DocumentStateEntry {
  value: string;
  label: string;
  tone: StatusTone;
}

/** Jeder Zustand eines Dokuments als Typ – die Oberfläche tippt ihre Symbole dagegen. */
export type DocumentState = "freigegeben" | "unterschrift_offen" | "unterschrift_angefragt" | "abgelehnt" | "geloescht";

/** Der Katalog der Dokumente. Reihenfolge = Anzeige-Reihenfolge. */
export const DOCUMENT_STATE_CATALOG: readonly DocumentStateEntry[] = [
  { value: "freigegeben", label: "Freigegeben", tone: "done" },
  { value: "unterschrift_offen", label: "Unterschrift offen", tone: "pending" },
  { value: "unterschrift_angefragt", label: "Unterschrift angefragt", tone: "pending" },
  { value: "abgelehnt", label: "Abgelehnt", tone: "danger" },
  { value: "geloescht", label: "Gelöscht", tone: "danger" },
];

/** Jeder Zustand eines Auftrags (abgeleitet; läuft er noch, hat er keinen). */
export type OrderState = "angefragt" | "rechnung_offen" | "zahlung_offen" | "abgeschlossen" | "storniert";

export const ORDER_STATE_CATALOG: readonly { value: OrderState; label: string; tone: StatusTone }[] = [
  { value: "angefragt", label: "Angefragt", tone: "pending" },
  { value: "rechnung_offen", label: "Fertig, Rechnung offen", tone: "pending" },
  { value: "zahlung_offen", label: "Fertig, Zahlung offen", tone: "pending" },
  { value: "abgeschlossen", label: "Abgeschlossen", tone: "closed" },
  { value: "storniert", label: "Storniert", tone: "closed" },
];
