# «Gehört» am Stichtag, und die Marke (26.12.2026)

Der Inhaber: «Und der Part gehört zum Stichtag. Ist das jetzt fertig oder nicht? Wenn nicht, dann bitte richtig machen.» Es war nicht fertig: «Gehört» war ein
einziges Feld, das Inventar per 31.12. las den Besitzer von heute.

**Lösung** (mit einer Fachperson für Inventar und Jahresabschluss): eine Tabelle `piece_owners`, append-only, je Zeile «ab diesem Tag und weiter». Verworfen: aus dem
Log lesen (es kennt nur, wann jemand es eintrug, nicht ab wann es galt) und eine Spalte «Seit» (sie verliert den Vorbesitzer).

## Soll, Stichtag 31.12.

| Fall | Im Inventar |
|---|---|
| Uns → Heiri ab 10.1. | uns |
| Heiri → uns oder → Peter ab 10.1. | Heiri |
| Im Januar bemerkt, «Seit» 15.12. | Heiri |
| «Seit» von 15.12. auf 10.1. berichtigt | uns |
| Übergang am 31.12. | der neue Besitzer |
| Zwei Angaben am selben Tag | die letzte |
| Abgeteilt nach dem Wechsel | der Teil gehört ebenfalls Heiri, ab dann eigene Geschichte |
| Abgeteilt vor dem Wechsel | der Teil bleibt uns |
| Verschrottet oder verkauft | nur noch mit einem früheren Tag änderbar |
| Fremde Maschine, ab Januar unsere | Eigentum anderer; Anlage erst ab dem Übergang |

## Daneben gefunden und behoben
- Ein anderer Besitzer machte eine schon gedruckte, noch nicht unterschriebene Jahresrechnung nicht ungültig, weil der Betrag gleich blieb.
- Das Inventar einer unterschriebenen Jahresrechnung war nicht vor dem Löschen geschützt, nur die Jahresrechnung und ihr Scan (OR 958f).
- «Zuerst in den Anlagen ausbuchen» half nie: auch nach dem Abgang blieb «Gehört» gesperrt.
- Nach der Unterschrift fragt das ERP nach, bevor es einen Besitzer an jenem Stichtag ändert. Das unterschriebene Papier bleibt.

Sieben Fehlerformen eingebaut oder nachgestellt, jede wurde rot (`tests/test_eigentum_stichtag.py`).

**Offen:** Kaufen wir ein fremdes Stück später selbst, lässt sich keine Belegzeile nachtragen; es bleibt «ohne Preis» (`docs/backlog.md`).

## Marke: überall INEXXIO
Der Inhaber: «die Marke soll überall Inexio stehen. … Das ist alles quasi White Labeling.» (U115) Kein Feld «Marke». Geprüft von einer Fachperson für Produktrecht:
- Google lässt die eigene Marke zu, auch für umgelabelte Ware (support.google.com/merchants/answer/6324351). Hat der Hersteller für genau dieses Teil eine GTIN
  vergeben, verlangt Google sie; fehlt sie, droht die Ablehnung (answer/6324461).
- Wer seinen Namen anbringt, haftet wie der Hersteller (PrHG Art. 2; EU-Richtlinie 2024/2853 Art. 4). Ab dem 20.1.2027 hat er bei Maschinen auch dessen Pflichten
  (Verordnung 2023/1230 Art. 17); erfasst sind auch einzeln verkaufte Lastaufnahmemittel, Ketten, Seile und Sicherheitsbauteile.
- Ein fremdes Typenschild entfernen oder überkleben kann das Markenrecht verletzen (EuGH C-129/17, für Einfuhr in den EWR).
- «Passt zu …» als Text ist zulässig, ohne Logo und ohne den Eindruck einer besonderen Beziehung (BGE 128 III 146, für eine Garage).
Das ersetzt keine Rechtsauskunft.
