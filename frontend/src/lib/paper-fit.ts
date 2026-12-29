/** So breit steht ein A4-Blatt im Rahmen: 210 mm (793.7 px) und je 16 px Luft. Schmaler verkleinerte das Papier sich selbst
 *  (`zoom` in `services/a4.py`, ab 820 px). */
export const PAPER_WIDTH = 826;

/**
 * ►►► **Ein Papier passt als Ganzes in seinen Platz** – der Rahmen ist nie schmaler als das Blatt; was nicht hineinpasst, wird
 * als Bild verkleinert (`transform`). ◄◄◄ Nie über `zoom` oder kleinere Schrift: Safari macht Schrift dabei nie kleiner als 9 px,
 * den Zeilenabstand aber schon – die Zeilen liefen am iPhone ineinander. So sieht ein schmales Handy dasselbe Blatt wie der
 * Computer, auch bei Papieren, die längst eingefroren sind.
 */
export function paperFit(room: number): { width: number; scale: number } {
  if (!(room > 0)) return { width: PAPER_WIDTH, scale: 1 };
  return { width: Math.max(room, PAPER_WIDTH), scale: Math.min(1, room / PAPER_WIDTH) };
}
