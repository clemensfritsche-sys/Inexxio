# Zahlungsdienst (Stripe) — Setup

> **Stand E3 (Dezember 2026): online mit Karte über Stripe Checkout (gehostet).** Auf `/dokument`
> einer offenen Rechnung (offen > 0.05, beide Schlüssel gesetzt) steht «Mit Karte bezahlen»
> (`POST /api/v1/public/document/{token}/{nr}/pay` → Bezahlseite von Stripe über den offenen Betrag,
> Metadaten `company` · `voucher` · `invoice`, zurück auf `/dokument?t=…`). **Gebucht wird nur durch
> den Webhook** (`checkout.session.completed` mit `payment_status = paid` → `payments.record`, Weg
> `online`, Referenz = `payment_intent`; eine zweite Zustellung bucht nichts). Was unten über das
> eingebettete Payment Element, Beleg und Erstattung steht, beschreibt den alten Stand (Erstatten
> kommt mit E5); die Einrichtung der Schlüssel gilt weiter, die Ereignisse des Webhooks stehen in §3.

Der Zahlungsdienst ist **optional**. Ohne Schlüssel läuft alles unverändert: bezahlt wird
per **Überweisung**, und die trägt ein Mensch ein. Das ist kein Fallback, sondern der
B2B-Normalfall — der Knopf «Jetzt bezahlen» erscheint dann gar nicht erst.

> **Das ERP nennt Betrag und Währung. Stripe kassiert.**
>
> Im Vorgängersystem stand es umgekehrt (dort hiess es wörtlich «Stripe ist Quelle der
> Wahrheit»), und daraus kam fast die ganze Komplexität: `stripe_*`-Snapshot-Spalten an
> vier Tabellen, ein Webhook, der **Aufträge erzeugte**, ein `CheckoutIntent` mit
> Reservierungen und ein Aufräumer für verlassene Warenkörbe. Heute schreibt der Webhook
> **eine Zeile Geld** (`services/voucher.record_payment`) und sonst nichts.

> ►►► **Bezahlt wird BEI UNS, nicht dort.** ◄◄◄
>
> Es gibt keinen Zahllink mehr. Der Zahlende — Kunde **oder** Personal — bleibt im ERP:
> die Karte, die Wörter, der Betrag und der Knopf sind unsere. Vom Dienst kommen nur die
> **Eingabefelder** (ein *Payment Element* in einem iframe), und das ist ihr Sinn: so
> berührt **keine Kartennummer je unseren Server**. Die 3-D-Secure-Abfrage gehört der
> Bank; sie liesse sich gar nicht nachbauen.
>
> **Was das ERP weiss, wird nicht gefragt**: Name, E-Mail und Rechnungsadresse der
> Gegenpartei reisen mit und werden dem Element als feste Angabe übergeben. Fehlt die
> Adresse, fragt es sie — eine halbe Vorbelegung wäre schlechter als die Frage.

## 1. Sandbox-Schlüssel

Im Stripe-Dashboard oben das **Sandbox/Test**-Konto wählen. Unter
**Developers → API keys** beide kopieren:

| Schlüssel | wofür |
|---|---|
| **Secret key** (`sk_test_…`) | Der Server legt die Zahlungsabsicht an und prüft den Webhook. |
| **Publishable key** (`pk_test_…`) | Der Browser rendert damit das Formular. |

**Beide sind Pflicht**, und das ist eine Ableitung, keine Einstellung: einer allein wäre
eine halbe Strasse — der Knopf erschiene, und der Dialog bliebe leer
(`config.payment_service_ready()`).

> **Zwei Schlüssel, zwei Wege — und das ist kein Widerspruch.** Der *Secret Key* ist ein
> Geheimnis und gehört in den Secret Manager (§4). Der *Publishable Key* ist **keines**:
> er steht in jeder Bezahlseite der Welt im Quelltext, und er steht auch bei uns im
> Browser jedes Zahlenden. Ihn wie ein Geheimnis zu behandeln kostet zwei `gcloud`-Befehle
> und eine IAM-Bindung und schützt **nichts**. Er steht darum als **einfache Variable** im
> Deploy (§5) — genau dort, wo `NEXT_PUBLIC_FIREBASE_API_KEY` seit jeher steht, und aus
> demselben Grund: gleiche Sache, gleicher Weg.

## 2. Dashboard: Zahlungsarten und Adaptive Pricing

**Welche Arten angeboten werden, entscheidet das Konto**, nicht unser Code:
**Settings → Payments → Payment methods**. Für die Schweiz sinnvoll: **Karte** und
**TWINT** (≈ 1.3 % + 0.30 statt 1.5–2.9 % + 0.30 — die günstigere Sofortzahlung). Unser
Code fragt `automatic_payment_methods` und führt **keine eigene Liste**: die wäre die
zweite Stelle, an der beim nächsten Freischalten jemand nichts sieht.

> **Stand im Sandbox-Konto** (gemessen am 05.09.2026, `payment_method_configurations`):
> **Karte an**, **TWINT aus** (`available: false` — Stripe schaltet es erst frei, wenn das
> Konto aktiviert ist). Bezahlen geht damit heute per Karte; TWINT ist **ein Schalter im
> Dashboard**, keine Code-Änderung. An gibt es daneben eine ganze Reihe, die für ein
> Schweizer B2B-ERP kaum passt (Klarna, Link, Amazon Pay, Bancontact, EPS, BLIK, MB Way,
> Pix, Satispay) — sie stehen sonst alle im Formular. Was davon bleibt, ist eine
> **Konto**-Entscheidung; der Code fragt sie nicht.

**Adaptive Pricing → Disabled** (das ist der Standard — **nicht** aktivieren). Wir geben
Betrag **und** Währung vor (`stripe_pay.prepare`); wäre es an, rechnete Stripe unsere Zahl
mit **seinem** Kurs erneut um: angezeigt € 11.80, belastet € 11.82.

**Stripe Tax bleibt aus.** Es berechnete eine Steuer, die wir nicht kennen — die
Umkehrung des Grundsatzes oben. Die Steuer steht am Beleg (`vouchers.vat`).

### Wo die Rechnungsnummer steht — und warum «Stripe» auf der Karte steht

Drei Texte, drei Orte, und nur zwei davon gehören uns (Testnotiz #858):

| Text | wer setzt ihn | was er ist |
|---|---|---|
| **Description** | wir, je Zahlung | «Rechnung 100000884» — der **menschliche** Ort, den man im Dashboard liest. |
| **Metadata** | wir, je Bezahlseite und Zahlung | `company` · `voucher` · `invoice` — der **maschinelle**; damit findet der Webhook den Beleg und prüft, dass Gesellschaft, Beleg und Rechnung zusammenpassen (`stripe_pay._voucher_of`). |
| **Statement descriptor** | das **Konto** | Der Text, den die **Bank** dem Karteninhaber auf der Abrechnung zeigt. Höchstens 22 Zeichen. |

Der dritte lautet «Stripe», **solange das Konto nicht aktiviert ist** — er ist keine
Eigenschaft der Zahlung und lässt sich darum auch nicht je Zahlung setzen: er steht unter
**Settings → Business → Public details**. Eine Rechnungsnummer gehört ohnehin nicht
hinein: 22 Zeichen sind für den **Namen** da, an dem jemand die Belastung wiedererkennt,
und wer den Beleg sucht, findet ihn über die Beschreibung.

**Bezahlt wird immer genau eine Rechnung** (die des Dokuments auf `/dokument`, über ihren offenen Betrag), nie ein
Saldo — darum steht dort *eine* Nummer und nicht «Auftrag …». Wer eine Überweisung über
zwei Rechnungen hat, storniert sie und stellt eine gemeinsame.

## 3. Webhook-Endpoint

**Die Adresse für `inexxio-dev` lautet:**

```
https://inexxio-dev.web.app/api/v1/payments/webhook
```

Das ist die Adresse der **Website**, und sie ist trotzdem richtig: Firebase Hosting leitet
`/api/**` an den Cloud-Run-Dienst weiter (`firebase.json`, Rewrite auf
`inexxio-backend-dev` in `europe-west6`). Die direkte Cloud-Run-URL des Dienstes ginge
ebenso — sie ist nur nirgends aufgeschrieben, während diese hier stabil und bekannt ist.

> **Woran man merkt, ob der Umweg trägt:** die Signatur gilt für die **rohen Bytes**.
> Käme der Rumpf verändert an, wäre die Antwort `400 {"detail":"Ungültige Signatur."}` —
> im Stripe-Dashboard sofort sichtbar, ohne dass jemand raten muss. Die erste Testzahlung
> (§6) beantwortet das also mit. Bleibt es dabei, **direkt auf die Cloud-Run-URL** zeigen
> (`gcloud run services describe inexxio-backend-dev --region europe-west6
> --format='value(status.url)'`) — das ist derselbe Dienst, nur ein Hop weniger.

**Im Dashboard:**

1. **Developers → Webhooks → Add endpoint**
2. **Endpoint URL**: die Adresse oben
3. **Events** — genau dieses eine, mehr liest der Code nicht (E3):
   - `checkout.session.completed`
4. Speichern → **Signing secret** (`whsec_…`) kopieren.

> ⚠ **Seit E3 ist es wieder `checkout.session.completed`** (die gehostete Bezahlseite). Ein
> Endpoint, der noch auf `payment_intent.succeeded` · `charge.refunded` · `refund.updated` hört
> (Stand bis E1), muss **umgestellt** werden – sonst bleibt eine bezahlte Rechnung auf «offen»,
> obwohl das Geld da ist. **Für `inexxio-dev` steht das noch aus** (Endpoint
> `we_1TnvmEQr3aoUqi8iTHk0Ukj0`). **Umstellen, nicht neu anlegen** — und das ist der Punkt: das *Signing Secret* eines Endpoints ändert sich
> beim Umstellen **nicht**, `STRIPE_WEBHOOK_SECRET` bleibt also gültig. Ein neuer Endpoint
> hätte ein neues Secret gebraucht, und bis es im Secret Manager steht, liefe jede Meldung
> in «Ungültige Signatur».

**Oder in einem Aufruf** (dasselbe, nur ohne Klicks — die Antwort enthält das `secret`,
und zwar **nur bei der Anlage**):

```bash
curl -sS https://api.stripe.com/v1/webhook_endpoints \
  -u "sk_test_DEIN_KEY:" \
  -d url="https://inexxio-dev.web.app/api/v1/payments/webhook" \
  -d "enabled_events[]=checkout.session.completed" \
  -d description="Inexxio dev" | python3 -m json.tool
```

Die Antwort nennt, was geschah: `booked` (gebucht) · `known` (schon gebucht) · `unpaid` (abgeschlossen,
nicht bezahlt) · `unknown` (passt zu keiner Rechnung – Meldung `error`, nichts gebucht). Jedes andere
Ereignis wird mit `200 {"status":"ignored"}` quittiert. Ein Fehlercode darauf
brächte Stripe nur dazu, es endlos erneut zuzustellen.

> **Bis der Endpoint steht, ist die Zahlung eine Einbahnstrasse**: die Karte kassiert, aber
> die Buchung entsteht erst mit der Rückmeldung — der Vorgang bliebe auf «offen» stehen.
> Der Rückweg läuft bewusst über den Webhook und nicht über den Browser: wer ihn nach der
> Zahlung schliesst, darf keine Buchung verschlucken.

> **Das neue Signing Secret muss danach nach Secret Manager** (§4) — und der Dienst
> **neu starten**, sonst prüft er gegen das alte. Ein Secret aus einer früheren
> Einrichtung passt **nicht**: es gehört zu *jenem* Endpoint, und jede Meldung liefe in
> «Ungültige Signatur» (400). Das ist die richtige Antwort und sieht trotzdem aus wie ein
> kaputter Webhook — darum hier genannt.
>
> Bei der Gelegenheit: **alte Endpoints im Dashboard löschen**. Einer, der auf eine
> Adresse des Vorgängersystems zeigt, stellt weiter zu und sammelt Fehlversuche.

## 4. Die zwei Geheimnisse im Google Secret Manager (`inexxio-dev`)

Nur diese beiden — der *Publishable Key* ist keines und geht den kürzeren Weg (§5).

```bash
printf '%s' 'sk_test_DEIN_KEY' | gcloud secrets create STRIPE_SECRET_KEY \
  --project=inexxio-dev --replication-policy=automatic --data-file=-

printf '%s' 'whsec_DEIN_SECRET' | gcloud secrets create STRIPE_WEBHOOK_SECRET \
  --project=inexxio-dev --replication-policy=automatic --data-file=-
```

Existieren sie schon, eine neue Version anhängen:

```bash
printf '%s' 'sk_test_…' | gcloud secrets versions add STRIPE_SECRET_KEY --project=inexxio-dev --data-file=-
printf '%s' 'whsec_…'   | gcloud secrets versions add STRIPE_WEBHOOK_SECRET --project=inexxio-dev --data-file=-
```

**Zugriff** (einmalig) für den Cloud-Run-Service-Account:

```bash
for S in STRIPE_SECRET_KEY STRIPE_WEBHOOK_SECRET; do
  gcloud secrets add-iam-policy-binding "$S" --project=inexxio-dev \
    --member="serviceAccount:cloudrun-backend@inexxio-dev.iam.gserviceaccount.com" \
    --role="roles/secretmanager.secretAccessor"
done
```

> **Reihenfolge:** erst die Secrets anlegen, dann deployen — `--set-secrets` referenziert
> sonst etwas, das es nicht gibt, und der **ganze** Deploy schlägt fehl (nicht nur die
> Zahlung). Beide stehen für `inexxio-dev` bereits dort; die Deploy-Zeile nennt sie, und
> der Deploy läuft.

## 5. Der öffentliche Schlüssel: eine Zeile im Deploy

**Für `inexxio-dev` steht sie** (05.09.2026) — in `.github/workflows/deploy-dev.yml` beim
Cloud-Run-Deploy, als Teil von `--set-env-vars`:

```
--set-env-vars "APP_ENV=development,FRONTEND_BASE_URL=https://inexxio-dev.web.app,STRIPE_PUBLISHABLE_KEY=pk_test_…" \
```

Kein Secret Manager, kein `gcloud`, keine IAM-Bindung — der Wert steht ohnehin im Browser
jedes Zahlenden, genau wie `NEXT_PUBLIC_FIREBASE_API_KEY` ein paar Zeilen tiefer. Für die
Produktion tritt der `pk_live_…` an dieselbe Stelle.

**Ohne diese Zeile ist der Dienst schlicht nicht eingerichtet** — kein Fehler, kein Stub,
kein 503: `payment_service_ready()` ist `False`, und der Knopf «Jetzt bezahlen» erscheint
nicht (`VoucherEmbed.can` führt `pay_online` dann gar nicht).

## 6. Testen (Sandbox)

1. Artikel mit einem **Zahlung**-Modul anlegen (Richtung **Einnahme**, ein Partner),
   Auftrag freigeben.
2. Am Beleg: Positionen bepreisen, Fristen und Lieferbedingung setzen → **Anbieten** →
   **Offerte annehmen** → **Rechnung stellen**.
3. Im Fach **Begleichen** steht der offene Betrag; als Zahlungsart **Karte** wählen –
   daneben **«Jetzt bezahlen»**.
4. Klicken → das Formular öffnet sich **in der Karte**: Testkarte
   `4242 4242 4242 4242`, beliebiges künftiges Datum, beliebige CVC/PLZ. Name, E-Mail und
   Adresse stehen schon da, wenn sie am Benutzer gepflegt sind.
5. Nach der Zahlung meldet der **Webhook** – nicht der Browser: die Zeile erscheint mit
   der `pi_…`-Referenz in der Buchungsliste. (Die Karte sagt darum «ausgeführt» und nicht
   «gebucht»: dazwischen liegt eine Sekunde, die niemandem gehört.)
6. **Als Gegenpartei prüfen**: mit dem Benutzer anmelden, der als Partner eingetragen ist
   — er sieht den Auftrag, sein Modul, den offenen Betrag und denselben Knopf. Er sieht
   **keine** Freigabe-Liste, keine fremden Preise und hat **keine** Buchungs-Knöpfe.
7. **Erstatten** an der Kartenzahlung («Online erstatten», `refund_online` →
   `stripe_pay.refund`; idempotent, der Knopf verschwindet, sobald nichts mehr erstattbar
   ist) oder im Stripe-Dashboard → `charge.refunded` bucht **je Erstattung** eine
   negative Zahlung mit eigener Referenz. Gebucht wird in beiden Fällen nur vom Webhook.
   Scheitert sie später, bucht `refund.updated` sie zurück («Erstattung gescheitert»).

## Was es bewusst NICHT gibt

| | warum |
|---|---|
| Ein Zahllink / gehostete Kasse | Der Kunde stand auf einer fremden Seite mit fremdem Namen. Die Bezahlkarte ist unsere; nur die Eingabefelder gehören dem Dienst — und genau deshalb berührt keine Kartennummer unseren Server. |
| Ein Kunden-Datensatz beim Dienst (`Customer`) | Zwei Stammdaten für dieselbe Person, und die zweite ausserhalb des ERP. Die Angaben reisen je Zahlung mit. |
| Eine Quittungs-Mail des Dienstes | Fremdes Briefpapier für einen Vorgang, der bei uns steht. Der Nachweis ist die Zeile am Beleg. |
| Eine eigene Liste von Zahlungsarten | Was angeboten wird, entscheidet das Konto (`automatic_payment_methods`). Eine zweite Liste sähe beim nächsten Freischalten nichts. |
| Ein `manual`-Provider | Er simulierte einen Zahlungsdienstleister samt eigener Bezahlseite. Eine Überweisung braucht keine Simulation — sie braucht ein Feld. |
| Ein Provider-Rahmen mit zwei Implementierungen | Eine Abstraktion über einer Zeile. |
| Stripe Tax | Es berechnete eine Zahl, die wir nicht kennen. |
| Customer Portal / Subscriptions | Wiederkehrende Aufträge werden eine **Schlaufe im Prozess** (PROCESS_CORE §6.6), kein Abo-Objekt beim Zahlungsdienst. |
| `stripe_customer_id` & Co. | Die Id steht in `voucher_entries.reference` — in derselben Spalte, in der bei einer Überweisung der Zahlungszweck steht. Ein Feld, zwei Wege. |
| Ein zweiter Weg für die **Buchung** einer Erstattung | Den Knopf gibt es seit Testnotiz #860 (`refund_online` → `stripe_pay.refund`) — wer im Dashboard erstattet, müsste das ERP verlassen und dort die Zahlung wiederfinden, die hier eine Zeile mit einer Nummer ist. **Gebucht** wird trotzdem nur vom Webhook (`charge.refunded`): der Auslöser ist neu, die Quelle nicht. |
| Eine Überweisung beim Dienst | Für **CHF** bietet er gar keine an, und wo er sie anbietet, kostet sie Gebühren für Geld, das sonst gratis ankommt. Genau deshalb überweist man — die **QR-Rechnung** (`services/qrbill`) ist eine Auskunft, keine Buchung. |

## Go-Live

Für die Produktion dieselben Schritte im Live-Modus und mit `inexxio-prod`; die
Endpoint-URL zeigt dann auf das Prod-Backend. **Zuerst in der Sandbox durchspielen** —
ein falsch gesetzter Webhook fällt sonst erst auf, wenn Geld fliesst.
