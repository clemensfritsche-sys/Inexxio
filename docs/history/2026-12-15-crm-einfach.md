# Runde 15.12.2026 – Paket A/B «einfacher» (Teil CRM, Assistent, Statistik)

Vom Inhaber freigegeben, umgesetzt auf `claude/crm-einfach`:

1. **Unterschrift als Foto weg** – `signature-pad` ohne «Foto oder Datei», `lib/signature-ink`
   nur noch `paperSignature` (`inkOnly`); `drawPhoto`, Otsu-Schwelle und die drei Sätze in fr/en/it
   weg. Zeichnen, die hinterlegte Unterschrift (Konto «Sicherheit») und der Scan des Papiers bleiben.
2. **`communication.move_note` weg** (ungenutzt, nur ein Test) – `docs/attic.md`.
3. **Nicht zugestellte Mail an einer Stelle** – `mailbox._tell_writer` schreibt die interne
   Nachricht für Rückläufer (`_bounced`) und Aufgeben (`_give_up`); Wortlaut unverändert.
4. **«Auf einen Blick» ohne Umfeld** – `services/surroundings` weg; die Marke ist die jüngste
   Log-Id am Datensatz selbst (`pins._mark`, ohne `EVENTS_QUIET`). Test: eine Änderung an einem
   anderen Datensatz macht das Wissen nicht alt.
5. **Website-Statistik gekürzt** auf «Was bringt Anfragen?» – gemeldet werden Ansicht und Klick
   (Telefon/Mail/Route); Lesezeit, Ladezeit, Formular-Schritte und ihre Auswertungen sind weg.
   Alte Zeilen bleiben und werden nicht gelesen; `site_hits.value` ist entmappt (`PENDING_DROP`,
   Drop samt alter Zeilen mit der nächsten Migration).

Offen: die Datenschutzerklärung (`assets/legal/datenschutz/2026-11-21.md`) nennt noch Lesezeit,
Formular-Schritte und Ladezeit – sie sagt damit mehr, als erhoben wird; eine neue Fassung ist
Sache des Inhabers.
