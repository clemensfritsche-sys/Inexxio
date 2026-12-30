# Zahlungsdienst (Stripe) — Setup

> **Stand 29.12.2026: online mit Karte über Stripe Checkout mit Elements – das Zahlblatt steht auf unserer Seite**
> (am Handy ein Blatt von unten, am Computer ein Fenster in der Mitte). Auf `/dokument` einer offenen Rechnung (offen > 0.05,
> alle drei Schlüssel gesetzt) steht der Knopf «Mit Karte bezahlen» mit dem Betrag. Ein Klick öffnet das Blatt und holt
> `POST /api/v1/public/document/{token}/{nr}/pay` (`{lang}` = Sprache der Seite) →
> `{client_secret, publishable_key}`; **erst dann** lädt der Browser Stripe.js (`@stripe/stripe-js`,
> `loadStripe` → `initCheckoutElementsSdk`, `lib/pay-field`) und setzt die Bausteine ein: oben Apple Pay und Google Pay, wo das
> Gerät sie kennt, darunter Karte und TWINT, mit den echten Zeichen der Anbieter und in unseren Farben. Mit Karte und Apple Pay
> bleibt der Kunde auf der Seite. TWINT und manche Bank wechseln in ihre App; danach kommt er auf `/dokument?t=…&bezahlt=<Rechnung>&sitzung=<Kennung>` zurück;
> in beiden Fällen ruft die Seite `POST …/{nr}/pay/{sitzung}` (der Server liest den Stand bei Stripe – `paid` · `pending` · `open`) und
> sagt ihn in einem Satz. **Gebucht wird durch den Webhook oder bei der Rückkehr**, je nachdem, was zuerst kommt, beide über
> `stripe_pay._book` (`checkout.session.completed` bzw. gelesene Sitzung mit `payment_status = paid` → `payments.record`, Weg `online`, Referenz =
> `payment_intent`; ein zweites Mal bucht nichts). Die gehostete Bezahlseite (E3) gibt es nicht mehr.
> **Seit E5 Runde 2 (20.12.2026):** ein **eingeschränkter Schlüssel** `rk_…` statt `sk_…` (§1), **«Mit Karte
> erstatten» im ERP** (§3 «Erstatten») und eine **eigene Zahlungsbestätigung** nach einer Kartenzahlung – die
> Quittungen von Stripe sind darum aus (§2).

**Die Checkout Session** (`stripe_pay.checkout`, API-Fassung `2026-09-30.endive` des SDK 16.0):

| Parameter | Wert | warum |
|---|---|---|
| `ui_mode` | `elements` | einzelne Bausteine im eigenen Zahlblatt; der Direktkauf der Website bleibt bei `embedded_page` (Adresse und Versand fragt dort der Dienst) |
| `line_items` | eine Zeile «Rechnung <Nr>», offener Betrag in der kleinsten Einheit der **Währung der Rechnung** | das ERP nennt Betrag und Währung |
| `adaptive_pricing` | `{"enabled": false}` | **ausdrücklich aus** – Stripe rechnete sonst in die Währung des Kunden um, mit seinem Kurs |
| `locale` | `de` · `fr` · `en` · `it` (Sprache der Seite) | das Zahlfeld spricht wie `/dokument` |
| `customer_email` | E-Mail der Partei der Rechnung, wenn sie eine gültige hat | ohne E-Mail nimmt der Dienst keine Zahlung an; fehlt sie, fragt das Blatt danach |
| `return_url` | `/dokument?t=…[&lang=…]&bezahlt=<Nr>&sitzung={CHECKOUT_SESSION_ID}` | nur wer die Seite zum Bezahlen verlässt (TWINT, manche Bank), kommt hierher zurück (`confirm` mit `redirect: if_required`) |
| `metadata` (auch am PaymentIntent) | `company` · `voucher` · `invoice` | der Webhook findet den Beleg (unverändert seit E3) |
| nicht gesetzt | `billing_address_collection` (Standard `auto`: nur, wenn eine Zahlart sie verlangt), `phone_number_collection`, `allow_promotion_codes`, `payment_method_types` | minimale Eingaben; welche Zahlarten, entscheidet das Dashboard (dynamische Zahlarten) |

## 1. Sandbox-Schlüssel

Im Stripe-Dashboard oben das **Sandbox/Test**-Konto wählen. Unter
**Developers → API keys** beide kopieren:

| Schlüssel | wofür |
|---|---|
| **Eingeschränkter Schlüssel** (`rk_test_…`) | Der Server legt die Bezahlung (Checkout Session) an, liest ihren Stand, löst Erstattungen aus und liest sie. |
| **Publishable key** (`pk_test_…`) | Der Browser setzt damit das Zahlfeld ein (`loadStripe`). |

**Der eingeschränkte Schlüssel statt des Secret Key** (Entscheid E1): unter **Developers → API keys → Create
restricted key** genau diese Rechte setzen, alles andere «None»:

| Bereich | Recht | wofür |
|---|---|---|
| Checkout Sessions | **Write** | `stripe.checkout.Session.create` (`stripe_pay.checkout`) und `retrieve` (`returned`), `expire` (`_close`: das frühere Zahlfeld) – Write schliesst Read ein |
| Charges | **Read** | was eine Zahlung ist, lesen (Erstattungen einer Zahlung) |
| Refunds | **Write** | «Mit Karte erstatten» (`stripe.Refund.create`, `stripe_pay.card_refund`) und die Erstattungen einer Zahlung lesen (`Refund.list` im Webhook) |

Er kommt wie bisher in `STRIPE_SECRET_KEY` (§4) – **der Code macht keinen Unterschied** zwischen `sk_…` und `rk_…`
(nur «gesetzt oder nicht», `config.payment_service_ready`). Fehlt ihm ein Recht, antwortet der Dienst mit einem
Fehler, und die Tür sagt den allgemeinen Satz «Der Zahlungsdienst hat die Anfrage abgelehnt …»; im Protokoll steht
der Bereich, der fehlt. Den Webhook prüft das Signing Secret, nicht der Schlüssel.

**Beide sind Pflicht**, und das ist eine Ableitung, keine Einstellung: einer allein wäre
eine halbe Strasse — der Knopf erschiene, und das Zahlfeld bliebe leer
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
Code setzt an der Checkout Session **keine** `payment_method_types` (dynamische Zahlarten) und führt **keine eigene Liste**: die wäre die
zweite Stelle, an der beim nächsten Freischalten jemand nichts sieht.

> **Stand im Sandbox-Konto** (gemessen am 05.09.2026, `payment_method_configurations`):
> **Karte an**, **TWINT aus** (`available: false` — Stripe schaltet es erst frei, wenn das
> Konto aktiviert ist). Bezahlen geht damit heute per Karte; TWINT ist **ein Schalter im
> Dashboard**, keine Code-Änderung. An gibt es daneben eine ganze Reihe, die für ein
> Schweizer B2B-ERP kaum passt (Klarna, Link, Amazon Pay, Bancontact, EPS, BLIK, MB Way,
> Pix, Satispay) — sie stehen sonst alle im Formular. Was davon bleibt, ist eine
> **Konto**-Entscheidung; der Code fragt sie nicht.

**Adaptive Pricing** schaltet der Code je Bezahlung aus (`adaptive_pricing.enabled = false`) – die
Einstellung im Dashboard spielt darum keine Rolle; trotzdem **nicht** aktivieren. Wir geben Betrag **und**
Währung vor; wäre es an, rechnete Stripe unsere Zahl mit **seinem** Kurs erneut um: angezeigt € 11.80,
belastet € 11.82.

### Domains registrieren (Apple Pay, Google Pay, Link)

**Beim Zahlfeld auf unserer Seite Pflicht** (anders als bei der gehosteten Seite, die auf `checkout.stripe.com`
lief): jede Domain, auf der das Zahlfeld steht, muss unter **Settings → Payment method domains**
(`dashboard.stripe.com/settings/payment_method_domains`) eingetragen sein – sonst fehlen Apple Pay (Pflicht),
Google Pay und Link im Feld still, die Karte geht trotzdem. Einzutragen:

- Sandbox: `inexxio-dev.web.app`
- Live: `inexxio.com` (und jede weitere Domain, unter der `/dokument` erreichbar ist, z. B. `www.inexxio.com`,
  `inexxio-prod.web.app`). Eine im Live-Modus eingetragene Domain gilt auch in den Sandboxes.

Apple Merchant ID oder Zertifikat braucht es nicht – das erledigt Stripe. Die Seite erlaubt Zahlungen im
Rahmen von Stripe (`Permissions-Policy: payment=(self "https://js.stripe.com" "https://checkout.stripe.com")`,
`firebase.json`).

### Browser-Schutzregel (CSP)

Was das Zahlfeld auf unserer Seite braucht, steht in `firebase.json` (laut Stripe «Integration security guide»,
Abschnitte Stripe.js und Checkout, gelesen am 20.12.2026):

| Direktive | Stripe |
|---|---|
| `script-src` | `https://js.stripe.com` `https://*.js.stripe.com` `https://checkout.stripe.com` |
| `frame-src` | `https://js.stripe.com` `https://*.js.stripe.com` `https://hooks.stripe.com` `https://checkout.stripe.com` |
| `connect-src` | `https://api.stripe.com` `https://checkout.stripe.com` |
| `img-src` | `https://*.stripe.com` |

Unsere Schrift lädt der Rahmen von Stripe von uns: `/fonts/**` trägt darum `Access-Control-Allow-Origin: *`.

Link (`*.link.com`) läuft im Rahmen von Stripe und steht darum nicht in unserer Regel. Fehlt dort etwas, zeigt
die Konsole des Browsers «Refused to …» – dann genau diese Adresse ergänzen, nicht breiter.

### Quittungen des Dienstes aus

**Settings → Business → Customer emails** (`dashboard.stripe.com/settings/emails`): **«Successful payments»** und
**«Refunds»** ausschalten. Nach einer Kartenzahlung schreibt das ERP selbst eine kurze Bestätigung im Kleid des
Hauses (E3, `stripe_pay._thank`, genau einmal – nur eine neu gebuchte Zahlung); eine zweite Mail von Stripe wäre
fremdes Briefpapier für denselben Vorgang. Die Bestätigung kommt nur mit verbundenem Postfach der Gesellschaft
und einer E-Mail der Partei (wie die Eingangsbestätigung der Website).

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
3. **Events** — genau diese acht, mehr liest der Code nicht:
   - `checkout.session.completed`
   - `checkout.session.async_payment_succeeded` (eine Zahlart, die erst später bestätigt –
     ohne dieses Ereignis bliebe eine solche Zahlung nie gebucht)
   - `charge.refunded` (seit E5a: eine Erstattung – im ERP mit «Mit Karte erstatten» oder im Dashboard
     ausgelöst – wird im ERP eine Rückzahlung `online` an der Rechnung, je Erstattung `re_…` genau einmal)
   - `charge.refund.updated` (eine Erstattung, die beim ersten Ereignis noch `pending` war, wird
     gebucht, sobald sie `succeeded` ist; eine im ERP ausgelöste, die `failed` bzw. `canceled` wird, wartet
     nicht mehr – Ereignis `money.refund_failed`, Antwort `failed`)
   - `refund.updated` und `refund.failed` (eine Erstattung, die nach der Buchung doch noch scheitert, etwa weil die Karte
     nicht mehr gilt: die Rückzahlung wird mit einer Gegenbuchung aufgehoben und der Betrag steht wieder als «zu viel bezahlt» da)
   - `charge.dispute.created` und `charge.dispute.closed` (eine Kartenzahlung ist angefochten bzw. entschieden:
     **gebucht wird nichts**, aber es kommt eine Meldung per Mail – Auftrag, Betrag, bis wann im Dashboard zu
     antworten ist, danach der Ausgang; Antwort `reported`)
4. Speichern → **Signing secret** (`whsec_…`) kopieren.

> ⚠ **Seit E3 ist es wieder `checkout.session.completed`** (die gehostete Bezahlseite). Ein
> Endpoint, der noch auf `payment_intent.succeeded` · `charge.refunded` · `refund.updated` hört
> (Stand bis E1), muss **umgestellt** werden – sonst bleibt eine bezahlte Rechnung auf «offen»,
> obwohl das Geld da ist. **`inexxio-dev`** (Endpoint `we_1TnvmEQr3aoUqi8iTHk0Ukj0`) hört seit
> 19.12.2026 auf `checkout.session.completed`; **`checkout.session.async_payment_succeeded` ist
> dort noch hinzuzufügen**. **Umstellen, nicht neu anlegen** — und das ist der Punkt: das *Signing Secret* eines Endpoints ändert sich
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
  -d "enabled_events[]=checkout.session.async_payment_succeeded" \
  -d "enabled_events[]=charge.refunded" \
  -d "enabled_events[]=charge.refund.updated" \
  -d "enabled_events[]=refund.updated" \
  -d "enabled_events[]=refund.failed" \
  -d "enabled_events[]=charge.dispute.created" \
  -d "enabled_events[]=charge.dispute.closed" \
  -d description="Inexxio dev" | python3 -m json.tool
```

Dieser einmalige Aufruf braucht einen Schlüssel mit «Webhook Endpoints: Write» (den Secret Key im Dashboard) –
**nicht** den eingeschränkten des Dienstes, der dieses Recht bewusst nicht hat.

Die Antwort nennt, was geschah: `booked` (gebucht) · `known` (schon gebucht) · `unpaid` (abgeschlossen,
nicht bezahlt) · `pending` (Erstattung noch nicht durch) · `unknown` (passt zu keiner Rechnung bzw. zu keiner
gebuchten Zahlung – Meldung `error`, nichts gebucht) · `reported` (Anfechtung gemeldet).

> **Erstatten (E5 Runde 2, E2 – ersetzt den E5a-Entscheid «nur im Dashboard»):** an einer Kartenzahlung im
> Abschnitt «Geld» steht **«Mit Karte erstatten»** (Recht `money.payment`, nur bei «überzahlt»). Betrag brutto,
> Teilbetrag erlaubt, höchstens was sich zurückzahlen lässt und online kam (`online_left`, `refundable`) –
> **je Zahlung: bezahlt − ihre gebuchten Online-Rückzahlungen − ihre ausgelösten, noch nicht gebuchten**
> (`payments.card_left`, vorbelegt als `card_refund_left`). Der Server schreibt **zuerst** `money.refund_requested`
> (Schlüssel, Zahlung, Betrag) in einer eigenen, sofort gespeicherten Sitzung – so zählt eine Erstattung auch,
> wenn die Anfrage danach scheitert –, ruft dann `POST /v1/refunds` (`payment_intent` der Zahlung, `amount` in der
> kleinsten Einheit, Idempotency-Key `inexxio-refund-<Schlüssel>`, der Schlüssel auch in `metadata.key` –
> derselbe Dialog erstattet nie zweimal) und schreibt `money.refund_sent` (`re_…`) bzw. bei einem Fehler
> `money.refund_failed`; ein Fehler des Dienstes ist ein deutscher Satz am Betrag (auch `idempotency_error`),
> ein verbrauchter Schlüssel wird abgewiesen (`key`) – die Oberfläche zieht einen neuen. Fehlt `sent`, verknüpft
> der Webhook die Erstattung über `metadata.key`. Antwortet der Dienst nicht, bleibt sie ausgelöst; derselbe Dialog fragt mit demselben Schlüssel noch einmal, ein neuer sieht zuerst mit `Refund.list` nach. Im Probelauf der KI geht nichts hinaus, auch kein Ereignis. An der Zahlung steht dann «Erstattung ausgelöst, wird gebucht».
> **Gebucht wird nur durch `charge.refunded` bzw. `charge.refund.updated`** – dieselbe Quelle wie für eine
> Erstattung, die jemand im Dashboard auslöst (das geht weiterhin). Ein Endpoint, der diese zwei Ereignisse nicht
> hört, lässt die Rechnung «überzahlt» und die Erstattung «ausgelöst» stehen. Jedes andere
Ereignis wird mit `200 {"status":"ignored"}` quittiert. Ein Fehlercode darauf
brächte Stripe nur dazu, es endlos erneut zuzustellen.
**Eine Ausnahme:** unser Geld, das sich (noch) nicht buchen liess (`unbooked`, z. B. die Erstattung vor ihrer Zahlung),
antwortet `500` – Stripe stellt dieselbe Meldung später noch einmal zu.

> **Ohne Webhook-Geheimnis kein Bezahlknopf** (`payment_service_ready()`). Der Endpoint selbst muss trotzdem stehen: die
> Rückkehr bucht nur mit, wenn der Kunde auf die Seite zurückkommt. Wer den Browser nach der Zahlung schliesst, dessen
> Zahlung bucht allein der Webhook. Erstattungen bucht immer nur er.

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
printf '%s' 'rk_test_DEIN_KEY' | gcloud secrets create STRIPE_SECRET_KEY \
  --project=inexxio-dev --replication-policy=automatic --data-file=-

printf '%s' 'whsec_DEIN_SECRET' | gcloud secrets create STRIPE_WEBHOOK_SECRET \
  --project=inexxio-dev --replication-policy=automatic --data-file=-
```

Existieren sie schon, eine neue Version anhängen:

```bash
printf '%s' 'rk_test_…' | gcloud secrets versions add STRIPE_SECRET_KEY --project=inexxio-dev --data-file=-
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
jedes Zahlenden. **Für die Produktion** kommt er aus dem Secret Manager (`deploy-prod.yml`: Eingabe leer →
`deploy.yml` nennt `STRIPE_PUBLISHABLE_KEY` als optionales Secret): dort muss der Inhaber
`STRIPE_PUBLISHABLE_KEY` (`pk_live_…`) in `inexxio-prod` anlegen, wie die zwei Geheimnisse in §4.

**Das Zahlfeld braucht keinen neuen Schlüssel**: der Browser bekommt den öffentlichen Schlüssel mit der
Antwort von `…/pay` (`publishable_key`) – keine eigene Route, keine Variable im Frontend-Build.

**Ohne diese Zeile ist der Dienst schlicht nicht eingerichtet** — kein Fehler, kein Stub,
kein 503: `payment_service_ready()` ist `False`, und der Knopf «Mit Karte bezahlen» erscheint
nicht (`stripe_pay.offer` gibt `None`).

## 6. Testen (Sandbox)

1. Einen Auftrag mit Positionen anlegen und die Rechnung **per Mail** stellen (`order-money`, «Rechnung
   stellen»); die Mail trägt den Link auf `/dokument`.
2. Den Link öffnen: über dem Papier steht der Knopf **«Mit Karte bezahlen»** mit dem Betrag.
3. Klicken → das Zahlblatt erscheint **über der Rechnung** (die Adresse bleibt `/dokument?t=…`): Testkarte
   `4242 4242 4242 4242`, beliebiges künftiges Datum, beliebige CVC. Die E-Mail steht schon da, wenn die
   Partei eine hat. Für 3-D Secure `4000 0027 6000 3184`.
4. Nach dem Bezahlen schliesst sich das Blatt, und an der Stelle des Knopfs steht grün «Danke – die Zahlung ist eingegangen und
   wird verbucht.», ohne Neuladen. Nach TWINT kommt man auf `/dokument?…&bezahlt=…&sitzung=cs_test_…` zurück und sieht dasselbe.
5. Am Auftrag steht die Zahlung `online` mit der `pi_…`-Referenz, genau einmal – gebucht vom Webhook oder von der Rückkehr.
   Ob der Webhook ankommt, zeigt das Dashboard unter Webhooks (§3): `booked` oder `known`.
6. Gegenprobe: das Zahlblatt öffnen und schliessen (Handy: nach unten ziehen, Griff oder daneben tippen; Computer: ✕, Esc oder daneben) – nichts gebucht, der Knopf steht wieder da. Ein Zahlfeld gilt 30 Minuten;
   ein neues schliesst das vorige derselben Rechnung.
7. Mit `?lang=fr` geöffnet spricht das Zahlfeld Französisch, und die Rückkehr bleibt französisch.

## Was es bewusst NICHT gibt

| | warum |
|---|---|
| Ein Zahllink / gehostete Kasse | Der Kunde stand auf einer fremden Seite mit fremdem Namen (bis E3 die gehostete Bezahlseite; seit 20.12.2026 eingebettet). Die Seite ist unsere; nur das Zahlfeld gehört dem Dienst — und genau deshalb berührt keine Kartennummer unseren Server. |
| Ein Kunden-Datensatz beim Dienst (`Customer`) | Zwei Stammdaten für dieselbe Person, und die zweite ausserhalb des ERP. Die Angaben reisen je Zahlung mit. |
| Eine Quittungs-Mail des Dienstes | Fremdes Briefpapier für einen Vorgang, der bei uns steht – im Dashboard ausgeschaltet (§2); die Bestätigung schreibt das ERP. Der Nachweis ist die Zeile am Beleg. |
| Eine eigene Liste von Zahlungsarten | Was angeboten wird, entscheidet das Konto (dynamische Zahlarten der Checkout Session, kein `payment_method_types`). Eine zweite Liste sähe beim nächsten Freischalten nichts. |
| Ein `manual`-Provider | Er simulierte einen Zahlungsdienstleister samt eigener Bezahlseite. Eine Überweisung braucht keine Simulation — sie braucht ein Feld. |
| Ein Provider-Rahmen mit zwei Implementierungen | Eine Abstraktion über einer Zeile. |
| Stripe Tax | Es berechnete eine Zahl, die wir nicht kennen. |
| Customer Portal / Subscriptions | Wiederkehrende Aufträge sind im ERP eine **Wiederholung des Auftrags** (E15, `services/loops`), kein Abo-Objekt beim Zahlungsdienst. |
| `stripe_customer_id` & Co. | Die Id steht in `money_events.reference` — in derselben Spalte, in der bei einer Überweisung der Zahlungszweck steht. Ein Feld, zwei Wege. |
| Ein zweiter Weg für die **Buchung** einer Erstattung | Ausgelöst wird eine Erstattung im ERP («Mit Karte erstatten») oder im Dashboard; **gebucht** wird sie nur vom Webhook (`charge.refunded` · `charge.refund.updated`) – eine Quelle. Die Route bucht nichts. |
| Eine Überweisung beim Dienst | Für **CHF** bietet er gar keine an, und wo er sie anbietet, kostet sie Gebühren für Geld, das sonst gratis ankommt. Genau deshalb überweist man — die **QR-Rechnung** (`services/qrbill`) ist eine Auskunft, keine Buchung. |

## Direktkauf auf der Website

Dieselbe Bezahlseite, derselbe Endpunkt: eine Session mit `metadata.web_order` wird zuerst zum Auftrag und dann gebucht
(`services/web_orders.paid`). Antwort `booked` erst, wenn beides gespeichert ist; sonst stellt der Dienst noch einmal zu, und der
Takt fragt alle 5 Minuten selbst nach. Name, Adresse und Firma tippt der Kunde beim Dienst ein. Eingeschaltet wird im ERP am
Betreiber («Website» → «Direkt bestellen»), nicht hier.

## Go-Live

Für die Produktion dieselben Schritte im Live-Modus und mit `inexxio-prod`; die
Endpoint-URL zeigt dann auf das Prod-Backend. **Zuerst in der Sandbox durchspielen** —
ein falsch gesetzter Webhook fällt sonst erst auf, wenn Geld fliesst.
