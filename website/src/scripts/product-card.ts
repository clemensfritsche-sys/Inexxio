/**
 * ►►► Die Einladung zum Konfigurator (components/ProductCard) erscheint, wenn das ERP sie einschaltet. ◄◄◄
 * Eingeschaltet heisst: jeder Platz des Produkts hat einen Preis. Fehlt einer oder antwortet das ERP nicht, bleibt die Seite, wie
 * sie ist. Ist der Leser schon weiter unten, kommt die Karte nicht mehr: sie schöbe ihm den Text weg.
 */
import { loadPrices } from './prices';

export function initProductCards(): void {
  const cards = Array.from(document.querySelectorAll<HTMLElement>('[data-product-card]'));
  if (!cards.length) return;
  void loadPrices().then((prices) => cards.forEach((card) => {
    if (!prices || !card.dataset.productCard!.split(' ').every((place) => prices[place])) return;
    if ((card.previousElementSibling?.getBoundingClientRect().bottom ?? 0) < 0) return;
    card.hidden = false;
  }));
}
