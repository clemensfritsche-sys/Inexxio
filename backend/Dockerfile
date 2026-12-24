FROM python:3.12-slim

WORKDIR /app

# Abhängigkeiten aus der Sperrdatei, jede mit Prüfsumme: derselbe Stand bei jedem Build,
# und ein verändertes Paket bricht den Build ab (requirements.lock, aus requirements.txt
# erzeugt – infra/README.md).
COPY requirements.lock .
RUN pip install --no-cache-dir --require-hashes -r requirements.lock

# Chromium setzt die Papiere als PDF (app/services/paper_pdf.py) – das kleine Paket ohne Fenster, aus Debian. Eine eigene
# Schicht vor dem Code (Liberation Sans: der Zahlteil verlangt Arial, Helvetica, Frutiger oder sie – DejaVu trägt ☐ und ☒ des Lohnausweises; ohne sie bricht der Build ab): neu gebaut wird sie mit dem Grundimage oder der Sperrdatei, nicht mit jeder Änderung.
RUN apt-get update -q \
 && apt-get install -y -q --no-install-recommends chromium-headless-shell fontconfig fonts-dejavu-core fonts-liberation tini \
 && fc-match Arial | grep -q Liberation \
 && fc-list ":charset=2610 2612" | grep -q DejaVu \
 && rm -rf /var/lib/apt/lists/*

# IP→Land für die Kontaktdaten der Website (DB-IP Lite, monatlich neu). VOR `COPY . .`
# und abhängig nur vom Skript und vom Monat (`GEOIP_MONTH`, JJJJ-MM, setzt der Deploy):
# eine Code-Änderung baut die Schicht nicht neu, ein neuer Monat schon – derselbe Monat
# ergibt dieselbe Tabelle. Ohne Monat oder ist er noch nicht veröffentlicht, wählt das
# Skript selbst (laufender, sonst voriger Monat). Scheitert der Download, läuft der Dienst
# weiter – die Website zeigt dann die Angaben des Betreibers –, aber laut im Build-Log.
ARG GEOIP_MONTH=""
COPY scripts/build_geoip.py scripts/build_geoip.py
RUN GEOIP_MONTH="$GEOIP_MONTH" python scripts/build_geoip.py \
 || echo "WARNING: GeoIP-Tabelle nicht gebaut – das Land des Besuchers bleibt unbekannt."

COPY . .

RUN chmod +x start.sh \
 && useradd --system --uid 10001 --home /app inexxio \
 && chown -R inexxio /app
USER inexxio

EXPOSE 8080
# tini räumt beendete Prozesse weg: Chromium hinterlässt je PDF zwei, die sonst liegen blieben, bis keiner mehr startet.
ENTRYPOINT ["tini", "--"]
CMD ["./start.sh"]
