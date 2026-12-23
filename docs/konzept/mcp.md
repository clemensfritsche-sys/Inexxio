# MCP – das ERP im eigenen Claude (Projektakte)

Stand: 09.11.2026 · gebaut: Lesen und Vorbereiten · entschieden: kein Ausführen über MCP

## Ziel

Jede Mitarbeiterin, jeder Mitarbeiter arbeitet mit dem ERP auch aus dem **eigenen Claude** –
Claude.ai, Desktop, Code, Mobile. Dieselben Rechte, dieselben Regeln, dieselbe Spur im Log wie
ein Klick im ERP. MCP ist der offene Standard, über den Claude Werkzeuge anderer Systeme nutzt;
das ERP wird damit ein «Connector».

## Grundsatz: kein zweiter Weg

- **Die Handlungen** sind die Routen des ERP (`services/handgriff`): was ein Klick kann, kann
  Claude – geprüft durch denselben Code. Es gibt keine Liste, die gepflegt werden müsste.
- **Die Werkzeuge** sind die des «+» (`ai_tools.tools_for` · `ai_tools.erp_tools`): `find`,
  `record`, `history`, `wissen`, `handlungen`, `handlung`, `abrufen`, `vorbereiten`. Ein neues
  Werkzeug dort ist ein neues Werkzeug hier.
- **Wer handelt**: die Person. Claude liest mit **ihren** Rechten und hinter dem Schloss, was sie
  sieht – wie jede KI, die für eine Person arbeitet (EINE Regel, `ai_tools`, Inhaber 06.12.2026).
- **Ändern = vorbereiten.** Ein Handgriff aus Claude ist privat wie ein Gespräch (`payload.mcp`)
  und steht nur am Datensatz (im Verlauf, dazu eine Aufgabe nur für die Person – nicht im
  «+»); ausgeführt wird er dort von der Person (Quelle
  «Claude»). Claude bekommt den Link auf die ausgefüllte Maske (`…/erp?neu=…&handgriff=…`), sonst auf den Datensatz, und kann den Vorschlag mit `aendern` nachbessern.

## Anmelden (OAuth 2.1, ohne Tabelle)

1. Claude fragt `/api/v1/mcp` → 401 mit dem Hinweis, wo man sich anmeldet
   (`/.well-known/oauth-protected-resource`, `/.well-known/oauth-authorization-server`; das
   Hosting leitet `/.well-known/oauth-*` an den Dienst).
2. Claude meldet sich als Client an (`…/oauth/register`, RFC 7591). Seine Kennung IST seine
   signierte Beschreibung (Name, Rückkehr-Adressen: https oder http auf localhost).
3. Die Person landet auf `/erp/verbinden` – angemeldet wie immer (Magic Link, Google, Passkey),
   sieht den Client und erlaubt. Nur Personal.
4. Der Code (2 Min., PKCE S256) wird gegen Zugang (1 h) und Erneuerung (30 Tage) getauscht.
   Das Tauschen schreibt `mcp.grant` – ein eindeutiger Index (Migration 179) macht «genau
   einmal». **Zurück** geht es nur zu Claude (claude.ai, claude.com) oder auf den eigenen Rechner
   (Claude Code); die Seite zeigt die volle Adresse.
4a. **Jede Erneuerung gilt genau einmal** und nur für ihren Client (`mcp.refresh`, Migration
   180); kommt eine gebrauchte wieder, wird die Verbindung getrennt. Zugang und Erneuerung nennen
   ihren Empfänger (dieses ERP) – ein Zugang aus dev gilt nicht in prod.
5. Jede Anfrage prüft: Zugang echt, Person noch Personal, Verbindung nicht getrennt
   (`mcp.revoked`). Trennen: Konto · Sicherheit · Claude.

## Protokoll

JSON-RPC über einen `POST` (Streamable HTTP, Antwort als JSON, ohne Sitzung): `initialize`,
`ping`, `tools/list`, `tools/call`. Ein Werkzeug, das scheitert, antwortet mit `isError`. `GET`
gibt 405 (kein Strom vom Server nötig). Kein SDK – die vier Methoden sind wenige Zeilen.

## Eine Datei hinein (09.12.2026)

Über JSON-RPC reist nur Text. Ein PDF müsste die KI Zeichen für Zeichen (Base64) abschreiben:
teuer, bei grossen Dateien über der Antwortgrenze, und ein falsches Zeichen macht die Datei kaputt.
Verworfen sind darum: die Datei als Text im Aufruf, das Abholen über eine öffentliche Adresse (was
Claude erzeugt, hat keine) und zwei Wege für kleine und grosse Dateien.

Gebaut ist **ein Link zum Hochladen**: das Werkzeug `datei_ablegen` (Dateiname) gibt einen signierten
Link – für die Person und ihre Verbindung, 15 Minuten, genau einmal (`mcp.upload`, eindeutiger Index
`ix_log_mcp_upload`). Der Client lädt die Datei mit einem Befehl unverändert hoch:

```bash
curl -sS --fail-with-body -T 'Offerte.pdf' 'https://<host>/api/v1/mcp/upload/<link>'
```

Sie liegt dann im Korb wie eine Datei aus dem «+» (`attachments.store_raw`, ≤ 30 MB); die Antwort
nennt ihren Schlüssel `file`, mit dem Claude das Dokument vorbereitet (`POST /api/v1/erp/documents`).
Angelegt wird nichts – die Person gibt im Entwurf frei. Ist die Verbindung getrennt, gilt kein Link mehr.

Wo es geht: Claude Code und Cowork sofort (Kommandozeile mit Netz). Claude.ai im Browser, sobald seine
Code-Ausführung die Domain des ERP erreichen darf (Einstellung bei Claude.ai: erlaubte Domains).

## Einrichten

In Claude: Einstellungen · Connectors · «Eigenen Connector hinzufügen» → Adresse
`https://<host>/api/v1/mcp` (steht im Konto unter Sicherheit). Für Claude Code:

```bash
claude mcp add --transport http inexxio https://inexxio-dev.web.app/api/v1/mcp
```

## Entschieden: kein Ausführen über MCP

Seit Runde 15 führt **keine KI** aus – weder das «+» noch Claude über MCP. Ein Vorschlag aus
Claude steht im Verlauf des Datensatzes; dort sieht die Person, was sich ändert (alt →
neu), und übernimmt ihn. Ein Werkzeug `ausfuehren` gibt es darum nicht
(`docs/history/2026-11-09-assistent-runde15.md`).
