/**
 * ►►► Die Seite eines Teils für Google (Produkte, Stufe 5). ◄◄◄ Gebaut ist EINE leere Seite (Base `filled`); Google führt das Skript
 * aus und liest, was danach dasteht: die Adresse mit dem heutigen Namen und die Angaben zum Produkt. Gibt es das Teil nicht,
 * nimmt `noPage` die Seite heraus. Wirkt nur in der Produktion (`data-filled`).
 */
import type { Part } from './parts';

export function bookPage(part: Part): void {
  const live = document.documentElement.dataset.filled;
  if (!live) return;
  const link = Object.assign(document.createElement('link'), { rel: 'canonical', href: `${live}/${part.slug}-${part.number}` });
  document.head.append(link);
  if (part.sentence) document.querySelector<HTMLMetaElement>('meta[name="description"]')?.setAttribute('content', part.sentence);
  if (part.price === null) return;
  const said = document.createElement('script');
  said.type = 'application/ld+json';
  said.textContent = JSON.stringify({
    '@context': 'https://schema.org', '@type': 'Product', name: part.name, description: part.sentence || part.name,
    sku: String(part.number), mpn: String(part.number), brand: { '@type': 'Brand', name: 'INEXXIO' },
    image: part.pictures.map((p) => new URL(p.url.replace('{w}', '1400'), location.origin).href),
    offers: { '@type': 'Offer', url: link.href, price: Number(part.price).toFixed(2), priceCurrency: 'CHF' },
  });
  document.head.append(said);
}

/** Dieses Teil gibt es (nicht mehr) – raus aus der Suche. Antwortet das ERP nicht, bleibt die Seite, wie sie ist. */
export function noPage(): void {
  document.querySelector<HTMLMetaElement>('meta[name="robots"]')?.setAttribute('content', 'noindex, nofollow');
}

/** Direkt bestellbar: jetzt darf das Angebot «an Lager» sagen. */
export function inStock(): void {
  document.querySelectorAll<HTMLScriptElement>('script[type="application/ld+json"]').forEach((s) => {
    const said = JSON.parse(s.textContent ?? '{}');
    if (said['@type'] !== 'Product') return;
    said.offers.availability = 'https://schema.org/InStock';
    s.textContent = JSON.stringify(said);
  });
}
