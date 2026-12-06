/**
 * Läuft beim Bauen über jede fertige Seite (die Website ist statisch): der Markenname bekommt sein
 * eigenes Element, damit er nie getrennt wird – EINE Stelle für alle Texte (src/lib/whole.mjs).
 * Nur HTML; llms.txt, robots.txt, Sitemap und Bilder gehen unverändert durch.
 */
import { defineMiddleware } from 'astro:middleware';
import { keepWhole } from './lib/whole.mjs';

export const onRequest = defineMiddleware(async (_context, next) => {
  const response = await next();
  if (!response.headers.get('content-type')?.includes('text/html')) return response;
  const html = await response.text();
  return new Response(keepWhole(html), { status: response.status, statusText: response.statusText, headers: response.headers });
});
