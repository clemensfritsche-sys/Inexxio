# 26.12.2026 – Drei Befunde aus dem Alltag

1. **Adress-Suche: der angeklickte Vorschlag kam nicht an** (Adressbuch, ERP und Konto; seit `db99a03a`, 22.12.).
   Google meldet die Wahl erst nach einer Netzabfrage. Der Klick nahm dem Feld den Fokus, `address-book.useLeft`
   zeichnete neu, `countries(t)` gab eine neue Liste, und der Effekt mit `countryOptions` in den Abhängigkeiten setzte
   die Suche neu auf – der Empfänger der Antwort war weg. Jetzt `lib/use-place-search`: eine Suche, solange das Feld
   dasteht. In Chromium mit nachgebautem Google gemessen: vorher nichts übernommen, jetzt die ganze Anschrift.
   Verworfen: die erste Vermutung «je Tastendruck eine neue Suche» (Tippen allein zeichnet das Adressbuch nicht neu).
   Dazu: kommt keine Adresse zurück, steht ein Satz am Feld; ohne Strassennamen steht der Weiler oder Ort vor der
   Hausnummer, nie die Nummer allein.
2. **Kachel «Zeit»: «Kein Vertrag» trotz geplantem Vertrag** – sie zeigt nun den nächsten geplanten mit «ab …».
3. **Absenz vor dem Eintritt: «ist kein Arbeitstag»** – der Satz nennt jetzt den fehlenden Vertrag.
