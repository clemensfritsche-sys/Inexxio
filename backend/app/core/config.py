from functools import lru_cache
from typing import Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Inexxio ECS API"
    app_version: str = "1.0.0"
    debug: bool = False
    # Umgebung (per APP_ENV gesetzt). Ausserhalb der Produktion werden
    # Fehlerdetails in der API-Antwort offengelegt (zur Diagnose); in der
    # Produktion nur eine generische Meldung. Default = sicher (production).
    app_env: str = "production"

    database_url: str = "postgresql://postgres:postgres@localhost:5432/inexxio_local"

    @field_validator("database_url")
    @classmethod
    def _driver(cls, url: str) -> str:
        """**Der Treiber steht fest: psycopg2** (die eine installierte Bibliothek). Ohne Angabe
        wählt SQLAlchemy ab 2.1 psycopg 3 – ein ``postgresql://`` aus einem Secret oder
        einer Umgebung brächte den Dienst dann beim Start zu Fall. Darum wird hier, an der
        einen Stelle, die jede Verbindung liest (App, Alembic, Tests), ergänzt."""
        for bare in ("postgresql://", "postgres://"):
            if url.startswith(bare):
                return "postgresql+psycopg2://" + url[len(bare):]
        return url

    firebase_project_id: str = ""
    firebase_service_account_path: Optional[str] = None

    # ── Passkeys / WebAuthn (FIDO2) ───────────────────────────────────────────────
    # Passwortlose Anmeldung mit Passkeys (Face/Touch ID, Windows Hello, Security-Key).
    # Die WebAuthn-Zeremonien laufen im Backend; bei Erfolg wird ein Firebase **Custom
    # Token** ausgestellt (Frontend: signInWithCustomToken) – der bestehende Firebase-
    # Session-/ID-Token-Fluss bleibt damit unverändert (Backend-Verifikation identisch).
    #
    # RP-ID (die Domain, an die ein Passkey gebunden ist) und die erwartete Origin werden
    # pro Request aus dem ``Origin``-Header abgeleitet – so funktioniert dasselbe Deployment
    # auf localhost, inexxio-dev.web.app und inexxio-prod.web.app, ohne eine Domain fest
    # zu verdrahten.
    # Die Origin wird gegen die erlaubten Origins (``cors_origins`` + ``webauthn_extra_origins``)
    # geprüft; ``webauthn_rp_id`` kann die abgeleitete RP-ID bei Bedarf überschreiben.
    #: Der Name, unter dem ein Passkey im Passwort-Manager steht – die Marke, ohne Rechtsform (eine
    #: Beschriftung, kein Rechtstext; Inhaber 13.12.2026). Bestehende Passkeys behalten ihren Namen.
    webauthn_rp_name: str = "INEXXIO"
    webauthn_rp_id: str = ""                    # leer → aus Origin-Host abgeleitet
    webauthn_extra_origins: list[str] = []      # zusätzliche erlaubte Origins

    #: Die erlaubten Origins sind zugleich die erlaubten WebAuthn-Origins (siehe oben) –
    #: was hier fehlt, kann sich nicht anmelden. Darum stehen hier genau die Adressen,
    #: unter denen die Oberfläche wirklich läuft (`.github/workflows/deploy-*.yml`);
    #: keine der beiden Bereitstellungen setzt CORS_ORIGINS, dieser Default IST also der
    #: Betrieb.
    cors_origins: list[str] = [
        "http://localhost:3000",
        "https://inexxio-dev.web.app",
        "https://inexxio-prod.web.app",
        # Die Hauptadresse der Produktion (Entscheid 21.11.2026); alle anderen Domains leiten
        # dorthin weiter und brauchen hier keinen Eintrag.
        "https://inexxio.com",
        "https://www.inexxio.com",
    ]

    initial_admin_email: str = "clemens.fritsche@inexxio.com"

    #: Öffentliche Basis-URL des Frontends. Unter welcher Adresse die Website läuft, weiss
    #: das **Deployment** – kein Eingabefeld daneben, das beim ersten Domain-Wechsel still
    #: falsch wird (``services/sites.website_url`` ist die eine Ableitung daraus).
    frontend_base_url: str = "http://localhost:3000"
    #: Die Adresse auf Schild und Etikett (``tag_url`` im Deploy der Produktion, U113). Leer = die Adresse der Website
    #: dieser Umgebung (``pieces.tag_url``).
    tag_base_url: str = ""
    #: Die direkte Adresse dieses Dienstes (Cloud Run, setzt der Deploy) – dort läuft das
    #: Gespräch live, ohne die 60 s, nach denen Firebase Hosting eine Anfrage abbricht. Leer =
    #: über dieselbe Adresse wie alles andere (lokal).
    backend_url: str = ""

    # ── Zahlungsdienst (``services/stripe_pay``) ─────────────────────────────────
    #: **Leer heisst: es gibt keinen.** Kein Schalter daneben, der ohne Schlüssel auf «an»
    #: stünde – ``payment_service_ready()`` ist eine Ableitung aus genau diesen Zeilen. Ohne
    #: sie erscheint der Bezahlen-Knopf gar nicht erst, und alles andere läuft unverändert:
    #: eine Überweisung ist kein Fallback, sondern der B2B-Normalfall.
    #:
    #: ►►► **Bezahlen braucht DREI Schlüssel, und alle sind Pflicht.** ◄◄◄ Der geheime
    #: erzeugt die Zahlungsabsicht auf dem Server, der **öffentliche** rendert das Formular
    #: im Browser, das **Webhook-Geheimnis** prüft die Meldung, die bucht. Fehlt einer, bliebe
    #: der Dialog leer, oder es würde kassiert und nicht zuverlässig gebucht.
    #: ``payment_service_ready()`` fragt darum nach allen dreien.
    #:
    #: Der **öffentliche** Schlüssel ist kein Geheimnis (er steht in jeder Bezahlseite der
    #: Welt im Quelltext) – er kommt trotzdem denselben Weg wie die anderen, weil ein
    #: zweiter Weg für dieselbe Sache die Stelle ist, die beim Wechsel jemand vergisst.
    #:
    #: Alle drei kommen aus dem Google Secret Manager (``docs/stripe-setup.md``), nie aus
    #: dem Repo. Sandbox-Schlüssel beginnen mit ``sk_test_`` · ``pk_test_`` · ``whsec_``.
    stripe_secret_key: str = ""
    stripe_publishable_key: str = ""
    stripe_webhook_secret: str = ""

    # ── KI (``services/ai``) ─────────────────────────────────────────────────────
    #: **Leer heisst: es gibt keine KI** – alles geht trotzdem: Art und Name tippt der
    #: Mensch, gesucht wird in der Datenbank. Aus dem Secret Manager, nie aus dem Repo.
    anthropic_api_key: str = ""
    #: **Onshape** (``services/onshape``): API-Schlüssel des Unternehmenskontos, HTTP-Basic –
    #: leer = kein «Aus Onshape übernehmen».
    onshape_access_key: str = ""
    onshape_secret_key: str = ""
    #: **Der Deckel in Franken** – so viel dürfen alle KI-Aufrufe eines Tages (Europe/Zurich)
    #: zusammen kosten; ab 80 % ein Hinweis, am Deckel kein Aufruf mehr (die Eingabe bleibt roh
    #: und wird nachgeholt). 0 = kein Deckel.
    ai_daily_cap_chf: float = 10.0
    #: **Bedeutungs-Zahlen** (Lernen, ``services/memory``) kommen von Vertex AI im eigenen
    #: Google-Projekt – leer heisst: keine Suche nach Bedeutung, sonst geht alles. Gesetzt vom Deploy;
    #: einmal je Projekt ``infra/setup-vertex.sh`` (API einschalten, Recht für den Dienst).
    vertex_project: str = ""
    vertex_region: str = "europe-west3"
    #: **Wo abgeschrieben wird** (``services/dictation``) – die Modelle gibt es nur im Verbund ``eu`` (oder ``us``).
    vertex_voice_region: str = "eu"
    #: **Die Datei-Ablage** (Cloud Storage) – je Umgebung ein eigener Bucket
    #: (``inexxio-dev-files`` · ``inexxio-prod-files``), gesetzt vom Deploy. Leer: die Dateien
    #: liegen in der Datenbank (lokal, Tests).
    files_bucket: str = ""
    #: **Der Google-Maps-Schlüssel** der Adress-Suche – je Umgebung einer, aus dem Secret Manager
    #: (``GOOGLE_MAPS_API_KEY``), eingebunden vom Deploy. Er steht ohnehin im Browser; geschützt
    #: ist er über die erlaubten Adressen in Google Cloud. Leer: Adressen werden von Hand erfasst.
    google_maps_api_key: str = ""

    # ── Postfach (``services/mailbox``, CRM Schritt 3) ───────────────────────────
    #: Der **OAuth-Client** des Google-Cloud-Projekts (Typ «Webanwendung»). **Leer heisst:
    #: es gibt keine Anbindung** – eine E-Mail wartet dann auf ihr Postfach. Beide
    #: aus dem Secret Manager (``docs/gmail-setup.md``), nie aus dem Repo. Das Secret
    #: verschlüsselt zugleich die gespeicherten Refresh-Tokens.
    google_client_id: str = ""
    google_client_secret: str = ""

    #: **Der Schlüssel signierter Links** (``core/signed``: Newsletter, Postfach-Verbinden, Zugang von
    #: Claude), aus dem Secret Manager (``LINK_SECRET``). Leer: Newsletter-Links nutzen den früheren
    #: Schlüssel aus der Datenbankverbindung; Claude und Postfächer lassen sich nicht verbinden.
    link_secret: str = ""

    #: **Gmail meldet neue Mails selbst** (Push): das Pub/Sub-Thema
    #: (``projects/<Projekt>/topics/inexxio-mail``), gesetzt vom Deploy, eingerichtet einmal je
    #: Projekt mit ``infra/setup-gmail-push.sh``. Pub/Sub ruft ``POST /api/v1/mail/push`` mit
    #: dem Token des Takts (dieselbe Prüfung, ``core/oidc``). Leer: ohne Push – der Takt holt ab.
    gmail_topic: str = ""

    # ── Der Takt (``services/tick``, ``core/oidc``) ──────────────────────────────
    #: Cloud Scheduler ruft alle 5 Minuten ``POST /api/v1/internal/tick`` – mit einem von
    #: Google signierten Token (OIDC) des Dienstkontos ``inexxio-tick@…``. Geprüft werden beide
    #: Werte: die Zielgruppe (``aud``, je Umgebung eine feste Zeichenkette) und die E-Mail des
    #: Dienstkontos. **Beide gesetzt vom Deploy**, kein Geheimnis. Fehlt einer, gibt es den
    #: Takt nicht (503) – nie einen Takt ohne Anmeldung.
    tick_audience: str = ""
    tick_service_account: str = ""

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache
def get_settings() -> Settings:
    return Settings()


def payment_service_ready() -> bool:
    """►►► **Ist ein Zahlungsdienst eingerichtet?** – die EINE Antwort. ◄◄◄

    Sie steht hier und nicht im Adapter, weil ein künftiger Geldvorgang sie fragen soll, ohne
    den Anbieter zu kennen (um einen Bezahlen-Knopf anzubieten), und der Adapter sie fragt,
    bevor er das SDK anfasst.

    **Alle drei Schlüssel**: der geheime erzeugt die Zahlungsabsicht, der öffentliche rendert
    das Formular, das Webhook-Geheimnis prüft die Meldung des Dienstes. Ohne die ersten zwei
    endete der Knopf in einem leeren Dialog, ohne das dritte würde kassiert, aber nicht
    zuverlässig gebucht.
    """
    s = get_settings()
    return bool(s.stripe_secret_key and s.stripe_publishable_key and s.stripe_webhook_secret)
