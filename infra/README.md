# Infrastruktur – Ist-Stand

> Was hier steht, ist **so eingerichtet**. Massgeblich sind die Workflows
> (`.github/workflows/deploy.yml`, aufgerufen von `deploy-dev.yml` und `deploy-prod.yml` mit
> den Werten ihrer Umgebung) – sie setzen bei jedem Deploy alles, was ein Dienst braucht;
> diese Seite erklärt es nur. Eingerichtet wird einmal von Hand (unten; der Takt mit
> `infra/setup-takt.sh`), und jeder Deploy prüft danach, ob es trägt.

## Zwei Umgebungen

| Umgebung | Branch    | GCP-/Firebase-Projekt | Adresse                       | Freigabe |
|----------|-----------|-----------------------|-------------------------------|----------|
| dev      | `develop` | `inexxio-dev`         | https://inexxio-dev.web.app   | Push     |
| prod     | `main`    | `inexxio-prod`        | https://inexxio-prod.web.app  | Start von Hand (Actions → «Deploy → Production» → `main`) |

Je Umgebung, alles in **europe-west6 (Zürich)**:

- **Frontend + Website**: Firebase Hosting, statischer Export (`firebase.json`). `/api/**`
  geht per Rewrite an den Backend-Dienst; **Firebase Hosting bricht jede Anfrage nach 60 s ab**.
- **Backend**: Cloud Run `inexxio-backend-<env>`, Dienstkonto `cloudrun-backend@<projekt>`.
  `start.sh` fährt bei jedem Start `alembic upgrade head`, dann uvicorn.
- **Datenbank**: Cloud SQL PostgreSQL (`inexxio-dev-db`, Datenbank `inexxio_dev`, Benutzer
  `backend`), angebunden über den Unix-Socket (`--add-cloudsql-instances`).
- **Dateien**: Bucket `<projekt>-files` (privat, `FILES_BUCKET`, `docs/dokumente.md`; Soft
  Delete bleibt dort – für Dokumente).
- **Secrets**: Secret Manager, als Umgebungsvariablen eingebunden. Pflicht: `DATABASE_URL`;
  dev ausserdem `FIREBASE_PROJECT_ID` (prod setzt es als Wert). Optional – auf beiden Seiten
  dieselbe Liste, eingebunden nur, wenn es sie gibt: `GOOGLE_CLIENT_ID`/`_SECRET` (Gmail),
  `ANTHROPIC_API_KEY` (KI), `GOOGLE_MAPS_API_KEY` (Adress-Suche), `LINK_SECRET` (signierte
  Links; ohne es lassen sich Claude und Postfächer nicht verbinden), `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `ONSHAPE_ACCESS_KEY`/`ONSHAPE_SECRET_KEY`
  (Onshape, API-Schlüssel des Unternehmenskontos); `STRIPE_PUBLISHABLE_KEY` auf prod als
  Secret, auf dev als Wert im Workflow (kein Geheimnis). Ein Name bleibt bei seiner Form:
  Cloud Run weist es ab, wenn eine Variable von «Secret» auf «Wert» wechselt. Welche es
  gibt, liest der Deploy aus **einer** Liste (`gcloud secrets list`); dafür braucht das
  Deploy-Konto die Rolle `roles/secretmanager.viewer` (nur Namen, keine Werte). Fehlt ein
  Pflicht-Secret oder ist die Liste nicht lesbar, wird der Deploy rot.
- **Bilder des Backends**: Artifact Registry `europe-west6-docker.pkg.dev/<projekt>/<repo>`.

## Diese Adresse steht auf Metall
`https://id.inexxio.com/<neun Ziffern>/<sechs Zeichen>` ist auf Schilder graviert, die zwanzig Jahre und länger halten (U113). `id.` ist eine
zusätzliche Domain auf der Hosting-Site `inexxio-prod`; bei Infomaniak zeigt sie als CNAME auf `inexxio-prod.web.app`. Darum:
- **Domain und DNS bleiben bei der GmbH**, auch wenn jemand anderes die Website baut. Läuft `inexxio.com` ab, führen alle Schilder ins Leere.
- **Zieht die Website um, bleibt `id.` stehen** oder zeigt per DNS auf eine Weiterleitung zur neuen Geräteseite. Heute springt die Seite von `id.` auf
  `inexxio.com/geraet/…` (`website/src/scripts/device.ts`): bleibt `id.` allein zurück, muss dieser Sprung weg.
- **Nie die Domain in Firebase lösen, solange der DNS-Eintrag steht**: sonst kann ein Fremder sie übernehmen.
- `inexxio.com/<neun Ziffern>/…` gilt ebenso (Etiketten aus der Zeit davor); der Deploy prüft beide.

## Der Ablauf

1. **Das Gate** (`quality.yml`) – auch auf jedem Push eines Feature-Branches: Frontend (Typen, Lint, Tests, Build), Backend (ruff, generierte
   Dateien), Backend-Tests in vier Teilen (pytest gegen PostgreSQL, das Schema bauen die Migrationen) und Website (Tests, Astro,
   Abdrucke, Build) laufen parallel. Aus dem Deploy aufgerufen baut es nicht selbst.
   **Nicht zweimal dasselbe**: bestand genau dieser Inhalt (Baum-Hash von Git) die Prüfungen in den letzten 24 Stunden, lässt der
   Deploy das Gate aus (Job «Schon geprüft?», `scripts/tested-before.sh`, nennt den Lauf). Im Zweifel wird geprüft. Wer es
   erzwingen will, schiebt eine Änderung oder wartet 24 Stunden.
2. Prod: **Start von Hand** auf `main`; ein anderer Branch wird abgewiesen. Der Merge allein rollt nichts aus.
3. **Build** (`deploy.yml`): Website und Frontend mit den Werten der Umgebung, zusammengeführt
   zur Hosting-Ausgabe (Artefakt); dev mit `X-Robots-Tag: noindex`, prod mit dem
   `/api/**`-Rewrite auf den Prod-Dienst. Scheitert er, ist nichts ausgerollt.
4. **Backend**: Bild bauen (die GeoIP-Tabelle je Monat aus dem Cache), Cloud Run, danach
   **steht die Datenbank auf dem Stand des Codes?** (`scripts/check-schema.sh` liest
   `/health` → `schema`, `revision`, `head`). Sonst rot.
   **Ein Deploy hält das laufende ERP nicht an**: Migration und Start warten auf eine gesperrte Tabelle je Versuch nur eine
   halbe Sekunde (`core/locks.BRIEF`) und versuchen es rund eine Minute lang wieder. Wird sie nicht frei, ist der Deploy rot
   und die bisherige Revision läuft weiter: später noch einmal starten.
   Dafür braucht es PostgreSQL ab 14 (`CREATE OR REPLACE TRIGGER`).
5. **Hosting**: genau die Ausgabe aus 3 nach Firebase Hosting.
6. **Takt** (neben dem Hosting, nach dem Backend): der Cloud-Scheduler-Job `inexxio-tick`
   angelegt oder nachgeführt (siehe «Der Takt»). Scheitert er, geht das Hosting trotzdem
   hinaus, und der Lauf ist rot mit dem einmaligen Befehl.

Der Dienst ist auf beiden Seiten öffentlich aufrufbar (`--allow-unauthenticated`): Firebase
Hosting leitet `/api/**` nur an einen öffentlichen Dienst weiter; wer etwas darf, prüft das
Backend bei jeder Anfrage selbst.

## Einmal von Hand (je Umgebung)

```bash
P=inexxio-dev   # bzw. inexxio-prod
# Datei-Ablage
gcloud storage buckets create gs://$P-files --project $P --location europe-west6 \
  --uniform-bucket-level-access --public-access-prevention
gcloud storage buckets add-iam-policy-binding gs://$P-files \
  --member serviceAccount:cloudrun-backend@$P.iam.gserviceaccount.com --role roles/storage.objectAdmin
# ein optionales Secret (z. B. der KI-Schlüssel) – der nächste Deploy bindet es ein
printf '%s' 'WERT' | gcloud secrets create ANTHROPIC_API_KEY --data-file=- --project $P
```

## Betrieb absichern (einmal, in Cloud Shell)

Jeder Block steht für sich; `P` ist das Projekt.

```bash
# 1 · Budget-Alarm (Mail bei 50 / 90 / 100 % des Monatsbudgets) – das Konto zuerst nachsehen
gcloud billing accounts list
gcloud billing budgets create --billing-account=KONTO-ID --display-name="Inexxio" \
  --budget-amount=100 --threshold-rule=percent=0.5 --threshold-rule=percent=0.9 \
  --threshold-rule=percent=1.0

# 2 · Erreichbarkeit: /health des Backends jede 5 Minuten (503 auch, wenn die Datenbank
#     nicht auf dem Stand des Codes ist). /health liegt am Dienst selbst, nicht hinter /api.
P=inexxio-dev
HOST=$(gcloud run services describe inexxio-backend-dev --region europe-west6 --project $P \
  --format='value(status.url)' | sed 's#https://##')
gcloud monitoring uptime create inexxio-health --project $P \
  --resource-type=uptime-url --resource-labels=host=$HOST,project_id=$P \
  --path=/health --protocol=https --period=5
#   Mail bei Ausfall: Console → Monitoring → Uptime checks → «inexxio-health» →
#   «Create alert» → Benachrichtigung per E-Mail.

# 2b · Die Adresse vom Schild (nur Prod, vor dem ersten Metallschild): meldet auch einen Umbau der Website, der sie vergisst.
#      Danach dieselbe Mail bei Ausfall einrichten wie bei 2.
gcloud monitoring uptime create inexxio-schild --project inexxio-prod \
  --resource-type=uptime-url --resource-labels=host=id.inexxio.com,project_id=inexxio-prod \
  --path=/100000825/K7M2Q9 --protocol=https --period=15 \
  --matcher-type=contains-string --matcher-content=data-device-page

# 3 · Prod: tägliche Sicherung + Wiederherstellung auf die Minute (vor dem Go-live)
gcloud sql instances patch inexxio-prod-db --project inexxio-prod \
  --backup-start-time=01:00 --enable-point-in-time-recovery --retained-backups-count=14

# 4 · Alte Backend-Bilder aufräumen: die 10 jüngsten bleiben, der Rest geht nach 30 Tagen
cat > /tmp/policy.json <<'JSON'
[{"name":"keep-recent","action":{"type":"Keep"},"mostRecentVersions":{"keepCount":10}},
 {"name":"delete-old","action":{"type":"Delete"},"condition":{"olderThan":"30d"}}]
JSON
gcloud artifacts repositories set-cleanup-policies $P --project $P \
  --location europe-west6 --policy=/tmp/policy.json

# 5 · Neues Datenbank-Passwort (dev) – setzt es, schreibt es ins Secret, startet neu
NEW=$(openssl rand -hex 24)
gcloud sql users set-password backend --instance inexxio-dev-db --project inexxio-dev --password "$NEW"
gcloud secrets versions access latest --secret DATABASE_URL --project inexxio-dev \
  | sed -E "s#(://backend:)[^@]*@#\1$NEW@#" | tr -d '\n' \
  | gcloud secrets versions add DATABASE_URL --data-file=- --project inexxio-dev
gcloud run services update inexxio-backend-dev --region europe-west6 --project inexxio-dev \
  --update-labels=rotated=$(date +%s)
```

### Nach einer Wiederherstellung (von Hand, bevor wieder jemand arbeitet)

Eine wiederhergestellte Datenbank kennt nicht, was nach ihrem Stand geschah. Kunden, Stripe und die Bank kennen es. Darum möglichst auf
die Minute vor dem Schaden zurück, nicht auf die Sicherung der Nacht. Dann, in dieser Reihenfolge:

1. **Die Zeit dazwischen feststellen** (Stand der Datenbank bis jetzt) und niemanden Papiere stellen lassen, bis Punkt 2 erledigt ist.
2. **Nummern nicht zweimal vergeben.** Die Objektnummern laufen ab dem alten Stand weiter. Eine Rechnung, die in der Zwischenzeit
   hinausging, trüge sonst dieselbe Nummer wie ein neues Ding. Die höchste Nummer suchen, die schon aussen ist (Ordner «Gesendet» der
   Postfächer), und den Zähler darüber setzen: `SELECT setval('object_id_seq', <höchste Nummer aussen + 100>)`. Lücken sind erlaubt, eine doppelte Nummer nicht.
3. **Papiere der Zwischenzeit nacherfassen.** Eine Rechnung, die beim Kunden liegt, im ERP aber fehlt: neu stellen (sie bekommt eine neue
   Nummer), dem Kunden sagen, dass sie die alte ersetzt, und die alte Mail als Dokument an den Auftrag legen.
4. **Kartenzahlungen nachholen.** Was der Kunde längst bezahlt hat, bucht nur noch die Meldung von Stripe. Im Stripe-Dashboard unter Entwickler, Webhooks, die
   Ereignisse der Zwischenzeit (`checkout.session.completed`, `charge.refunded`) erneut senden; schon Gebuchtes bucht das ERP nicht doppelt.
5. **Bankdateien neu einlesen.** Alle Auszüge ab dem Stand der Datenbank noch einmal: was schon da ist, wird erkannt.
6. **Prüfen.** An der Gesellschaft unter «Bank» und «Bücher»: Kontostand gleich Auszug, kein Hinweis auf eine Prüfsumme. Fehlt eine Datei im
   Speicher, meldet sie der Takt (nächster Abschnitt). Was die Zeiterfassung und der Lohn in der Zwischenzeit hatten, tragen die Personen nach.

### Belege schützen (einmal je Umgebung – noch nicht ausgeführt)

Belege müssen zehn Jahre unverändert da sein. Der Takt vergleicht darum jede Datei **einmal im Monat** mit ihrer
Prüfsumme (Aufgabe `files`, `backend/app/services/file_check.py`); eine veränderte oder fehlende Datei kommt als
Meldung ERROR per Mail (`infra/setup-meldungen.sh`). Damit man sie dann auch **zurückholen** kann, behält der
Speicher frühere Versionen – das schaltet nur ein Mensch ein, in Cloud Shell:

```bash
P=inexxio-dev   # bzw. inexxio-prod
gcloud storage buckets update gs://$P-files --versioning
gcloud storage buckets describe gs://$P-files --format='value(versioning_enabled)'   # True
```

**Zurückholen**: Die Meldung nennt die Nummer des Dokuments. Der Link seiner Datei endet mit ihrem Namen im
Speicher (`/api/v1/attachments/<Name>`).

```bash
gcloud storage ls --all-versions gs://$P-files/<Name>                       # jede Version mit #<Generation>
gcloud storage cp gs://$P-files/<Name>#<Generation> gs://$P-files/<Name>    # die gute wieder als aktuelle
```

Folgen: Auch eine im ERP gelöschte Datei bleibt als frühere Version liegen, bis sie jemand dort entfernt (nötig,
wenn Personendaten wirklich weg sein müssen). Eine Sperre gegen das Löschen im Speicher selbst (Retention Policy)
ist nicht eingerichtet: sie würde auch Entwürfe zehn Jahre festhalten.

## Gmail meldet neue Mails selbst (Push)

**Gmail meldet jede neue Mail eines verbundenen Postfachs an Pub/Sub** (Thema `inexxio-mail`),
Pub/Sub ruft sofort `POST /api/v1/mail/push` am Cloud-Run-Dienst – angemeldet wie der Takt
(Dienstkonto `inexxio-tick@`, Zielgruppe `inexxio-tick-<env>`, `backend/app/core/oidc.py`). Das
Backend holt dann genau dieses Postfach ab (`mailbox.push`). Die Anmeldung bei Gmail
(`users.watch`, höchstens 7 Tage) erneuert der Takt, bevor sie abläuft (`mailbox.watch`); ein
gemeldetes Postfach holt der offene Browser nicht mehr bei Gmail ab, er fragt nur, ob etwas Neues
da ist. **Ohne Push** (Skript nicht gelaufen, Thema fehlt) holt der Takt alle 5 Minuten ab – die
Anmeldung scheitert dann mit einer Warnung im Betriebslog. Der Deploy setzt `GMAIL_TOPIC`.
**Einmal je Projekt**, in Cloud Shell, nach `setup-takt.sh` (idempotent):

```bash
bash infra/setup-gmail-push.sh inexxio-dev
```

Kosten ≈ 0 (Pub/Sub bis 10 GB im Monat frei; eine Meldung sind wenige hundert Bytes).

## Der Takt

**Cloud Scheduler ruft alle 5 Minuten, Tag und Nacht, `POST /api/v1/internal/tick`** am
Cloud-Run-Dienst (Job `inexxio-tick`, europe-west6, Zeitzone Europe/Zurich). Was er tut, steht an
einer Stelle, `backend/app/services/tick.py` (`TASKS`): **das Siegel des Logs** (jeder
abgeschlossene Tag), **die Prüfsummen der Dateien** (jede einmal im Monat) und **Mails holen und senden** (`mailbox.sync_all` – dasselbe, was das offene
ERP alle 30 s tut; ohne Takt ginge eine geplante Mail erst hinaus, wenn jemand das ERP öffnet).
Jede Aufgabe läuft in eigener Sitzung, einzeln gesperrt (Advisory-Lock: läuft sie anderswo,
wird sie übersprungen), mit Zeitgrenze (nach 20 s beginnt nichts Neues, Cloud Run bricht nach
60 s ab); eine gescheiterte hält die übrigen nicht auf, die Antwort ist dann 500. Was eine
Aufgabe getan hat, steht im Log (`tick.seal`, `tick.mail` mit Zahlen) – bei Leerlauf nichts.

**Anmeldung ohne Geheimnis**: Cloud Scheduler holt bei jedem Aufruf ein von Google signiertes
ID-Token (OIDC) des Dienstkontos `inexxio-tick@<projekt>.iam.gserviceaccount.com`, Zielgruppe
`inexxio-tick-<env>`. Das Backend prüft Signatur, Ablauf, Zielgruppe und Konto
(`backend/app/core/oidc.py`; beide Werte setzt der Deploy als `TICK_SERVICE_ACCOUNT` und
`TICK_AUDIENCE`). Ohne sie antwortet der Takt 503, mit falschem Token 401/403. Das Dienstkonto
hat keine Rolle im Projekt, nur `roles/run.invoker` auf dem Dienst.

**Eingerichtet im Deploy** (`deploy.yml`, Job «Takt»): Adresse des Dienstes lesen, Job anlegen
oder nachführen (alle 5 Minuten, Versuch höchstens 60 s, ein Wiederholversuch nach 30–60 s).
**Einmal je Projekt vorher**, in Cloud Shell (idempotent, ein zweiter Lauf schadet nicht):

```bash
bash infra/setup-takt.sh inexxio-dev github-actions@inexxio-dev.iam.gserviceaccount.com ALARM-EMAIL
bash infra/setup-takt.sh inexxio-prod <Deploy-Konto aus WIF_SA_PROD> ALARM-EMAIL
```

Es schaltet Cloud Scheduler ein, legt `inexxio-tick@` an (mit `run.invoker` auf dem Dienst), gibt dem
Deploy-Konto `roles/cloudscheduler.admin` und `roles/iam.serviceAccountUser` auf `inexxio-tick@` und
richtet den **Alarm** ein: die log-basierte Kennzahl `inexxio-tick-failed` zählt gescheiterte
Aufrufe (`AttemptFinished` mit Schweregrad ERROR), ab **3 in 30 Minuten** schickt Cloud
Monitoring eine Mail an ALARM-EMAIL (Richtlinie «Inexxio – der Takt scheitert»).

**Nachsehen**:

```bash
gcloud scheduler jobs describe inexxio-tick --location europe-west6 --project inexxio-dev
gcloud scheduler jobs run inexxio-tick --location europe-west6 --project inexxio-dev   # sofort
gcloud logging read 'resource.type="cloud_scheduler_job" AND resource.labels.job_id="inexxio-tick"' \
  --project inexxio-dev --limit 10 --format='table(timestamp,severity,jsonPayload.status,httpRequest.status)'
gcloud run services logs read inexxio-backend-dev --region europe-west6 --project inexxio-dev | grep TICK
```

**Gegenprobe des Alarms**: die Zielgruppe am Job kurz verfälschen (`gcloud scheduler jobs update
http inexxio-tick --location europe-west6 --project P --oidc-service-account-email
inexxio-tick@P.iam.gserviceaccount.com --oidc-token-audience falsch`) → jeder Aufruf 401 (mit dem
Wiederholversuch zwei je Lauf) → nach 5–10 Minuten kommt die Mail. Danach stellt der nächste Deploy den Job wieder richtig (oder
derselbe Befehl mit `inexxio-tick-<env>`). Ein **pausierter** Job scheitert nicht – er löst
keinen Alarm aus.

**Kosten ≈ 0**: Cloud Scheduler hat drei Jobs je Rechnungskonto frei (dev + prod = zwei);
Cloud Run rechnet nur während der Anfrage (288 Aufrufe am Tag à 1–2 s liegen im
Gratis-Kontingent), die Kennzahl und der Alarm kosten nichts.

## Das Lernen der KI (Vertex AI)

Die KI bekommt vor jedem Vorschlag die ähnlichsten früheren Fälle mit (Projektakte «Die lernende
Firma» §4.3). «Ähnlich» rechnen **Bedeutungs-Zahlen** von Vertex AI (`gemini-embedding-001`,
768 Zahlen, Region `europe-west3` Frankfurt – Eingaben nicht zum Training); gesucht wird mit
**pgvector** in der eigenen Datenbank (Migration 170, Tabelle `ai_memory`). Der Deploy setzt
`VERTEX_PROJECT` auf das Projekt; angemeldet ist das Backend über sein eigenes Konto
(`cloudrun-backend@`), ohne Schlüssel.

Einmal je Projekt in Cloud Shell:

```bash
bash infra/setup-vertex.sh inexxio-dev
```

Es schaltet Vertex AI ein und gibt `cloudrun-backend@` die Rolle `roles/aiplatform.user`. Ohne
das geht alles – nur die ähnlichen Fälle fehlen; nach einer Abweisung fragt das Backend eine
Stunde lang nicht mehr (kein Fehlversuch je Takt im Log). Kosten: Rappen im Monat.

## Diktieren

Einrichtung wie oben (`infra/setup-vertex.sh`), sonst nichts: der Ton geht durch das Backend an Vertex AI im EU-Verbund
(`VERTEX_VOICE_REGION`, `eu`) und wird nirgends gespeichert. Die Leitung ist ein WebSocket direkt am Cloud-Run-Dienst: darum
`--timeout 900s` (sie zählt als eine Anfrage) und `wss://` des eigenen Dienstes in der CSP (setzt der Deploy). Kosten: gut ein halber
Rappen je Minute, unter dem Tagesdeckel. Die früheren Buckets `<projekt>-recordings` liest niemand mehr – sie sind leer und können
von Hand weg.

## Anmeldung der Deploys ohne Schlüssel (Workload Identity)

GitHub meldet sich bei Google mit einem kurzlebigen Token an, das nur für dieses Repository
gilt – kein JSON-Schlüssel, der irgendwo liegt. Prod und dev sind so eingerichtet (dev: Oktober 2026); für ein neues Projekt einmal
(idempotent, ein zweiter Lauf schadet nicht):

```bash
P=inexxio-dev; REPO=clemensfritsche-sys/Inexxio; SA=github-actions@$P.iam.gserviceaccount.com
gcloud iam service-accounts describe $SA --project $P --format='value(email)' \
  || gcloud iam service-accounts list --project $P
NUM=$(gcloud projects describe $P --format='value(projectNumber)')
gcloud services enable iamcredentials.googleapis.com sts.googleapis.com --project $P
gcloud iam workload-identity-pools create github --project $P --location global \
  --display-name GitHub 2>/dev/null || true
gcloud iam workload-identity-pools providers create-oidc github --project $P --location global \
  --workload-identity-pool github --display-name GitHub \
  --issuer-uri https://token.actions.githubusercontent.com \
  --attribute-mapping 'google.subject=assertion.sub,attribute.repository=assertion.repository' \
  --attribute-condition "assertion.repository=='$REPO'" 2>/dev/null || true
gcloud iam service-accounts add-iam-policy-binding $SA --project $P \
  --role roles/iam.workloadIdentityUser \
  --member "principalSet://iam.googleapis.com/projects/$NUM/locations/global/workloadIdentityPools/github/attribute.repository/$REPO" \
  --format='value(etag)'
# Der Deploy liest die Namen der Secrets (nicht ihre Werte)
gcloud projects add-iam-policy-binding $P --member serviceAccount:$SA \
  --role roles/secretmanager.viewer --condition=None --format='value(etag)'
echo "PROVIDER=projects/$NUM/locations/global/workloadIdentityPools/github/providers/github"
```

Dev nennt Provider und Konto offen (`deploy-dev.yml`, Eingaben an `deploy.yml`), prod
liest sie aus den Repository-Secrets `WIF_PROVIDER_PROD`/`WIF_SA_PROD` – beides ist kein
Geheimnis; gelten lässt Google es nur für Anfragen aus genau diesem Repository. Danach den
alten Schlüssel löschen (`gcloud iam service-accounts keys list --iam-account $SA
--managed-by=user`, dann `… keys delete <ID> --iam-account $SA`) und in GitHub das Secret
`GCP_SA_KEY_DEV` entfernen.

## Werkzeuge

- `scripts/check-schema.sh` – der Schritt nach dem Deploy (oben).
- `infra/setup-takt.sh` – der Takt, einmal je Projekt (oben, «Der Takt»).
- `infra/setup-gmail-push.sh` – Gmail meldet neue Mails selbst, einmal je Projekt nach dem Takt (oben, «Gmail meldet …»).
- `docker-compose.yml` – nur die lokale Datenbank (PostgreSQL 16).
- `scripts/dump-db.sh` – vollständige Sicherung einer Datenbank (Cloud Shell); Vorgabe dev, Produktion nur mit `PROJECT=inexxio-prod` (Instanz und Datenbank folgen aus dem Projekt).
- `scripts/reset-dev-db.sql` – dev leeren, damit sie neu aus den Migrationen entsteht
  (`backend/CLAUDE.md`). Bricht auf jeder anderen Datenbank ab.
- `scripts/copy-prod-to-dev.sh` – **Dev auf den Inhalt der Produktion bringen** (Cloud Shell, wiederholbar). Die Produktion
  wird nur gelesen; Dev wird vorher gesichert und in EINER Transaktion ersetzt (ganz oder gar nicht). Dev behält E-Mail,
  Anmeldung und Passkeys des Personals (erkannt am Namen), seine Postfächer und die Kontakt-E-Mail der Gesellschaft
  (`dev-keep.sql` · `dev-adapt.sql`); alles andere, was nur auf Dev stand, ist weg. Danach Claude (MCP) mit Dev neu verbinden.
  Auf Dev liegen dann echte Personendaten – Zugang wie zur Produktion behandeln.
  ```bash
  D=$(mktemp -d) && git clone -q --branch develop https://github.com/clemensfritsche-sys/inexxio.git "$D" && "$D/scripts/copy-prod-to-dev.sh"
  ```

## Logs und Rollback

```bash
gcloud run services logs read inexxio-backend-dev --region europe-west6 --project inexxio-dev
gcloud run revisions list --service inexxio-backend-dev --region europe-west6 --project inexxio-dev
gcloud run services update-traffic inexxio-backend-dev --to-revisions <REVISION>=100 \
  --region europe-west6 --project inexxio-dev
```
Das Frontend kehrt mit einem Revert auf dem Branch zurück. Rollback-Punkte stehen als
Commit-Hash in `docs/history/`.

**Zurück vor das Log (vor Migration 166) – nur mit Downgrade.** Ab 166 schreibt die Datenbank
jede Änderung selbst ins Log und **weist jede Änderung ohne Handelnden ab**; eine ältere
Revision setzt keinen Handelnden und könnte danach nichts mehr schreiben. Vor dem Umschalten auf
eine Revision vor 166 darum zuerst **mit dem neuen Code** `alembic downgrade 165` fahren (Cloud
SQL Proxy oder ein einmaliger Cloud-Run-Job mit dem neuen Image): das entfernt Sicht,
Funktionen und Trigger des Logs. Nach Migration 167 (die alten Tabellen sind weg) braucht es
`alembic downgrade 165` über beide: 167 legt sie leer an, 166 schreibt die Prozess-Ereignisse
aus dem Log hinein.

**Zurück vor die persönlichen Mails (vor Migration 274) – nur mit Downgrade.** Der ältere Code kennt
`messages.personal` nicht und zeigte jede persönliche Mail allen. Vor dem Umschalten darum zuerst **mit
dem neuen Code** `alembic downgrade 273` fahren (Weg wie oben): die persönlichen Mails verschwinden aus
dem ERP, in Gmail bleiben sie.

## Das Repository privat stellen (einmal, durch den Inhaber)

Erst **nachdem** der Start von Hand auf `main` steht (`deploy-prod.yml` mit `workflow_dispatch`) und einmal so ausgerollt wurde:

1. GitHub → Settings → Billing: Plan «Pro» und ein Zahlungsmittel. Ohne Zahlungsmittel stehen die Läufe still, sobald die
   Gratis-Minuten weg sind, auch der Deploy.
2. Repository → Settings → General → «Danger Zone» → «Change visibility» → privat.
3. Settings → Rules → Rulesets: `main` und `develop` gegen Löschen und gegen Überschreiben (Force-Push) sperren.
4. Einmal auf Dev ausrollen und prüfen. Secrets und die Anmeldung bei Google bleiben (sie hängen am Namen, nicht an der Sichtbarkeit).

Die Pflicht-Freigabe von `production` fällt damit weg: wer schreiben darf, darf dann auch ausrollen.

## Laufende Kosten

> **Die Regel: was nicht auf null skaliert, kostet rund um die Uhr.** Cloud Run tut es
> (ausser mit `--min-instances ≥ 1`), Cloud SQL nie.

Eine ungenutzte Umgebung ist darum nicht gratis, sondern fast so teuer wie eine
benutzte — und genau das ist im Sommer 2026 passiert: `inexxio-prod` wurde am
5. Juni deployt, danach lief die Entwicklung ausschliesslich auf `develop`/dev, und
die Prod-Umgebung rechnete zweieinhalb Monate lang ~108 CHF/Monat ab, ohne dass
jemand sie aufrief. Das waren ~85 % der Gesamtrechnung.

Grössenordnungen in **europe-west6 (Zürich)** — der teuersten EU-Region, ca. 25–35 %
über europe-west1/west4:

| Posten                                   | grob CHF/Monat |
|------------------------------------------|----------------|
| Cloud SQL `db-custom-2-7680` (2 vCPU/7,5 GB) | ~100       |
| Cloud SQL `db-g1-small`                  | ~35            |
| Cloud SQL `db-f1-micro`                  | ~10            |
| Cloud Run, `--min-instances 1`, je Dienst | ~16           |
| Cloud Run, `--min-instances 0`, im Leerlauf | ~0          |
| Artifact Registry                        | ~0,2 (1,8 GB)  |
| Firebase Hosting, Secret Manager, GCS    | ~1–2           |

Heute: beide Backends mit `--min-instances 0` (je bis 2 Instanzen, je 1 CPU, ein Worker;
je 2 GiB – das ERP braucht bis rund 570 MB, Chromium für ein PDF daneben rund 240 MB,
`services/paper_pdf`). Prod geht beim Go-live auf `min_instances: 1` (`deploy-prod.yml`).
Verbindungen: je Worker bis 5 + 5 (`app/core/database.py`), also höchstens
Instanzen × 10 = 20 – passt ab `db-f1-micro` (25); mehr Instanzen erst ab `db-g1-small` (50).

Daraus die drei Regeln:

1. **Eine Umgebung, die nicht gebraucht wird, wird gestoppt oder gelöscht** — nicht
   «stehen gelassen, kostet ja nichts». Eine gestoppte Cloud-SQL-Instanz
   (`--activation-policy=NEVER`) spart rund 95 %; nur der Speicher läuft weiter.
2. **Klein starten.** Eine Tier-Änderung ist ein Befehl und ein Neustart; zu gross
   zu starten ist ein Dauerauftrag, der niemandem auffällt.
3. **Ein Budget-Alarm ist die einzige Instanz, die es merkt** (siehe «Betrieb absichern»).
