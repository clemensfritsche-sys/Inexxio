// @ts-check
import { defineConfig } from 'astro/config';
import { satteri } from '@astrojs/markdown-satteri';
import { siteMode } from './src/lib/text.mjs';
import { SOURCE, currentLang } from './src/config/languages.mjs';

/**
 * SITE_MODE   preview (Standard) | live – «live» bricht den Build ab, solange ein Foto fehlt
 *             oder ein Beispielbild steht (scripts/check-content.mjs, Photo.astro).
 * SITE_URL    wohin DIESER Build ausgeliefert wird (Canonical, Sitemap, Open Graph).
 *             Im Modus «live» muss er eine https-Adresse sein.
 */
// Gelesen und geprüft an EINER Stelle (src/lib/text.mjs) – wie in den Prüfskripten.
const MODE = siteMode();
const SITE_URL = (process.env.SITE_URL ?? 'http://localhost:4321').replace(/\/+$/, '');
if (MODE === 'live' && !SITE_URL.startsWith('https://')) {
  throw new Error(`Modus «live»: SITE_URL (${SITE_URL}) muss eine https-Adresse sein.`);
}

// Jede Sprache ein eigener Build (scripts/languages.mjs): Deutsch nach dist/, jede weitere
// daneben – zusammengeführt unter /<sprache>/… mit übersetzten Pfaden.
const LANG = currentLang().code;

export default defineConfig({
  site: SITE_URL,
  outDir: LANG === SOURCE ? 'dist' : `.build/site-${LANG}`,
  // Dieselbe URL-Form wie das ERP auf derselben Firebase-Site (cleanUrls, ohne Slash):
  // /krane/reparatur wird als krane/reparatur.html ausgeliefert.
  trailingSlash: 'never',
  build: {
    format: 'file',
    // Ein gemeinsames Stylesheet, vom Browser gecacht – und kein Inline-<style>, damit die
    // strenge Content-Security-Policy der Website keine Ausnahme braucht.
    inlineStylesheets: 'never',
  },
  compressHTML: true,
  // Bereichsstile per Klasse: ein `class` an einer Kind-Komponente (z. B. <Rich class="…">)
  // trägt den Bereich der Eltern mit – mit dem Standard «attribute» griffe das Stil der
  // Eltern-Komponente auf diesem Element nicht.
  scopedStyleStrategy: 'class',
  devToolbar: { enabled: false },
  prefetch: false,
  markdown: {
    // Keine «typografischen» Ersetzungen: «CHF 1'200.–» bleibt, wie es geschrieben ist.
    processor: satteri({ features: { smartPunctuation: false } }),
  },
  vite: {
    define: {
      __SITE_MODE__: JSON.stringify(MODE),
    },
    build: {
      // Skripte immer als eigene Datei – ein eingebettetes Skript bräuchte eine
      // CSP-Ausnahme ('unsafe-inline').
      assetsInlineLimit: 0,
      // EIN Stylesheet für die ganze Website (rund 13 KB gzip): vorher lud jede Seite ein
      // Dutzend Teil-Dateien, jede davon blockiert das erste Zeichnen. Gemessen mit
      // Lighthouse mobil: LCP 2.1–2.4 s → 1.5–1.8 s; ab der zweiten Seite aus dem Cache.
      cssCodeSplit: false,
    },
    server: {
      // Lokal: das Formular spricht mit dem lokal laufenden Backend (uvicorn :8000).
      proxy: { '/api': 'http://127.0.0.1:8000' },
      // Die Wölbung (lib/wave.ts) teilt sich die Website mit dem ERP – der Dev-Server darf sie lesen.
      fs: { allow: ['.', '../frontend/src/lib'] },
    },
  },
});
