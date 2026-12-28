# Dachboden – was entfernt wurde und wo es liegt

Der Basis-Neuaufbau (August 2026) hat die Prozesslogik ersatzlos entfernt und auf dem
Einzelinstanz-Modell neu aufgebaut. Vier Bereiche standen auf der alten Logik auf und
blieben liegen: **Verkauf/Shop**, **Dokumente/Belege**, **KI** und die daran hängenden
Anbindungen (Zahlung, Versand, Datei-Ablage). Sie waren monatelang nicht einmal
importierbar – eine Aufstellung des Kaputten, an der jeder Wächter vorbeisah.

Mit dem Aufräumen sind sie **gelöscht**. Diese Seite ist ihr Ersatz: sie sagt, wo die
letzte lauffähige Fassung liegt, was sie konnte und welche fachliche Entscheidung darin
steckt – damit ein Wiederaufbau bei der Entscheidung anfängt und nicht bei der Archäologie.

> **Der Wiederaufbau ist kein Zurückholen.** Jede dieser Fassungen steht auf dem alten
> Datenmodell (Instanz mit Mengen-Skalar, `quality`/`disposition`, Reservierungs-Map,
> `article_process_steps` als Prozess). Das gibt es nicht mehr. Was hier steht, ist als
> **Entscheidungsprotokoll** wertvoll, nicht als Vorlage: die Fragen sind dieselben, die
> Antworten müssen neu gegeben werden.

## STEP-Datei ohne Artikel (24.12.2026)

`POST /api/v1/erp/onshape/step`; letzte Fassung: Commit `cc97b696`. Sie gab die Datei eines Teils für den Dokument-Entwurf heraus.
**Warum weg:** niemand ruft sie mehr – «STEP holen» steht am Artikel (`POST /erp/articles/{nr}/step`), derselbe `onshape.step`.
Der KI und Claude über MCP war sie nie offen (`handgriff`).

## Aufnahmen in Stücken (23.12.2026)

`services/recordings.py`, `models/recording_chunk.py`, `lib/recorder.ts`, `lib/transcribe.ts`, Takt `voice`, Bucket
`<projekt>-recordings` (`infra/setup-sprache.sh`); letzte Fassung: Commit `31a18a13`. Eine Aufnahme ging alle 30 s als Stück hoch und
wurde nach dem Stopp je 5 Minuten abgeschrieben – bis drei Stunden lang, auch wenn der Browser zuging.

**Warum weg:** der Text kam erst nach dem Stopp, oft nach Minuten. Lange Aufnahmen braucht es nicht (Inhaber, 23.12.2026); für kurze ist
live schneller und viel einfacher. **Der Preis:** geht der Browser mitten im Diktat zu, bleibt, was schon als Text dastand; der Rest ist weg.

**Zurück nur so:** wenn jemand Sitzungen von mehr als neun Minuten aufnehmen will – dann eine Tondatei am Stück (Google liest sie aus
einem Bucket), nicht wieder eigene Stücke. Die Ereignisse `recording.*` bleiben im Log und stehen nicht im Verlauf.

## Vorschläge aus Mails (22.12.2026)

`services/follow.py`, Aufgabe `follow` in `services/ai.py`; letzte Fassung: Commit `c96434d3`. Die KI las im Takt jede neue Mail
von aussen und bereitete Vorschläge am Datensatz vor, sichtbar für jedes Personal.

**Warum weg:** geprobt wurde mit den Rechten dessen, dem das Postfach gehört (Admin), aus dem Text eines Fremden. Wer eine Mail
schreibt, konnte so einen Vorschlag für fremde Datensätze auslösen, und wer ihn übernahm, sah nicht alle Werte.

**Zurück nur so:** eine feste Liste – nur Telefon, Name, Sprache, Firma und Anschrift des Absenders selbst und eine Notiz ohne
Empfänger –, geprobt mit den Rechten, die jedes Personal hat, die Mail als Quelle an der Karte. Die Ereignisse `mail.followed` ·
`mail.follow_failed` · `follow.start` bleiben im Log und stehen nicht im Verlauf. **Teilweise zurück seit 28.12.2026**
(`services/sender_read`, U120): nur die Angaben des Absenders, ohne Werkzeuge, ohne Notiz und Sprache. Mit weg ist `memory.as_prompt` («richte dich
nach früheren Entscheiden»): ein alter Fall übersteuerte, was der Datensatz heute sagt.

## Die Handels-Module «Beschaffen» und «Verkauf» (September 2026)

`domain/{procurement,money}.py` · `services/{purchase,invoices,payments}.py` ·
`models/{purchase,invoice,payment}.py` · `frontend/components/erp/purchase-work.tsx`

**Der Stand:** der Commit vor dieser Löschung auf `develop` (`git log -- backend/app/services/purchase.py`).
Die Tabellen `purchases`, `invoices`, `payments` sind mit Migration `152` gefallen (nach
Sicherung der produktiven Datenbank); die Daten liegen in der Sicherung.

**Warum sie weg sind — es war eine Doppelung, kein Fehler.** Der Beleg war Angebot →
Zusage → Erfüllung, mit Angebotsspiegel, Rechnungen, Zahlungen und Storno. Genau das ist
der **Geldvorgang** (heute der Beleg: `domain/voucher`, `services/voucher`, PROCESS_CORE
§9.15), nur ohne die Bindung an Ware –
und damit auch für Miete, Lohn, Gebühr, Spesen und eine eingekaufte Spedition brauchbar.
Zwei Maschinen für dasselbe Geschäft laufen beim ersten neuen Verb auseinander.

**Was die Löschung leicht machte:** der Geldvorgang war von Anfang an bewusst *neben*
ihnen gebaut, ohne eine Zeile zu teilen («kein Import aus `procurement`/`purchase`», mit
einem Quelltext-Wächter). An ihm war für die Löschung nichts zu tun.

**Die Entscheidungen, die darin steckten und heute im Geldvorgang leben:**

* *Drei Stufen, weil drei Dinge unumkehrbar sind* – nichts zugesagt · zugesagt · erfüllt.
  Der Beleg hat heute **drei** (Angebot · Auftrag · Rechnung); «Erledigt» ist ein **Zustand**, kein Schritt.
* *Mehrere Gegenparteien sind eine Liste, kein zweiter Mechanismus* – der Angebotsspiegel
  des Einkaufs und der Tarifvergleich des Transports sind dieselbe Zeile.
* *Ein Modul räumt selbst auf* – **eine** Gegenhandlung (`revoke`), und was sie bewirkt,
  sagt die Stufe.
* *Eine Sendung zu buchen IST ein Einkauf* – ein Frachtführer ist ein Lieferant, ein
  Tarifvergleich ein Angebotsspiegel. Darum gab es nie ein «Versand»-Modul.
* *Die Richtung steht am Beleg, nicht am Modultyp* – ein laufender Auftrag trägt seinen
  Prozess eingefroren.
* *Was beschafft wird, sagt der Prozess* – die Einzelinstanzen davor tragen ihren Artikel;
  ein Artikelfeld daneben wäre die zweite Aussage.

**Was NICHT mitging:** `services/stripe_pay.py` und `docs/stripe-setup.md`. Die Anbindung
hängt jetzt am Beleg (`voucher.record_payment`), und die eine teuer bezahlte Lehre gilt
unverändert: **Adaptive Pricing bleibt aus**.

**Der Weg zurück beginnt bei der Frage, nicht bei der Datei:** *was kann der Geldvorgang
nicht, das ein eigenes Handels-Modul könnte?* Wenn die Antwort «nichts» ist, ist es kein
Wiederaufbau, sondern ein Feld am Geldvorgang.

## Kleinere Entfernungen (September/Oktober 2026)

Je ein Satz, was es war, und wo die Entscheidung steht. Der Code liegt in der Git-Historie
(`git log -- <Pfad>`).

| Was | Datei(en) | Warum weg | Entscheidung nachlesen |
|---|---|---|---|
| **«Zahlung (alt)»** – das `deal`-Modul | `domain/deal` · `services/deal` · `schemas/deal` · `models/deal` · `deal-work.tsx` | Sein Nachfolger, der **Beleg** (`beleg`), stand bewusst daneben und kann alles in einer besseren Datenform (Testnotiz #960). Tabellen `deals`/`deal_entries` mit Migration `152` gefallen. | `docs/history/2026-09-zahlungsmodul-vorgaenger.md` |
| **«Ausliefern»** | Modul-Eintrag in `domain/modules.py` | Ein Scan und ein Statuswechsel auf `Verkauft` – «gehört jetzt jemand anderem» ist die Folge aus Bewegen und Zahlung, kein Vorgang. `Verkauft` schreibt heute das Ende-Objekt, wenn das Stück der Partei gehört (`process._finish`, PROCESS_CORE §4.2). | `docs/history/2026-10-process-core-9-15-chronik.md` (§9.9) |
| **Kontotyp** «Privat ↔ Geschäft» | `domain/accounts.py` · `lib/accounts.ts` · `assert_account` | Eine Angabe zu viel: ob jemand für eine Firma auftritt, sagt die **Zuordnung** zu einem Firmen-Datensatz (#1043, CRM Schritt 1). | `docs/history/2026-10-claude-md-chronik.md` («Kontotyp», «Die Rolle ist der Zugang») |
| **Erfassungspunkt «Objekt scannen»** | `domain/capture_types/object_scan.py` | Der einzige Nachweis für Werkzeug/Prüfmittel – bewusst offen (`SYSTEM_LOGIC.md` §5.9); der Weg zurück beginnt bei der Modellfrage «Nutzung ohne Exklusivität». | `SYSTEM_LOGIC.md` §5.9 |
| **Statistik + Einwilligungs-Dialog** (Plausible) | `track.ts`, Cookie-Dialog, `plausible_domain` | Das Skript lud nie; ohne Statistik braucht es keine Einwilligung (Cleanup 2026-10, E5). Seit November 2026 gibt es eine **eigene** Statistik ohne Cookies und ohne IP (`services/site_stats`) – wieder ohne Einwilligung. | `docs/history/2026-10-cleanup-analyse.md` |

## Der Stand

| | |
|---|---|
| Commit | `676a68c` (massgeblich) |
| Git-Tag | `attic/pre-cleanup-2026-08` – auf dem Remote **nicht nachweisbar** (Cleanup 2026-10, D-14: `git ls-remote` zeigt keine Tags; aus der Cloud-Umgebung lassen sie sich nicht pushen) |
| Datum | 29. August 2026 |

```bash
git show 676a68c:backend/app/services/selling.py
git checkout 676a68c -- backend/app/services/ai/   # nur zum Nachlesen
```

## Verkauf und Shop

`services/{selling,sale,pricing,tax,fx,refund,customer_returns,operating_costs}.py` ·
`routers/{sales,shop}.py` · `schemas/{sale,sales,shop}.py` ·
`models/{article_price,article_sales_audience,fx_rate}.py` · `services/payments/`

Der Verkauf lebte **am Artikel** (Profil + `article_prices` + Zielgruppe), nicht als
eigenes «Angebot»-Objekt. Die tragenden Entscheidungen:

- **Nur der Basispreis in CHF wird gepflegt**, alles andere ist abgeleitet – eine
  gestaffelte Pipeline (Kunden-/Zonenpreis → Rabatt → Währung → Steuer), und der
  Fremdwährungsbetrag ist **gepinnt** statt live umgerechnet.
- **EINE Kursquelle.** Der Shop zeigte unseren Tageskurs, Stripe belastete seinen –
  zwei Kurse für denselben Kauf. Gelöst, indem der Checkout Betrag **und** Währung
  vorgibt (Adaptive Pricing aus).
- **Zwei unabhängige Achsen**: Preismodell (Einmalkauf ↔ Abo) und Verfügbarkeit
  (ab Lager ↔ auf Bestellung). Ein Kauf war immer ein gewöhnlicher Auftrag; was an
  Bestand fehlte, deckte ein Nachschub-Unterauftrag.
- **Der Auftrag entstand erst bei bestätigter Zahlung** (`CheckoutIntent`), und die
  Retoure war kein eigener Typ, sondern derselbe Verkaufs-Beleg im **Kredit-Modus**.

## Dokumente und Belege

> **Wieder gebaut (Oktober 2026)** – neu, nicht aus dieser Datei: `docs/dokumente.md`. Hier
> steht nur noch, was der alte Anlauf entschieden hatte.

`services/{document,document_render,legal,consent,storage}.py` ·
`routers/{documents,document_files,legal,consent}.py` ·
`models/{document_file,document_link,document_blob,document_signoff,document_acknowledgement}.py`

Zwei Dinge, die man nicht verwechseln darf: ein **verfasstes** Dokument (Instanz mit
Objektnummer, aus einem Prozessschritt) und eine **hochgeladene** Fremddatei (Rechnung,
Lieferschein). Die Entscheidungen:

- **Freigabe als Sub-Prozess** (Entwurf → ausgestellt → Freigaben laufen → freigegeben),
  mit einer endlichen, geordneten Parteienliste; erst wenn alle signiert haben, ist es
  freigegeben. Daneben ein **offenes Publikum**, das anerkennen muss – das blockiert
  nie einen Auftrag, sondern erscheint als Gate beim nächsten Login.
- **Die Zuordnung ist n:m** und entsteht über einen Vorschlag, den ein Mensch bestätigt
  («Vorschlagen ≠ Ausführen»); ein Dokument entsteht nie objektlos.
- **Rechtstexte sind ein Zeiger auf einen Artikel** – neue Fassung = neuer Artikel +
  Ersetzen, die Auflösung folgt der Kette. Damit ist die AGB-Version geschenkt.

## KI

> **Wieder gebaut (Oktober 2026)** – neu, nicht aus dieser Datei: EINE Tür `services/ai.py`
> (Lesen, Verfassen, Tagesdeckel, jeder Aufruf im Log als `ai.call`), `docs/dokumente.md`. Hier
> steht nur noch, was der alte Anlauf entschieden hatte; der Assistent mit Werkzeugen ist
> nicht zurückgekommen.

`services/ai/` · `routers/ai.py` · `schemas/ai.py` · `models/ai.py`

Vier dünne Schichten (ADR 004, heute im Archiv `docs/history/adr/004-ki-layer.md`): Gateway (Anbieter
austauschbar), **KI-Identität** als System-Benutzer mit Objektnummer, **rechte-gescopte
Werkzeuge** (jedes Tool wrappt die bestehende Authz – Scoping ist Authz, nicht Prompt)
und die Autonomie-Regel: Entwürfe legt sie an, **Kritisches schlägt sie vor** und ein
Mensch bestätigt.

## Versand

`services/shipping/` (Shippo · Sendcloud · manual)

ADR 005 bleibt gültig in seiner Kernaussage: **Versand wird abgeleitet, nicht bestellt** –
aus Quelle und Ziel einer Bewegung folgt die Transportklasse, adressbasiert und ohne
Geofence. Der Beleg selbst ist inzwischen anders gelöst: eine Sendung **ist ein Einkauf**
– ein Geldvorgang (Ausgabe, Modul «Zahlung») neben dem Bewegen-Modul –, ein Frachtführer
ist ein Lieferant und der Tarifvergleich der Angebotsspiegel. Ein eigenes Versandmodul kommt darum nicht zurück; was fehlt, ist eine
Angebotszeile, die eine Anbindung füllt statt ein Mensch.

## Der Ereignis-Strom

`services/events.py` · `routers/events.py` · `schemas/event.py` · `models/event.py`

Eine append-only Outbox (`events`) als «ökonomische Wahrheit» für KI und Automatisierung.
Sie ist mitgegangen, weil sie nach dem Neuaufbau **kein einziger Schreiber mehr füllte** –
der Endpunkt lieferte einen Strom aus, in den nichts mehr floss. Die Wahrheit über das
Material steht seither im **Material-Journal** (heute `process.*` im Log; ADR 007 im Archiv `docs/history/adr/`); ein zweiter
Strom daneben wäre genau die zweite Wahrheit, die dieses Projekt nicht will. Die Tabelle
`events` ist mit Migration `152` gefallen.


## Der Feature-Schalter

`core/features.py` · `frontend/src/lib/features.ts`

Er hielt die Entscheidung «was ist an, was ist aus» an einer Stelle und mountete für jedes
abgeschaltete Modul einen Stub, der mit `503` und einem Grund antwortete statt mit
Schweigen. Das war richtig, solange der Code **da** war und nur nicht laufen sollte.

Nachdem er gelöscht ist, schaltet der Schalter nichts mehr: es gibt nichts einzuschalten.
Ein «abgeschaltet» zu melden, wo schlicht nichts existiert, wäre eine Auskunft, die nicht
stimmt – `404` ist die richtige Antwort. Der frontend-seitige Spiegel las ohnehin niemand
(die Datei war von keiner Seite aus erreichbar), und seine Beschriftungen waren bereits
von den Backend-Beschriftungen abgewichen: ein Spiegel, den nur ein Test vergleicht.

Wer einen dieser Bereiche neu baut, schreibt seinen Router – er legt keinen Schalter um.

## Die Adress-Helfer für Etikett, Briefkopf und Bezahlung

`services/address.py`: `of_user` · `one_line` · `same` (+ `person_name`, `_norm`) – `lines`
ist seither wieder in Gebrauch (Belegkopf)

`address.py` war die eine Übersetzung zwischen den historisch verschiedenen Spaltennamen
(`address_line1`/`postal_code` an der Person ↔ `street`+`street_nr`/`zip_code` am
Unternehmen) – gebaut für Versand-Etiketten, den PDF-Briefkopf und den Zahlungsanbieter.
Diese drei Leser sind mit ihren Bereichen gegangen; die Funktionen blieben stehen und
hatten danach **null** Aufrufer, auch keinen modulinternen.

Zwei Entscheidungen stecken darin und sind es wert, nicht neu hergeleitet zu werden:

* **`of_user` kapselt den Rückfall** «Lieferadresse, sonst Wohnadresse» (`ship_*` ≻ `*`).
  Er stand vorher an jeder Aufrufstelle einzeln ausgeschrieben – genau die Form, in der
  eine Adresse je nach Herkunft anders aussieht. Wer den Versand zurückbaut, holt die
  Funktion aus dem Commit `676a68c`, statt den Rückfall wieder zu verteilen.
* **`same` wertet zwei Adressen als denselben Ort** (normalisiert, ohne Sonderzeichen) –
  und **ohne echte Ortsangabe bewusst NICHT als gleich**, sonst gingen zwei leere
  Adressen als derselbe Ort durch. Daran hing die Transportklasse (ADR 005): «zwei
  interne Orte mit unterschiedlicher Adresse → Versand».

Geblieben ist, was heute wirklich jemand liest: `iso2` (Gebietskarte, Währung je
Gesellschaft), `of_company` + `has_content` (Impressum, Halter-Anschrift) und `make`.

## Die Start-Netze und die 161 Einzelmigrationen (Oktober 2026)

`main._ensure_columns` mit `_COLUMN_SAFETY_NET` · `_NUMERIC_SAFETY_NET` · `_NULLABLE_SAFETY_NET`
· `_INDEX_SAFETY_NET` · `_RAW_INDEX_SAFETY_NET`, `_DATA_REPAIRS`, `create_all`,
`_check_core_tables_shape`, `_bootstrap_admin`, Registry-Backfill und `setval` beim Start;
dazu die Reparatur-SQL der Fachschicht (`people.repair_sql`, `communication.*_repair_sql`,
`sites.KEY_INDEXES`/`backfill_keys`, `address_book.ADDRESS_INDEXES`,
`objects.backfill_registry`/`ensure_foreign_keys`) und `alembic/versions/001…161`.

**Der Stand:** der Commit vor dem Zusammenfassen auf `develop` (`git log -- backend/alembic/versions/161_drops.py`).

**Warum sie weg sind.** Die Netze waren der zweite Weg, als `start.sh` trotz gescheiterter
Migration startete (#778). Seit der Start dann **abbricht** (Cloud Run behält die alte
Revision) und `/health` + `check-schema.sh` jede Abweichung rot machen, fingen sie nichts
mehr – sie versteckten nur, was eine Migration vergessen hatte: die Registry `objects` und
ihr Fremdschlüssel entstanden **nie** aus einer Migration, nur aus dem Start. Die Basis
`161_baseline.sql` ist das Schema genau so, wie Migrationen + Netze es zusammen bauten
(Vergleich per `pg_dump`: identisch).

**Die Entscheidung darin:** ein Weg zum Schema, und der bricht laut. Wer eine Lücke findet,
schreibt eine Migration – der Wächter `test_schema_is_built_by_the_migrations` meldet sie
vorher in beide Richtungen.


## `audit_log`, `process_events` und das Protokollieren in den Diensten (November 2026)

`models/audit.py` (`AuditLog`) · `services/admin.py` (`log_audit`, rund 40 Aufrufe in Diensten
und Routern) · `main.audit_writes` (eine Zeile je schreibender Anfrage) · `models/process_event.py`
als Tabelle · `domain/process_log.py` (ihr append-only-Trigger).

**Was sie konnten.** `audit_log` hielt fest, was eine Stelle von Hand meldete (Feld, alt, neu,
`on_behalf`), dazu jede schreibende Anfrage als Pfad. `process_events` war das Journal des
Prozesses mit Fremdschlüsseln.

**Warum sie weg sind.** Zwei Logs, und das eine nur so vollständig wie die Disziplin jeder
Schreibstelle: was eine Stelle nicht meldete, stand nirgends. Ersetzt durch **das Log**
(Migration `166`, Projektakte `docs/konzept/lernende-firma.md` §1): die Datenbank schreibt jede
Zeilen-Änderung selbst, mit Handelndem und Vorgang, und scheitert ohne Handelnden. Die
Prozess-Ereignisse zogen als `process.*` ins Log um (gelesen über die Sicht `process_log`);
`audit_log` wurde nicht übernommen (keine Rückwärtskompatibilität). Die beiden Tabellen fallen
mit Migration `167` (Zwei-Deploy-Regel).

**Die Entscheidung darin:** protokolliert wird unter der Anwendung, nicht in ihr – eine neue
Tabelle, ein neuer Dienst, ein neues Feature hinterlassen ihre Spur von selbst.

## Die Zuteilung der Aufgaben, die Anwesenheit und «Abgeben» (Dezember 2026)

`services/tasks.dispatch` (eine Schleife unter `locks.TASKS`: wer frei und eingestempelt ist, wer am
längsten frei ist zuerst, bekommt die Aufgabe mit dem frühesten Datum) · `tasks.presence` (die
Anwesenheit in drei Sätzen aus der Zeiterfassung) · `tasks.hand` mit `POST /erp/tasks/{key}/hand`
und `task_focus.handed_key` («Abgeben», die Aufgabe kam erst nach einer anderen zurück) · die
Aufgabe `tasks` im Takt · am Zeichen meiner Aufgabe der Knopf «Abgeben».

**Was sie konnten.** Jede Person bekam genau eine Aufgabe zugeteilt, ohne zu wählen; wer nicht
eingestempelt war, bekam nichts Neues, eine Absenz gab ab.

**Warum sie weg sind.** Entscheid des Inhabers 06.12.2026: eine **Liste** statt einer Zuteilung –
jede Person sieht jede Aufgabe, die sie darf und kann, das früheste Datum zuerst, und **wer eine
nimmt, hat sie** (`tasks.take`, Bericht `docs/history/2026-12-06-aufgaben-liste.md`). Kompetenzen,
Datum, das rote Zeichen und `task_focus` (eine Person, eine Aufgabe) bleiben.

**Die Entscheidung darin:** der Mensch wählt, das System ordnet – ein Zuteilen, das Anwesenheit
aus Stempeln erraten muss, ist eine Regel mehr, als zehn Leute brauchen. Wer ein Zuteilen wieder
will, beginnt bei der Frage, woraus «da» folgt, nicht bei der alten Schleife.

## Kleine Entfernungen (Dezember 2026)

**`communication.move_note`** – «eine Notiz gehört woandershin»: am falschen Datensatz ein Vermerk
«ungültig – gehört zu …», am richtigen der Inhalt mit «verschoben von …»; die Notiz selbst blieb.
Es gab weder Route noch Oberfläche noch Vorschlag der KI – nur einen Test. **Entscheidung
(Inhaber 15.12.2026):** gebaut wird es, wenn die Handlung «Notiz gehört woandershin» kommt – dann
als Route, damit Mensch und KI denselben Weg haben. Die Regel bleibt: korrigiert wird, nicht
gelöscht. Letzte Fassung: Commit `4f3d9347`,
`backend/app/services/communication.py` (mit Test in `tests/test_verlauf.py`).

**Die Unterschrift als Foto** (`signature-pad` «Foto oder Datei», `lib/signature-ink.drawPhoto` mit
Otsu-Schwelle) – der Browser nahm Papier und Schatten von einem Foto der Unterschrift weg.
**Entscheidung (Inhaber 15.12.2026):** unterschrieben wird gezeichnet, mit der hinterlegten
Unterschrift oder auf Papier, dessen Scan das Original ablöst – ein vierter Weg war einer zu viel. Letzte Fassung: Commit `4f3d9347`.

**Vorschläge, die aufeinander warten** (`{"$handgriff": n}`, `depends`, «wartet auf») und **das Wissen in «Auf einen Blick»** (`services/pins`,
höchstens drei Aussagen der KI auf Knopfdruck). **Entscheidung (Inhaber 22.12.2026, U52):** was zusammengehört, ist EIN Vorschlag (Person mit neuer
Firma, Auftrag mit Positionen); drei Karten in der richtigen Reihenfolge zu übernehmen, verstand niemand. Die Zusammenfassung wiederholte, was im Verlauf steht,
und konnte sich irren; die Suche findet die Notiz selbst. Letzte Fassung: Commit `4f472354`.

**«Auf einen Blick» mit Umfeld** (`services/surroundings`: was in denselben Handlungen geschah und
worauf die eigenen Zeilen zeigen, eine Stufe, höchstens 50, als Marke für «hat sich etwas
geändert» und als Stoff für die KI). **Entscheidung (Inhaber 15.12.2026):** die Marke ist die
jüngste Log-Id am Datensatz selbst; das Wissen kommt nur auf Knopfdruck, also genügt das.

**Die Website-Statistik über Lesezeit, Ladezeit und Formular-Schritte** (`leave`, `lcp`, `cls`,
die Schritte des Anfrage-Formulars; Auswertungen Geschwindigkeit, Trichter, Sekunden je Seite).
**Entscheidung (Inhaber 15.12.2026):** die Statistik beantwortet eine Frage – «Was bringt
Anfragen?»; Ansicht mit Herkunft, Klick auf Telefon/Mail/Route und Anfrage genügen (die
Newsletter-Anmeldung zählte bis 16.12.2026 mit, siehe unten).

**Die Wiederholung «nach Anzahl»** (`LoopIn.count`, 1–1000, im `loop.set` als `left`, beim
Nachfolger eins weniger; die Wahl «Anzahl» in der Karte «Wiederholen»). **Entscheidung (Inhaber
15.12.2026):** eine Wiederholung endet am Datum («Bis») oder von Hand («Beenden») – zwei Wege
genügen. Ein `count` in neuer Eingabe wird abgewiesen (`unknown_field`), nie still verworfen; ein
`loop.set` von früher mit `left` steht unveränderlich im Log und läuft gelesen weiter wie
eingestellt (`domain/loop.go_on` · `follow` · `sentence`). Letzte Fassung: Commit `59be0ab9`.

**Die Anmeldeseite des Newsletters** (`/newsletter` mit `/newsletter/danke` in jeder Sprache, Link im
Fuss, `POST /api/v1/newsletter` → `newsletter.invite_address`: eine Bitte um Bestätigung an eine blosse
Adresse, direkt über `mailbox.send_direct`; die Person entstand erst mit dem Klick; dazu die Kennzahl
«Newsletter» der Website-Statistik). **Entscheidung (Inhaber 16.12.2026):** Bots trugen fremde und
erfundene Adressen ein, Honigtopf und Begrenzung je Absender halfen nicht gegen wechselnde IPs; jede
Eingabe schickte eine Mail hinaus, viele kamen als Rückläufer ins Postfach zurück. Angemeldet wird über
das Häkchen im Anfrage-Formular (es geht durch die Spam-Prüfung), im Konto oder auf die Bitte aus dem
ERP; Bestätigen und Abmelden bleiben. Ein Link der früheren Seite (nur die Adresse darin) sagt
«abgelaufen», `/newsletter` leitet auf die Startseite. **Ein Wiederaufbau bräuchte mindestens:**
Mindestzeit wie das Anfrage-Formular, die Spam-Prüfung der KI vor jeder Mail, höchstens eine Mail je
Adresse in 30 Tagen und einen Tagesdeckel für alle Bitten zusammen. Letzte Fassung: Commit `70e0ce3f`.

## Die Unterschrift auf dem Kontenplan (Dezember 2026)

Papier «Kontenplan» mit acht Fragen (Feld `books.plan`), unterschrieben von einer Person von aussen; ohne sie schrieb das ERP
keinen Monat fest. *Entscheidung darin:* eine Änderung an der Übersetzung bleibt nie unbemerkt – das hält jetzt die Prüfsumme
am Monat, ein Test und die Berichtigung im nächsten Monat. *Warum weg:* kein Gesetz verlangt sie (Inhaber 22.12.2026).

## Der alte Kern (Dezember 2026, Etappe E1)

`domain/{modules,chain,sampling,loop,voucher*,statuses (Stück-Achse)}` · `services/{process,orders,articles,
release,places,consumption,genealogy,flow,record,loop,voucher*,payment_list,workstep}` · die Datensätze Artikel,
Auftrag und Instanz im Feed · Prozess-Editor, Prozessbild, Beleg-Karte.

**Der Stand:** Commit `de156375` (E0, letzter Stand mit dem alten Kern). Die Logik steht wörtlich in
`docs/history/2026-12-neubau-e1-process-core.md` und `…-system-logic.md`. Die Tabellen fielen in E2
(Migration 216, mit Abbruch auf Produktion, falls eine Zeilen hat). Prod hatte 0 Artikel, 0 Aufträge, 0 Instanzen.

**Die alten Wörter der Kompetenzen** (Kommunizieren, Verrechnen, Bewegen, Prüfen; `LEGACY`, E2). *Entscheidung
darin:* eine Aufgabe braucht eine Kompetenz, die jemand im Personal hat. *Neu:* sieben Fähigkeiten (Glossar 18);
«Verrechnen» ist ein Recht, keine Fähigkeit (V15). Migration 216 bildete ab: Kommunizieren und Verrechnen →
Büro, Bewegen → Lager, Prüfen entfiel; der Admin bekam Konstruieren.

**Warum weg – für alle Einträge unten:** Neubau nach dem **Zielbild Fassung 9**
(`docs/konzept/neubau/zielbild-fassung-9.md`, eingefroren 18.12.2026), ohne Rückwärtskompatibilität für den Kern
(Zielbild 1, Grundsatz 7). Geplant war das Planen über Module «chaotisch und wirr» (Inhaber, r12-entscheide 7a).
Das Neue entsteht in Etappen (`docs/konzept/neubau/bauplan.md`); was gegenüber dem Alten entfällt, steht in
Zielbild Teil 8.

**Die fünf Modultypen** (Datenerfassung, Aussondern, Verbrauch, Bewegen, Zahlung; `MODULES`, `module_type`,
eingefrorene Modul-Kopie je Auftrag). *Entscheidung darin:* jede Wirkung hat einen Ort, ausgeführt über EINEN
Endpunkt. *Neu:* ein Grundelement, der **Schritt**, dazu Start und Schluss; die Wirkung folgt aus seinen Einträgen
(Prüfpunkte, «Womit»), nie aus einem Typ. Der Auftrag verweist auf eine unveränderliche Fassung (Zielbild 5.1,
R28–R29; E2, E10).

**Die Stichprobe** (`domain/sampling`, ein Anteil je Modul, gezogen beim Erreichen). *Entscheidung darin:* geprüft
wird, was gezogen ist; der Rest läuft erst nach bestandener Stichprobe. *Neu:* jeder Prüfpunkt gilt für jedes Stück
(R31); «manchmal» ist ein Schritt mit «nicht nötig» und Grund (R36, T8). Messen an einem Stück mit Inhalt ist
offen (Zielbild 10, Punkt 1; E11).

**Die Kette** (`domain/chain`: welches Modul auf welches folgen darf, Ausgang = `terminal`). *Entscheidung darin:*
ein Ausgang beendet den Weg, dahinter bietet der Editor nichts an. *Neu:* die Reihenfolge ist Start · Schritte ·
Schluss; der Schluss entscheidet je Stück, wohin es geht (R28, R41; E2, E13).

**Der alte Beleg – «eine Rechnung je Modul»** (Modul «Zahlung», Stufen Offerte → Zusage → Rechnung, Belegnummer
`<Auftrag>-<n>`, «Rechnung zurücknehmen» gibt es nicht, Gutschrift nur über die ganze Rechnung, MWST-Sätze als
Konstanten). *Entscheidung darin:* der Beleg IST die Rechnung; korrigiert wird durch Gegenbuchung, nie durch
Ändern; Steuer je Position, gerundet je Satz. *Neu:* mehrere Rechnungen je Beleg mit Art (Anzahlung, Teil,
Schluss), Teilgutschrift, Rechnungsnummer = Objektnummer des Papiers, Journalnummer je Gesellschaft, Steuercodes
mit Gültigkeit (Zielbild 6, R5, R60–R64; E2–E5). Auf Prod wurde der alte Beleg nie für eine echte Rechnung
benutzt (Bauplan §2). Das MWST-Wissen der alten Tests liegt als Soll in `backend/tests/money_cases/`. Als
Bibliothek bleiben `currency`, `incoterms`, `qrbill`, `a4`, der Kern von `stripe_pay`.

**Die Zahlungen-Liste** (`services/payment_list`, an Person und Gesellschaft) – eine Ableitung aus dem alten Beleg;
fällt mit ihm. *Neu:* aus den Geldereignissen (E3).

**Die Wiederholung, alt** (`domain/loop`, `services/loop`, Karte «Wiederholen», `loop.agreed` als stille Zusage je
Periode, alle verpassten Perioden nachgeholt). *Entscheidung darin:* jeder Auftrag hat höchstens einen Nachfolger;
fehlt etwas, wartet er. *Neu:* Lieferabo und Miete; die Zusage des ersten Auftrags trägt, nach einem Halt nur die
älteste verpasste Lieferung plus Aufgabe, Miete holt immer nach (Zielbild 6.5/6.6, R74–R76; E15). `tick.loop` ist aus.

**Das Einzelinstanz-Modell** (Instanz als Gruppe mit `kind = einzeln | batch`, Einzelinstanz mit Suffix-Nummer
ohne Objektnummer, gespeicherte Stück-Status Freigegeben · Im Prozess · Verbaut · Verkauft). *Entscheidung darin:*
gearbeitet wird nur am einzelnen Stück, jede höhere Ansicht ist eine Summe. *Neu:* jedes Stück ist ein Ding mit
eigener Nummer, Inhalt und Los am Stück; gespeichert sind nur «gesperrt» und «verschrottet» (R2, R6, R7; E9).

**Die Abweichung als Auftrag** (wer Gesperrtes, Verbautes oder Verkauftes greift, ist ein Abweichungsauftrag;
Rückführung an der Verbindung `order_units.return_to_order_id`; Auftragsstatus «Abgebrochen»). *Entscheidung
darin:* was geschah, wird festgehalten, nicht verboten; das Greifen IST das Aufheben. *Neu:* die Abweichung steht
im Auftrag selbst, mit Grund und Namen (R17, R34, R38); der Ausgang ist abgeleitet (R44; E9, E11).

**Der Ort als Zeiger** (`instance_units.place_object_id` ↔ `place_unit_id`, `services/places`). *Entscheidung
darin:* ein Halter, keine Zyklen, der Ort ändert nie Status oder Zugehörigkeit. Diese Entscheidung bleibt – nur die
Schreibstelle fällt mit dem Einzelinstanz-Modell. *Neu:* Ort am Stück, Halter Stück · Person · Firma; «frei bei
uns» aus Eigentum und Halter-Kette statt aus einem Status (R13, R14; E9).
