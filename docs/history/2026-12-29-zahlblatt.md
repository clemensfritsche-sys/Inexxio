# Zahlblatt (29.12.2026)

**Anlass:** Der Inhaber empfand das Bezahlen als Wechsel auf eine andere Seite: Stripe setzte seine ganze Bezahlseite ein (eigener
Kopf, blauer Knopf), danach lud alles neu. Er wählte «Karte im Knopf» mit dem Blatt von unten, dazu die echten Zeichen der Anbieter
und Schliessen durch Hinunterschieben.

**Gebaut:** `ui_mode` `elements` statt `embedded_page` an der Rechnung. Der Knopf (`CardButton`) und das Blatt (`PaySheet`) sind unsere;
Felder, Apple Pay, Google Pay und TWINT zeichnet Stripe in unseren Farben. Kein ✕ am Handy (Ziehen, Griff, daneben tippen), am
Computer ein Fenster mit ✕. Buchung unverändert (`_book`, Webhook oder `…/pay/{sitzung}`, genau einmal).

**Abwägung:** mehr eigener Code als die fertige Bezahlseite. Verworfen: die fertige Seite nur einfärben (bleibt eine Seite in der
Seite) und Stripes «Embedded form» (`initCheckoutFormSdk`: laut Typen des Pakets nur mit Beta-Zugang).

**Geprüft:** mit echtem Stripe.js und dem öffentlichen Beispielschlüssel von Stripe, die Bestätigung nachgestellt: Ziehen kurz und
ganz, Griff, daneben tippen, Escape, während des Bezahlens gesperrt, abgelehnte Karte, fehlende E-Mail, bezahlt ohne Neuladen.
Dabei gefunden: `overflow: 'never'` weist Stripe zusammen mit `maxRows: 1` ab.

**Noch nicht geprüft:** eine ganze Zahlung gegen die Sandbox (Karte, 3-D Secure, TWINT) und Apple Pay auf einem echten iPhone.
