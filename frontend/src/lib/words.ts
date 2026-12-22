// ⚠ GENERIERT aus backend/app/domain/words.py – NICHT EDITIEREN.
//   Neu erzeugen: cd backend && python -m scripts.dump_words
//
// **Das Wörterbuch ist eine Quelle, kein Spiegel** (Zielbild Fassung 9, §7.5). Ein Wort der
// Oberfläche ändert sich ausschliesslich im Backend; die Oberfläche liest es über den Schlüssel.

/** Code-Schlüssel → Wort der Oberfläche. */
export const WORDS = {
  "version": "Fassung",
  "steps.done": "erledigen",
  "piece": "Stück",
  "content": "Inhalt",
  "lot": "Los",
  "blocked": "gesperrt",
  "deviation": "Abweichung",
  "finding": "Befund",
  "checker=other": "prüft: jemand anderes",
  "TORE": "Schloss mit Satz",
  "skill": "Fähigkeit",
  "piece.rental": "Mietvertrag",
  "asset": "Betriebsmittel",
  "date": "Termin",
  "voucher": "Geld",
} as const;
export type WordKey = keyof typeof WORDS;

/** Die alten Wörter, die nie vorkommen (Wächter R83) – als Wortanfang, auch gebeugt. */
export const NEVER_WORDS = ["Revision", "Instanz", "Einzelinstanz", "Gebinde", "Charge", "Aussondern", "aussondern", "Abweichungsauftrag", "Nichtkonformität", "Vier-Augen", "Kompetenz", "Prüfer", "Mietstück", "Anlagegut", "Hilfsmittel"] as const;
/** Was trotz eines verbotenen Wortes so heisst (das Feld «Los / Charge-Nr.»). */
export const ALLOWED_PHRASES = ["Los / Charge-Nr.", "Reverse Charge", "Revisionsstelle"] as const;

/** Das eine Trennzeichen für Teile nebeneinander (Nummer | Datum, Art | Name) – `words.SEP`. */
export const SEP = " | ";
/** Teile nebeneinander, getrennt mit `SEP`; was leer ist, fällt weg (`words.joined`). */
export function joined(parts: readonly (string | number | null | undefined | false)[]): string {
  return parts.filter(Boolean).map(String).join(SEP);
}
