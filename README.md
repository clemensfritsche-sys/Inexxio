# INEXXIO GmbH – Enterprise Central System

Zentrales Unternehmenssystem für ein produzierendes Schweizer KMU (GmbH, Maschinenbau):
öffentliche Website + ERP mit Aufträgen, Geld, Lohn und Buchhaltung. Was heute wirklich steht, sagt
`docs/stand/ueberblick.md`.

## Technologie-Stack
| Bereich | Technologie |
|---------|------------|
| Frontend | Next.js 16 / React 19 (statischer Export), TypeScript strict, Tailwind CSS |
| Website | Astro 7 (`website/`, reines HTML) – dieselbe Hosting-Site |
| Backend | FastAPI (Python 3.12), SQLAlchemy 2.1, Pydantic v2, Alembic |
| Datenbank | PostgreSQL 16 |
| Auth | Firebase Authentication (Magic Link, Google SSO, Passkeys/WebAuthn) |
| Infra | Google Cloud Run (Backend) + Firebase Hosting (Frontend) |

## Lokale Entwicklung

### Voraussetzungen
- Node.js 22 (die Website verlangt ≥ 22.12)
- Python 3.12
- PostgreSQL 16 mit pgvector (ohne bricht Migration 170 ab) – am einfachsten über `docker compose`

### Setup
Jeder Schritt beginnt im Hauptordner; Backend und Oberfläche laufen je in einem eigenen Terminal.
```bash
# 1. Datenbank «inexxio_local» (postgres/postgres auf Port 5432, pgvector dabei)
docker compose up -d
# ohne Docker: Paket postgresql-16-pgvector installieren, dann: createdb inexxio_local

# 2. Backend
cp .env.example backend/.env                       # gelesen wird backend/.env
cd backend
pip install --require-hashes -r requirements.lock   # dieselben Pakete wie CI und Docker
alembic upgrade head                                # die Migration ist der einzige Weg zum Schema
uvicorn app.main:app --reload --port 8000

# 3. Website bauen (liefert Kopf und Fuss für das ERP; ohne sie sind es Platzhalter)
cd website
npm ci
npm run build

# 4. Oberfläche
cp frontend/.env.local.example frontend/.env.local
cd frontend
npm ci
npm run dev
```

### Anmeldung lokal
**Ohne Firebase kommt niemand ins ERP** – einen Weg daran vorbei gibt es bewusst nicht. Es laufen dann die Website, die
API-Doku (http://localhost:8000/api/docs, nur mit `DEBUG`) und alle Tests (sie setzen die Person selbst ein). Für die Anmeldung
braucht es drei Dinge:
- in `frontend/.env.local` die Web-Konfiguration eines Firebase-Projekts (kein Geheimnis; die von Dev steht in
  `.github/workflows/deploy-dev.yml`), `localhost` dort unter den erlaubten Domains;
- im Backend dasselbe `FIREBASE_PROJECT_ID` und Google-Zugangsdaten (`gcloud auth application-default login`) – ohne sie weist
  es jede Anmeldung mit 401 ab. Für Passkeys muss es der Schlüssel eines Dienstkontos sein (`FIREBASE_SERVICE_ACCOUNT_PATH`);
- `INITIAL_ADMIN_EMAIL` = die eigene Adresse: die erste Anmeldung damit wird Admin.

### Prüfen
```bash
cd backend  && INEXXIO_REQUIRE_DB=1 pytest tests/ -rs   # wie die CI: ohne PostgreSQL ein Fehler
cd backend  && ruff check .
cd frontend && npm run type-check && npm run lint && npm test && npm run build
cd website  && npm test && npx astro check && npm run build
cd backend  && python -m scripts.deadcode   # findet, was niemand mehr liest   (das ganze Gate: .github/workflows/quality.yml)
```

## Dokumentation
| Datei | Inhalt |
|---|---|
| `CLAUDE.md` | Kontext, verbindliche Regeln, je Modul der Weg zum Stand |
| `docs/stand/` | Der Ist-Stand je Modul |
| `PROCESS_CORE.md` | Der Kern: Verweis auf das Zielbild und was davon gebaut ist (E0 bis E15) |
| `SYSTEM_LOGIC.md` | Regeln R1–R84 und Tore T1–T13 mit Stand (Massstab der Tests) |
| `docs/backlog.md` | Was offen ist (benannt, nicht gebaut) |
| `website/WEBSITE_PLAN.md` | Die geltenden Entscheide der Website |
| `docs/konzept/` | Projektakten (Ziel, Entscheide, Bauplan je Vorhaben) |
| `docs/adr/` | Gültige Architekturentscheide, jeder mit Kopfstatus (historische in `docs/history/adr/`) |
| `docs/attic.md` | Was entfernt wurde, wo es liegt, welche Entscheidung darin steckt |
| `docs/history/` | Archiv – beschreibt Zustände, die es nicht mehr gibt |

## Phasenplan
| Phase | Zeitraum | Inhalt |
|-------|----------|--------|
| 1 – Fundament | Mt. 1–5 | Website, ERP Kern, Auth, Admin |
| 2 – Kernprozesse | Mt. 6–10 | Einkauf, Produktion, Verkauf, Stripe |
| 3 – Erweiterungen | Mt. 11–16 | NCR, CAPA, Buchhaltung, HR |
| 4 – KI | Mt. 17–22 | Bestellvorschlag, Semantische Suche |
| 5 – Advanced | Mt. 23+ | Bexio, Onshape, ISO 14001 |

## Deployment
| Branch | Ziel | Auslöser |
|---|---|---|
| `develop` | https://inexxio-dev.web.app | Push (automatisch) |
| `main` | https://inexxio-prod.web.app | **Start von Hand** (Actions → «Deploy → Production» → `main`) |

Backend jeweils Cloud Run (`europe-west6`), Frontend Firebase Hosting.
API-Docs lokal (nur mit `DEBUG`): http://localhost:8000/api/docs
