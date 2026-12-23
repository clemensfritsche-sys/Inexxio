'use client';

import { useEffect, useRef } from 'react';

/**
 * ►►► **«Zurück» des Handys schliesst, was zuoberst liegt** (U56) – Blatt, Liste, Datensatz. ◄◄◄
 *
 * Was sich zurücknehmen lässt, meldet sich an (`useBack`); je Ebene steht genau EIN Eintrag im Verlauf des Browsers.
 * Abgeglichen wird an einer Stelle (`settle`), nachdem alles steht: schliesst jemand mit ✕, geht der Eintrag wieder
 * weg; wechselt nur der Datensatz, kommt keiner dazu. So gibt es weder doppelte Einträge noch einen, der nichts tut.
 * Lässt sich eine Ebene gerade nicht schliessen (eine Aufnahme läuft), steht ihr Eintrag gleich wieder da.
 *
 * Die Adresse bleibt, wie sie ist. Nur wo jemand Gastgeber ist (`useBackHost`, die ERP-Seite) – sonst geschieht nichts.
 */
const KEY = 'erpBack';
/** So lange wartet das Aufräumen auf die Antwort des Browsers auf `history.go`. */
const PATIENCE_MS = 700;

const layers: { close: () => void }[] = [];
let hosts = 0;
let timer = 0;
/** Bis dahin ist ein `popstate` unser eigenes Aufräumen. */
let ours = 0;

const depth = (): number => Number((window.history.state as Record<string, unknown> | null)?.[KEY]) || 0;

function settle(wait = 0): void {
  window.clearTimeout(timer);
  timer = window.setTimeout(() => {
    if (!hosts || ours) return;
    const have = depth();
    if (layers.length > have) {
      for (let i = have + 1; i <= layers.length; i += 1) window.history.pushState({ [KEY]: i }, '');
    } else if (layers.length < have) {
      ours = window.setTimeout(giveUp, PATIENCE_MS);
      window.history.go(layers.length - have);
    }
  }, wait);
}

/** Der Browser ging nicht zurück (davor steht nichts): dann gilt der Eintrag, wo man steht – nie ein zweiter Versuch im Kreis. */
function giveUp(): void {
  ours = 0;
  window.history.replaceState({ ...(window.history.state as object | null), [KEY]: layers.length }, '');
  settle();
}

function onPop(): void {
  if (ours) {
    window.clearTimeout(ours);
    ours = 0;
  } else {
    layers.slice(depth()).reverse().forEach((l) => l.close());
  }
  settle();
}

/** Die Seite, auf der «Zurück» Ebenen schliesst. */
export function useBackHost(): void {
  useEffect(() => {
    hosts += 1;
    if (hosts === 1) window.addEventListener('popstate', onPop);
    // Neu geladen mit offenem Datensatz: der alte Eintrag geht weg, sonst täte ein «Zurück» nichts.
    settle(300);
    return () => {
      hosts -= 1;
      if (!hosts) window.removeEventListener('popstate', onPop);
    };
  }, []);
}

/** Eine Ebene, solange `active` – `close` nimmt sie zurück. */
export function useBack(active: boolean, close: () => void): void {
  const latest = useRef(close);
  latest.current = close;
  useEffect(() => {
    if (!active) return undefined;
    const me = { close: () => latest.current() };
    layers.push(me);
    settle();
    return () => { layers.splice(layers.indexOf(me), 1); settle(); };
  }, [active]);
}
