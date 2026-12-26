'use client';

import { useEffect, useState } from 'react';

/**
 * **Adressen für Dateien im Browser** – angelegt und freigegeben im selben Effekt. Mit
 * `useMemo` angelegt und im Aufräumen freigegeben, blieb nach einem zweiten Lauf des Effekts
 * (StrictMode) eine freigegebene Adresse stehen: das Bild war kaputt.
 */
export function useObjectUrls(files: Blob[]): string[] {
  const [urls, setUrls] = useState<string[]>([]);
  useEffect(() => {
    const made = files.map((f) => URL.createObjectURL(f));
    setUrls(made);
    return () => made.forEach((u) => URL.revokeObjectURL(u));
  }, [files]);
  return urls;
}
