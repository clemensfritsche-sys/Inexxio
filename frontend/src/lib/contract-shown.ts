/**
 * **Welcher Vertrag in der Kachel steht**: der geltende, sonst der nächste geplante. Nur wer weder noch hat, hat
 * «Kein Vertrag» – ein beendeter zählt nicht.
 */
export function shownContract<C extends { state: string; valid_from: string }>(contracts: readonly C[]): C | undefined {
  return contracts.find((c) => c.state === 'current')
    ?? contracts.filter((c) => c.state === 'planned').sort((a, b) => a.valid_from.localeCompare(b.valid_from))[0];
}
