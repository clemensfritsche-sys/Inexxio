# 03.12.2026 – Spam: ein Absender, ein Entscheid

**Befund (Produktion):** 275 aussortierte Anfragen offen, alle vom selben Bot («Robertattaw»,
Firma «google», seit 02.12. rund 170 am Tag, jede mit neuer Adresse, Telefon und Sprache). Die
Erkennung funktionierte (alle über die feste Regel `spam.seen`, die KI musste nicht lesen) – aber
jede Anfrage stand einzeln unter «Aussortiert» und als eigene Aufgabe in «zu tun».

**Entscheid (Inhaber, A + B):**
- **A – je Absender gruppiert** (`spam.sender`: Name + Firma, ohne Firma die E-Mail – dieselbe
  Bestimmung wie `seen`): eine Karte, eine Aufgabe (an der ältesten offenen Anfrage).
- **B – «Spam» gilt für den Absender**: schliesst alle seine offenen Anfragen; was danach kommt,
  wird beim Eingang still verworfen (`inquiry.held` + `inquiry.discarded` mit `auto` – im Log, nie
  zur Prüfung, keine Fotos gespeichert). «Kein Spam» bleibt je Anfrage (sonst gingen bei einer
  grossen Gruppe hunderte Bestätigungen hinaus).

**Verworfen:** Captcha (fremder Dienst, Hürde für Kunden), selbst verwerfen nach X Tagen (löst das
Fluten nicht). Vorgemerkt, falls nötig: ein signierter Formular-Schlüssel gegen Bots, die direkt
ans Formular senden.

**Tests:** `test_one_sender_is_one_group_and_one_task`,
`test_spam_counts_for_the_sender_and_later_ones_are_dropped_silently`,
`test_spam_for_one_sender_leaves_another_open` – gegengeprüft (schlagen bei der alten Form an).
