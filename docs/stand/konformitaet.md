# Konformität

> **Ist-Stand, sonst nichts.** Regeln für alles stehen in `CLAUDE.md`; wie es so wurde, in `docs/history/`. Ändert sich hier
> etwas, wird dieser Stand nachgezogen; der Rundenbericht gehört nach `docs/history/`. Im Zweifel gilt der Code.
> «siehe ‹CRM›» und Ähnliches meint den Abschnitt gleichen Namens in einer der Dateien in `docs/stand/`.

## Konformität (Variante B, Inhaber 22.12.2026, U49 – `docs/konzept/konformitaet.md`)

- **Die Mappe am Stück** (eine Kachel, mit offenen Punkten über die ganze Breite; `domain/conformity` rein, `services/conformity`, `piece/piece-conformity.tsx`,
  `conformity_entries` append-only, Migration 257): einordnen
  (selbst gebaut, umgebaut mit den drei Fragen des Gesetzes, fertige Maschine eines anderen, Reparatur, Baugruppe,
  keine Maschine) → Angaben → je Punkt ein Dokument oder ein
  Satz. Der Code sagt, was fehlt, und vergleicht Prüflasten, Traglast auf dem Schild und Normen (nur mit Ausgabe). «Weiss nicht» hält an.
- **Recht ab 20.1.2027** (`LAW_FROM`; MaschV, SR 819.14, mit der Verordnung (EU) 2023/1230): es zählt der Tag der
  Lieferung, bis dahin fragt die Einordnung danach. Vorher geliefert, bei Anhang I und bei einer Baugruppe entsteht
  die Erklärung
  ausserhalb und wird abgelegt; bei der fertigen Maschine eines anderen gehört die des Herstellers hinein.
- **Das Eigengewicht** (`mass_kg`) ist freiwillig: es steht auf dem Schild und ist nur für das Schild eines Greifers Pflicht
  (`services/plates`, `stueck-und-artikel.md`).
- **Die Erklärung schreibt nie die KI**: feste Sätze nach Anhang V Teil A, Werte nur aus der Mappe
  (`finish_papers.make_conformity`, am Schluss des Auftrags),
  erst wenn nichts fehlt und die Funktion der unterschreibenden Person hinterlegt ist. Ändert sich die Mappe, ist sie
  «veraltet» (`Folder.stamp`) und
  lässt sich nicht mehr unterschreiben (`documents.SPENT`); eine wartende ersetzt kein Scan. Ändern sich Last, Moment,
  Einbau oder Normen, sind Zeichnung, Rechnung,
  Risikobeurteilung und Anleitung neu zu bestätigen (`conformity.basis`). Geliefert =
  eingefroren; ein neuer Auftrag am Stück öffnet die Mappe wieder.
- **Die KI entwirft Risikobeurteilung und Betriebsanleitung** (`compose` `machine`, direkt am Dienst,
  `assets/ai/risikobeurteilung.md` · `betriebsanleitung.md`), nur aus
  der Mappe. Jede Norm, Zahl und Bezeichnung, die in keiner Quelle steht (Angaben, Dokumente, was der Mensch
  schreibt), wird zu «[prüfen: …]», ein fehlender Teil zu «[fehlt: …]»; so ein Papier kommt nicht in die Mappe.
  Einordnen und Beantworten ist keine Handlung der KI. Der Entwurf liegt im Browser (`lib/machine-draft`).
- **Sprache**: die Erklärung entsteht in der beim Erstellen gewählten Sprache (Vorschlag Deutsch); übersetzt sind nur die festen Sätze,
  nach der amtlichen Fassung der Verordnung (EU) 2023/1230, Angaben und Normen stehen wie in der Mappe. Die Betriebsanleitung steht
  in der Amtssprache am Einsatzort (PrSV Art. 8 Abs. 1), in der EU in der Sprache, die der Staat verlangt; ihre Warnhinweise in der
  Schweiz auf Deutsch, Französisch und Italienisch oder als klare Symbole (Abs. 2).
- Von einem gleichen Stück übernehmen: jede Antwort danach einzeln bestätigen. Das ERP sagt nie «in Ordnung», nur
  «vollständig». Ob jemand von aussen nachrechnet,
  entscheidet der Inhaber, das ERP hält dort nicht an.
