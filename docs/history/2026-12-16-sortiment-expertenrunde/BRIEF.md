# Briefing für alle Experten – Expertenrunde «Sortiment» (INEXXIO)

## Worum es geht
INEXXIO ist ein Schweizer Maschinenbau-KMU (GmbH, ~10 Mitarbeitende, ~1'000 Artikel: Krantechnik/Heukrane,
Fahrzeugtechnik, Speziallösungen, Service, Verschleiss- und Ersatzteile, Funk). Es hat ein eigenes ERP
(FastAPI/Postgres, Next.js) und eine eigene Website (Astro), Repo unter /home/user/Inexxio.
Der Inhaber will **Produkte über Website und ERP verkaufen** («Sortiment»), nach dem Grundsatz
«ERP ist Master, alles andere ist Spiegel». Ursprüngliche Ideen: wenige Klicks bestellen (wie Tesla),
persönliche Produkte für einzelne Kunden, Preise/Währungen je Markt, Kauf/Miete/Abo, Ersatzartikel,
SEO/Google Shopping/Amazon später, Bilder/3D, Anleitungen/Zertifikate, Seriennummer + QR auf dem Gerät →
Geräteseite, Ersatzteile mit digitalem Zwilling, KI-Bildbearbeitung.

## Die Ausgangsbasis – NICHT verbindlich
`docs/konzept/sortiment.md` (1'700 Zeilen, 27 Fassungen, 64 Entscheide E1–E64). Lies §0 (Logik-Übersicht),
§1–§4, §6 (Entscheide) und die Fassungen 25–27 in §5 genau; den Rest überfliegen. Der Inhaber hat
**grosse Angst**, dass das Konzept in Komplexität endet: «überall anecken, noch eine Logik hier, noch eine
dort, immer nachoptimieren». Ihr sollt **ein neues, stimmiges Konzept** liefern – die Akte ist nur Rohstoff.

## Die drei Grundsätze des Inhabers (alle drei gleichzeitig, sonst keine Lösung)
1. Es muss funktionieren – extrem stabil und robust.
2. So einfach wie möglich – immer fragen: was ist das eigentliche Ziel, wie erreicht man es am einfachsten?
3. So günstig wie möglich, so teuer wie nötig.

## Die Methode, auf die wir uns geeinigt haben
- Ziel in **einem Satz**; was ihm nicht dient, kommt nicht in die Stufe.
- Das Konzept einer Stufe passt auf **eine Seite**.
- **Höchstens 3 neue Begriffe je Stufe.**
- **Ausnahme = Mensch, nicht Regel**: Seltenes löst ein Mensch mit dem, was es schon gibt (Abweichung,
  Auftrag von Hand). Neue Regel nur, wenn ein **häufiger, echter** Fall scheitert.
- Feste Liste **echter Prüffälle**, dann einfrieren und bauen; Stufe 2 erst mit Erfahrung aus Stufe 1.

## Was du lesen musst (Pflicht)
- `/home/user/Inexxio/CLAUDE.md` – der Ist-Stand des ganzen Systems (lang, aber das ist die Wahrheit).
- `PROCESS_CORE.md` (Prozesslogik: Auftrag, Module, Abweichung §12, Rückführung).
- **Den Code**, wo das Konzept andockt: `backend/app/services/{orders,release,process,order_state,voucher*.py,
  stripe_pay,places,outbox,inquiry,mail_link}.py`, `backend/app/domain/{modules,voucher,statuses,policy}.py`,
  `backend/app/models/order_unit.py`, Website `website/src/` (gibt es schon Katalog-/Produktseiten?),
  Frontend `/dokument`-Seite. **Achtung: der Code hat sich seit November stark bewegt** (Beleg-Stufen abgeleitet,
  `voucher.lines_of`, wählbare Gesellschaft, Proforma, Papiere gehen als Mail aus der Eingabe an der Person,
  Schloss/Vertraulichkeit, Lohn, Statistik …). **Behauptungen der Akte am Code prüfen**; im Zweifel gilt der Code.

## Arbeitsregeln
- Deutsch, Schweizer Schreibweise (ss, «»). Einfach und konkret, Fachwörter erklären.
- Du änderst **nichts** im Repo. Du schreibst nur deine Datei im Experten-Ordner.
- Belege Aussagen über das System mit `datei:zeile` oder Funktionsnamen.
- Sei ehrlich und hart in der Sache; schöne Worte helfen dem Inhaber nicht.
