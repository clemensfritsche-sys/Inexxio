'use client';

/// <reference types="google.maps" />
import { useEffect, useRef, type RefObject } from 'react';

/**
 * **Die Vorschläge von Google an einem Eingabefeld** – genau EINE Suche, solange das Feld dasteht (`active`).
 *
 * ►►► Sie wird nie neu aufgesetzt, weil der Aufrufer neu zeichnet ◄◄◄: Google meldet den gewählten Vorschlag erst nach
 * einer Netzabfrage, und der Klick nimmt dem Feld den Fokus – zeichnet der Aufrufer darauf neu (`address-book.useLeft`),
 * ginge die Antwort ins Leere. Darum liegt der Rückruf im Ref und nicht in den Abhängigkeiten.
 *
 * `onPlace(null)` = es kam keine Adresse (Enter ohne Wahl, Google ohne Angaben) – der Aufrufer sagt es.
 */
export function usePlaceSearch(
  input: RefObject<HTMLInputElement | null>, active: boolean,
  onPlace: (place: google.maps.places.PlaceResult | null) => void,
) {
  const call = useRef(onPlace);
  call.current = onPlace;
  useEffect(() => {
    if (!active || !input.current || !google.maps.places) return;
    const ac = new google.maps.places.Autocomplete(input.current, {
      fields: ['address_components', 'geometry'],
      types: ['address'],
    });
    const listener = ac.addListener('place_changed', () => {
      const place = ac.getPlace();
      call.current(place?.address_components?.length ? place : null);
    });
    return () => listener.remove();
  }, [active, input]);
}
