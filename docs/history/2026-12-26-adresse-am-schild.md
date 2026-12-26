# Die Adresse am Schild: `id.` oder Hauptdomain (26.12.2026)

Der Inhaber fragte, wozu es `id.inexxio.com` braucht. Drei Fachpersonen (Marktvergleich, Technik, Domain-Risiko), zwei Runden.

**Ergebnis: die Hauptdomain, 2 zu 1.** Marktvergleich und Technik wechselten in der zweiten Runde beide die Seite: Es ist knapp, beide Wege sind fachlich vertretbar.

- **Andere Hersteller** (13 wörtlich belegte Adressen, Auswahl nach Auffindbarkeit): Subdomain 7 (Siemens, Endress+Hauser, ABB, SICK, Caterpillar, Hilti,
  R. Stahl), Zweitdomain 3, Fremddienst 2, Hauptdomain 1. Von Betrieben unter 50 Leuten fand sich kein Beispiel je Gerät.
- **Normen:** GS1 empfiehlt `id.`, vor allem wegen getrennter Teams und Website-Umbauten. Das Beispiel in der Vorschau der IEC 61406-1 nutzt die Hauptdomain.
- **Für `id.`:** Es lässt sich mit einem DNS-Eintrag allein umziehen, wenn die Website neu gebaut wird.
- **Für die Hauptdomain:** eine Adresse statt zwei, ein Ausfall fällt sofort auf, kein vergessener DNS-Eintrag, kürzer. Die Trennung lässt sich über
  `www` nachholen, ohne ein Schild zu ändern; das ist dann aber ein Umzug der ganzen Website.
- **Gleich bei beiden:** Geht `inexxio.com` verloren, sind alle Schilder tot. Gebrochen sind in den gefundenen Fällen vor allem Nebendomains (Heinz, TP-Link).

**Nebenbefund:** Der QR trug die ganze Adresse in Grossbuchstaben. Android vergleicht Schema und Domain buchstabengenau (developer.android.com). Jetzt ist die
Domain klein, Nummer und Zeichen sind eigene Teile: weiter 29 Felder, mit OpenCV gelesen, nicht mit echten Handys.

**Nachtrag, gleicher Tag:** Der Inhaber entschied sich nach dem Vergleich für `id.inexxio.com` (U113), weil es die meisten Hersteller und GS1 so machen. Noch war kein
Schild graviert. Der QR hat damit 33 statt 29 Felder; beim kleinsten Schild (Bauteil) sind sie 0.51 mm gross.
