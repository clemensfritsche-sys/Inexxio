/** Die Richtpreise aus dem ERP (`GET /api/v1/public/prices`, Kachel «Verkauf» am Artikel): Platz → Spanne; `null` = keine Antwort. */
export type Prices = Record<string, { low: number; high: number }>;

const WAIT = 4000;

export async function loadPrices(): Promise<Prices | null> {
  const ctrl = new AbortController();
  const timer = window.setTimeout(() => ctrl.abort(), WAIT);
  try {
    const res = await fetch('/api/v1/public/prices', { headers: { Accept: 'application/json' }, signal: ctrl.signal });
    if (!res.ok) return null;
    const { prices } = (await res.json()) as { prices: Record<string, { low: string | number; high: string | number }> };
    return Object.fromEntries(Object.entries(prices).map(([k, p]) => [k, { low: Number(p.low), high: Number(p.high) }]));
  } catch {
    return null;
  } finally {
    window.clearTimeout(timer);
  }
}
