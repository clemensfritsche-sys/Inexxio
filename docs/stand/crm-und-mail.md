# CRM, Kommunikation, Mail, Newsletter

> **Ist-Stand, sonst nichts.** Regeln für alles stehen in `CLAUDE.md`; wie es so wurde, in `docs/history/`. Ändert sich hier
> etwas, wird dieser Stand nachgezogen; der Rundenbericht gehört nach `docs/history/`. Im Zweifel gilt der Code.
> «siehe ‹CRM›» und Ähnliches meint den Abschnitt gleichen Namens in einer der Dateien in `docs/stand/`.

## CRM

- **Die Person ist eine Kachelseite** (`user-overview`): Überblick und Zeit (ohne Zeit: Person), Zu tun, Verlauf, Aufträge, Kalender, Stammdaten, Lohn,
  Sicherheit, Dokumente; «Neue Person» ist dieselbe Seite.
- **«Aufträge» an jeder Person und jeder fremden Firma** (`components/erp/party-orders`, `GET /erp/records/{nr}/orders`): die
  jüngsten zuerst, an der Firma die aller ihrer Personen, je Zeile die Person; zuerst fünf, höchstens 50 (dann verweist ein Satz
  auf die Suche). «Neuer Auftrag» öffnet den einen Entwurf mit vorbelegter Person, an der Firma nur, wenn ihr genau eine zugeordnet
  ist, denn ein Auftrag gehört immer einer Person. Am Personal steht die Kachel nur mit Aufträgen, an der eigenen Gesellschaft nie.
- **Eine Person findet man über Nummer, Namen (auch «Vorname Nachname»), E-Mail, Firma, Ort einer gültigen Anschrift und Telefon**:
  EINE Bedingung (`people.matching`), gelesen von der Personensuche (Treffer im Namen zuerst) und von den Aufträgen
  (`orders.listing`). Beim Telefon zählen nur die Ziffern ohne führende Nullen, ab sechs; darunter meint die Eingabe eine
  Objektnummer. Die Personenliste im Feed filtert der Browser nach derselben Regel (`lib/ident.phoneMatch`). «%» und «_» sind
  gewöhnliche Zeichen (`lookup.holds`).
- **Konten bei Anbietern** (U117; Tabelle `logins`, `services/logins`, `components/erp/logins`): womit wir bei einer fremden Firma
  angemeldet sind (Amazon, Google, Bank). Vier Angaben: E-Mail (leer = ohne, höchstens ein Konto je Firma und E-Mail), Anmeldung über,
  zweite Bestätigung (leer = noch offen), hinterlegte Telefonnummer. **Nie ein Passwort**: es gibt kein Feld dafür, E-Mail und Nummer
  werden geprüft. Die Nummer steht so da, wie sie beim Anbieter hinterlegt ist; am ERP ändert sie sich nie mit. Wo sich eine Person über
  Google, Apple oder SwissID anmeldet, entfallen zweite Bestätigung und Nummer, beim Passkey die zweite Bestätigung (`domain/logins`,
  generiert nach `lib/vocab.LOGIN_RULES`). Gepflegt wird **am Anbieter**; die eigene Gesellschaft zeigt alle in einer Liste, nur lesend,
  mit Suche und «An Google», «Am Handy», «Offen». **Nur der Admin** sieht und ändert sie (`policy` «logins»), auch im Verlauf
  (`history.ADMIN_ONLY`). Die KI kann einen Eintrag vorschlagen; ändern und entfernen geht nur von Hand, weil ihre
  Karte nicht zeigen kann, welches Konto sie trifft. Die Liste liest sie nicht, den Verlauf eines Anbieters für den Admin schon. Eine Firma mit Konten lässt sich nicht zu einer
  eigenen Gesellschaft machen.
- **Die Rolle ist der Zugang**: `admin` · `employee` · `user` (`policy.ROLES`). Ins ERP darf
  genau `policy.STAFF_ROLES` (admin, employee), im Frontend **nur** über `isStaff()` · `isAdmin()`
  (`lib/record-status.ts`). **Wer was darf, steht in `domain/policy.RULES`** (Wächter
  `test_policy`: kein Rollenvergleich daneben). **Kundendaten ändert jedes Personal**, Rollen und
  Mitarbeitende nur der Admin (`person.edit` · `person.staff`; die Oberfläche fragt `may_edit`). **Lieferant ↔ Kunde
  ist eine Eigenschaft des Vorgangs**, nicht
  der Person. **Von selbst Admin wird nur `initial_admin_email`** (beim Login, nur solange es
  gar keinen Admin gibt), nie «wer zuerst kommt»; danach vergibt jede Rolle ein Admin. Nach dem Austritt nimmt der Takt sie weg
  (`docs/stand/lohn.md`). Personen werden nicht deaktiviert; Personal kann eine Person anlegen
  (`POST /erp/records`; die Anlegemaske hat **dieselben Abschnitte wie der Datensatz** – Person,
  Adressen, Firma mit Geschäftskonto, Rolle –, Pflicht nur Name und E-Mail (ohne sie Telefon oder Anschrift), alles andere kommt mit
  «Anlegen» in einem Aufruf, die Anschriften über `address_book.add`; das Anmeldekonto
  entsteht bei der ersten Anmeldung; eine neue Firma zeigt denselben Abschnitt «Allgemeine Angaben»
  wie ihr Datensatz, `organization-detail.CompanyIdentity`). **Eine neue Firma lässt sich in derselben Maske angeben**
  («Neue Firma», `PersonCreate.new_company`: Name, Rechtsform, UID; mit einer Nummer zusammen abgewiesen) – sie geht durch dieselbe
  Erkennung (`sites.resolve`), eine Dublette entsteht nie; ein Feld, das es an einer Handlung nicht gibt, ist `unknown_field` und wird
  kein Vorschlag.
- **Der Zugang einer Person** (Abschnitt «Sicherheit» am Personendatensatz, `components/erp/person-access`
  – dasselbe Bauteil wie «Sicherheit» im Konto; `routers/access.py`): ihre Passkeys (entfernen) und
  ihre Verbindungen mit Claude (trennen), sichtbar und änderbar nur für sie selbst und den Admin
  (`policy` «person.access», `may_access`). Einen Passkey einrichten kann nur die Person auf ihrem
  Gerät (Konto). **«Überall abmelden»** (`services/sessions.end_all`): jede Anmeldung davor gilt nicht mehr
  (`user_profiles.sessions_since`), jede Verbindung mit Claude ist getrennt; Passkeys bleiben, der Dialog sagt es.
- **Eine Anmeldung läuft ab** (`core/auth.assert_login`, gezählt ab der Anmeldung, `auth_time` im Token): Admin nach 7, alle
  übrigen nach 90 Kalendertagen (`policy.login_days`), immer um Mitternacht. Der Server antwortet 401 mit dem Code `login_again`; die
  Oberfläche meldet ab und führt auf `/login` mit Rückkehr an dieselbe Stelle. Der Zugang von Claude hat seine eigene Laufzeit.
- **Eine Person ohne E-Mail** legt nur das Büro an (`people.create_person`; `people.ensure` weist eine leere Adresse sonst überall ab):
  `user_profiles.email` ist dann `NULL`, die Kennung `mail:<Objektnummer>`, der Name fällt auf die Nummer zurück. Sie meldet sich
  nicht an, bekommt keine Mail und keinen Link; ihre Papiere werden gedruckt (`docs/stand/geld-und-auftrag.md`), die Eingabe beginnt
  mit «Anruf». **Personal hat immer eine E-Mail** (`people.STAFF_EMAIL`: Anlegen, Rollenwechsel, Vertrag, Leeren).
- **Wo die E-Mail nicht vor einer Dublette schützt, fragt das ERP nach** (`people.twin_question`, 409 `ask`, Feld `sure`): gleicher Name
  oder gleiches Telefon, und eine der beiden Personen hat keine E-Mail.
- **Die E-Mail eines nie angemeldeten Kontakts**: die erste trägt das Personal ein, eine vorhandene ändert oder leert nur der Admin
  (`people.email_rule`, `may_email`). So wandert eine Adresse von der doppelten zur richtigen Person: dort leeren, hier eintragen;
  zusammengeführt wird nie. Mit dem Wechsel endet die Newsletter-Anmeldung.
- **Der Anmeldelink für Personal** (und `initial_admin_email`) geht nicht durch das Postfach der Gesellschaft: Firebase schickt
  ihn direkt (`login_link.by_firebase`), die Antwort ist für alle dieselbe. Eine neue Anmelde-E-Mail prüfen: fünfmal je Person und Stunde.
- **Die Sprache gehört zur Person** (`user_profiles.language`: de · fr · en · it, `schemas.admin.Language`):
  eine neue Person bekommt die Sprache der Seite, von der sie uns zum ersten Mal schreibt (Formular,
  Newsletter, `people.ensure(language=…)`); das öffentliche Formular ändert eine bestehende nie. Die
  Person ändert sie im Konto (die Sprachwahl dort merkt sie sich), das Personal im ERP (Stammdaten,
  «Sprache»). Automatische Mails mit übersetztem Text folgen ihr (Bestätigung und Newsletter-Bitte in
  der Sprache der Seite bzw. der Person, die Zahlungsbestätigung in der der Person).
- **Eine Mail spricht genau eine Sprache** (`sending.mail_language`, für Entwurf, Vorschau und Versand dieselbe): die des Papiers,
  das sie stellt; sonst die unserer Papiere, die sie trägt; sonst die der Personen (`mail_link.language_of`): sprechen alle im
  «An» dieselbe, ist es diese; sprechen sie verschiedene, Deutsch. Cc und Bcc zählen nicht. Ihr folgen die Fusszeile
  (`mail_layout.FORMER`, je Sprache ein Bild), Knopf (`mail_link.BUTTONS`; eine frei gewählte Art heisst fremdsprachig «Dokument
  ansehen»), Gruss, Fuss, Link und der Nur-Text-Teil. Ein Rundschreiben hat EINEN Text, also eine Sprache, auch für Anrede und
  Abmeldefuss. Der Entwurf zeigt Anrede und Gruss in dieser Sprache (`GET /erp/messages/letter`). Was ein Mensch schreibt,
  bleibt, wie er es schrieb. Wörterbuch: `backend/app/assets/papiere/<sprache>/mail.json`.
- **Es bestellt immer eine Person**; die Firma ist höchstens Rechnungsempfänger «z. H.». Personal einer eigenen
  Gesellschaft bestellt privat (`people.buying_firm`: nur eine fremde Firma bestellt mit).
  **Eine fremde Firma ist ihre Identität** – Name, Rechtsform, UID (`sites.EXTERNAL_FIELDS`).
  Eigene Gesellschaften (`is_own`, nur Admin) tragen Anschrift, Bank, Währung, Gebiete und
  stellen Belege; genau eine ist **Betreiber** der Website (`sites.find_operator`). Die
  Firma einer Person ist eine **Zuordnung** (`user_profiles.company_object_id`).
- **Jeder darf eine Firma anlegen – der Schlüssel entscheidet**: `uid_key` (UID ohne
  Satzzeichen, Prüfziffer eCH-0097 selbst geprüft) bzw. `name_key` (Name + Rechtsform),
  beide eindeutig in der DB; `sites.resolve` erkennt oder legt an. Eine Dublette ist
  unmöglich, nicht verboten. Kunden sehen keine fremden Firmen.
- **Adressbuch** (`services/address_book.py`): die Anschriften gehören der Person, in zwei
  Konten (`private` · `business`, Letzteres nur mit Firma), dieselbe Maske in Konto und ERP;
  je Konto genau ein Standard je Art.
- **Kommunikation** (`domain/communication.py`, `services/communication.py`,
  `components/erp/communication.tsx`): **Alles ist eine Nachricht** (E-Mail, Anruf, intern,
  Notiz, Erinnerung) – ohne Objektnummer, ohne Status, ohne Typfeld. **Jede Nachricht hat einen
  Betreff (nur eine Notiz braucht keinen), und das Anliegen IST der Betreff** (ohne «Re:» usw.; als Spalte `messages.topic` mit
  Index `(topic, at)`, gesetzt nur vom Modell mit dem Betreff, `Message._topic`). **Offen** = an
  uns, Zeitpunkt erreicht, keine spätere Nachricht von uns mit demselben Betreff; **überfällig
  nach 2 h** – «beantwortet» ist EINE Abfrage (`communication._ANSWERED`), die je Kandidatin nur
  ihr Anliegen liest; eine Antwort zählt erst, wenn sie draussen ist (nicht wartend, nicht
  aufgegeben – `mail.gave_up`). Eine **Anfrage der Website** beantwortet auch, was zum Auftrag aus ihr an die Person hinausging
  (die Offerte; `_SAME_ORDER`, nur mit `messages.wish`). **Die Richtung ist eine Tatsache der Nachricht**
  (`messages.inbound`, gesetzt, wenn sie entsteht) – nicht die Rolle des Absenders: schreibt ein
  Mitarbeiter von seiner privaten Adresse an das Postfach, kam die Mail von aussen. Intern heisst
  intern (nur Mitarbeitende); was von aussen kam, bekommt die Antwort nach aussen. Die Beteiligten sind **Datensätze**
  (`message_parties.object_id`):
  An/Cc/Bcc immer Personen, **«Betrifft» jeder Datensatz**. **Wo eine Nachricht hingehört, steht sichtbar in der
  Eingabe**: ist die Person, an der geschrieben wird, nicht selbst Empfänger, steht sie unter «Betrifft» (intern über
  einen Kunden, Mail an den Lieferanten wegen eines Kunden) – ✕ nimmt sie weg, sobald jemand anderes die Nachricht
  bekommt; nie still angehängt. Verlauf einer Firma = der ihrer
  Personen. Feed-Zeichen am Symbol (`detail-frame` → `RecordIcon`).
- **Notiz** (Kanal `note`, `domain/communication.NOTE`): Wissen an einem Datensatz, keine Bitte –
  nie offen (`asks` aus, `quiet`), nie hinaus, **nie eine Antwort** (schliesst kein Anliegen). **Der Server
  entscheidet**: eine interne Nachricht an niemanden mit Text IST eine Notiz (`dc.NOTE`); ohne Text bleibt sie intern
  («Erledigt ohne Antwort» schliesst das Anliegen), und **mit einem Zeitpunkt in der Zukunft ist sie eine Erinnerung an
  die Person, die sie setzt** (`communication.create` setzt sie ins «An»; mit Betreff). **Ein Betreff ist
  freiwillig** (`dc.is_note`). An jedem Datensatz steht dieselbe Eingabe; ausser an der Person
  nur intern: Notiz, Frage, Erinnerung (`communication/record-composer`, U125). **Zurücknehmen** kann sie, wer sie schrieb, und der Admin (`communication.retract_problem` ↔
  `assert_retract`): sie steht dann nirgends mehr, auch nicht im Wissen; berichtigen = neu schreiben. An der Nachricht steht, welche
  anderen Datensätze sie betrifft. **Die Suche des Feeds liest Betreff und Text der Nachrichten mit** (`services/message_search`,
  alle Wörter, ab drei Zeichen, unter dem Schloss; ein Klick springt zur Nachricht).
  «Notiz gehört woandershin» gibt es noch nicht (`docs/attic.md`).
- **Intern beginnt als Notiz**; «Jemanden fragen» holt das Feld «Frage an» dazu: die Person bekommt eine Aufgabe, keine Mail. Der
  Knopf sagt, was geschieht: «Notiz speichern», «Frage stellen», «Erinnerung setzen», «Später fragen». Wer gefragt wird, muss
  im Schloss stehen (`communication._assert_asked`), sonst weist der Dienst ab.
- **Drei Sekunden zum Zurückholen**: die Eingabe klappt zu, die Nachricht steht zuoberst im Verlauf, wie sie danach dasteht
  (Betreff, Zeichen, von wem an wen). Eine Antwort in dieser Zeit schickt die wartende zuerst hinaus.
- **Später senden, erinnern** (Uhr in der Eingabe, `lib/later`): in einer Stunde, morgen oder Montag 09:00, oder jeder
  andere Tag ab morgen, um 09:00 Ortszeit (`dayAt`). Wer die Art wechselt, beginnt ohne Zeit.
- **Der Verlauf** (`services/history.py`, `GET /erp/history/{nummer}`,
  `components/erp/history.tsx`): **ein Verlauf für jeden Datensatz** – Person, Firma, Dokument –, gemischt nach Zeit
  und **in Seiten** (30, Cursor `before` =
  Zeit · Art · Nummer; nie alles): Nachrichten (`communication.page`, Rundschreiben einmal),
  Dokumente an ihm (`access.visible`) und Änderungen aus dem Log an seiner Nummer – **je Handlung
  (`request_id`) ein Block**, technisch `feld: alt → neu`, Ereignisse mit Name und einfachen
  Angaben; übersetzt nur die Tabellennamen (`domain/log.TABLE_WORDS`). Nicht gezeigt: die
  Log-Zeilen von Nachrichten und die Nummernvergabe (`history.HIDDEN`, EINE Liste); die
  Zeiterfassung einer Person nur ihr selbst und dem Admin. An Person und Firma ist er die Liste
  der Kommunikation; **von Anfang an stehen fünf Einträge da, dazu Geplantes und alles, was auf eine Antwort wartet, egal wie alt**
  (`lib/history-shown`, U97), der Rest hinter «Ältere zeigen»; die Eingabe ist überall dieselbe, Mail und Anruf nur an der Person. Am Handy sagt die zugeklappte
  Zeile, was zuletzt kam.
- **Eine Testumgebung schreibt keinen echten Kunden** (`mailbox.may_reach`): sie trägt den Inhalt der Produktion. Ausserhalb der
  Produktion (`APP_ENV`) geht eine Mail nur hinaus, wenn sich jede Person darin dort schon einmal angemeldet hat; sonst steht sie als
  «Nicht gesendet» im Verlauf, mit dem Grund. Der Anmeldelink geht nicht durch dieses Tor.
- **Alle Mails an einem Ort** (`services/mail_place.py`, Änderungsakte U86): ein Postfach je eigener Gesellschaft (`c<Nummer>`)
  und eines je Person im ERP (`u<Nummer>`, verbindet nur sie selbst, nur unter ihrer E-Mail). **Wer eine Mail sieht, sagt ihr
  Kopf**: ist die Gesellschaft beteiligt (Absender, An, Cc oder ihr Postfach), sehen sie alle; ging sie nur an persönliche
  Adressen, nur diese Personen (`messages.personal`), **auch kein weiterer Admin**. Eine Regel, zwei Formen:
  `viewers.sees_message` ↔ `viewers.sql`; Wächter `tests/test_mail_ein_ort.py` (jede Stelle, an der eine Nachricht auftaucht).
  - **Eine Mail in zwei Postfächern ist eine Nachricht** mit zwei Orten (`message_copies`), erkannt an ihrer `Message-ID`, gleich,
    welches Postfach zuerst abgeholt wird. Kommt das Haus dazu, wird sie offen; zurück geht es nie. Adresszusätze (`lea+shop@`) und
    Aliasse unserer Domain zählen als unsere. Was in einem Postfach unter «Gesendet» liegt, ist von uns, gleich mit welcher Adresse
    («Senden als»). Eine Blindkopie nennt das ERP nur, wer die Mail schrieb.
  - **Das Zeichen vor dem Betreff** («Nur du», «Vertraulich») ist zugleich der Knopf, den Kreis zu ändern, für wen es darf (`communication/sign`).
  - **«Für alle öffnen»** (`communication.open_to_all`, `POST /erp/messages/{id}/open`): diese Mail oder das ganze Gespräch,
    durch eine der Personen, die sie sehen. Danach steht sie überall wie jede andere; eine spätere persönliche ist wieder persönlich.
  - **Die Aufgabe hat, wer im «An» steht** (`communication.asked`): das Haus im An, oder niemand von uns → wer Büro macht; ich
    im An und das Haus nur im Cc → ich, bin ich heute abwesend, alle; nur im Cc persönlich → niemand. Antwortet eine der Personen,
    ist es für alle erledigt; eine Antwort des Hauses erledigt eine persönliche Mail nicht. Beantwortet jemand eine Mail des Hauses
    persönlich, steht dort «Persönlich beantwortet von …» (`answered_apart`).
  - **Geantwortet wird von der Adresse, die gefragt war** (`reply_channel`; beide → die Gesellschaft). Von einer persönlichen
    Adresse schreibt nur die Person. Offerte, Rechnung, Mahnung, Rundschreiben, Newsletter und alles, was das ERP selbst schreibt,
    geht immer von der Gesellschaft hinaus. Was intern an eine persönliche Mail anschliesst, sehen dieselben Personen.
  - **«Gehört nicht ins ERP»** (`communication.dismiss`): die Mail wird geleert, in Gmail bleibt sie; auf Wunsch kommt der Absender
    nie mehr (`mail_senders`, je Postfach). Persönlich: jede der Personen für sich, und
    das Postfach einer Kollegin bringt sie nicht zurück; beim Haus der Admin.
  - **Übrige Mails** (`services/mail_rest.py`): was in Gmail liegt und nicht im ERP steht, live gelesen, **nichts gespeichert**.
    Das eigene Postfach nur die Person, das der Gesellschaft nur der Admin. Holen, «Künftig immer», «Nie», Codes kopieren,
    Links mit ihrer Domain (lässt sie sich nicht sicher sagen, kein Link: `host_of`); Spam nur als Text. Die KI kommt nicht hin.
  - **«Original ansehen»** (`communication/original`, `lib/mail-original`) zeigt die Mail, wie sie kam, mit Betreff, Absender **samt
    Adresse** und Datum, in einem Rahmen ohne Skript, der nichts von aussen lädt. Bilder, die in der Mail stecken, und unsere eigenen
    immer; **Bilder von aussen erst mit «Bilder anzeigen»**, für diese eine Ansicht (`services/mail_pictures`, U98): der Server holt sie und legt sie ins HTML,
    der Absender sieht, dass geöffnet wurde, nicht von wem und von wo. Er ruft nur öffentliche https-Adressen, verbindet mit der
    geprüften IP, prüft jede Umleitung, schickt und speichert nichts; je Bild 2 MB (in der Mail 6 MB), je Mail 12 MB HTML mit jeder Fundstelle und 40 Bilder, zehn Sekunden für alle zusammen. Aus dem
    Spam steht nur der Kopf da, auch bei einer Mail im Verlauf.
  - Wer nicht mehr im ERP arbeitet, dessen Postfach wird beim nächsten Abgleich getrennt.
- **Gmail-Postfach je eigener Gesellschaft** (`services/mailbox.py`, Kanal `c<Objektnummer>`,
  verbindet nur ein Admin). Die Kontakt-E-Mail der
  Gesellschaft **ist** das Postfach (gesetzt durch Verbinden, geleert durch Trennen). Abgleich
  über **Push**: Gmail meldet jede neue Mail über Pub/Sub (`POST /api/v1/mail/push`, angemeldet
  wie der Takt), das Postfach wird sofort abgeholt (`mailbox.push`); die Anmeldung bei Gmail
  (`mailbox.watch`, 7 Tage) erneuert der Takt (`mailboxes.watch_until`; einmal
  `infra/setup-gmail-push.sh`). Der Takt holt alle 5 Minuten als Netz ab und sendet Fälliges
  (Rundschreiben, Newsletter); **der Browser gleicht nichts ab** – das offene ERP fragt nur, ob
  etwas Neues da ist (`GET /erp/messages/latest`, jede Minute). **Welche Mail in den Verlauf kommt**, sagt eine Regel, die erste, die
  passt (`mail_parse.belongs`): Entwurf, Spam, Papierkorb nie · Abwesenheitsnotiz nein · Antwort auf eine Mail von uns ja · Absender
  schon im ERP ja (Werbung einer «noreply»-Adresse trotzdem nein) · automatische Mail mit PDF ja · Massenpost (Werbung, Soziales, Foren, `List-Unsubscribe`, «noreply») nein · alles
  andere ja, auch was Gmail unter «Benachrichtigungen» einordnet. **Ein Link behält seine Adresse**, auch wenn die Mail nur aus HTML
  besteht («Jetzt ansehen <https://…>»). **Läuft die Verbindung ab, ist das eine Aufgabe des Admins** bzw. der Person («Postfach neu verbinden», an der
  Gesellschaft). Ein unbekannter
  Absender wird Person (`people.ensure`); eine Mail an mehr als 20 Adressen legt keine Empfänger an (verknüpft
  werden die bekannten, `mailbox._recipients`); eine eigene Adresse ist nie eine
  Person; eine Mail, die sich nicht verarbeiten lässt, wird übersprungen (Log). Senden: jede
  Mail genau einmal (einzeln gesperrt, sofort festgeschrieben; scheitert das Speichern, nachdem Gmail sie annahm, erkennt sie der
  nächste Lauf an der Notiz `mail.sent`, `mailbox._went_out`), nur über ein verbundenes
  Postfach; **die Kennung vergibt Gmail** (eine eigene `Message-ID` ersetzt es beim Senden, gemessen
  14.12.2026): nach dem Senden hält das ERP **Gmails Nummer sofort fest** (`mail.sent`, eigene Sitzung –
  der Abgleich holt eine eigene Mail nie herein, auch eine an eine blosse Adresse wie Newsletter-Bitte
  oder Anmeldelink, die so nie eine Person anlegt) und speichert **Gmails `Message-ID`** an der Nachricht
  (`rfc_id`, sie trägt den Faden `In-Reply-To`/`References`); nach drei Abweisungen durch Gmail ist
  sie **nicht gesendet** (`communication._FAILED`, an der Mail mit «Neu senden»,
  `POST /erp/messages/{id}/resend`; die Versuche zählen danach von vorn) und der Grund steht als
  interne Nachricht im Verlauf. **Ein Rückläufer** (Unzustellbar-Meldung, die die Kennung einer Mail im ERP nennt,
  `mail_parse.bounce`) wird keine Nachricht: er steht an der Mail, die nicht ankam (`mail.bounced`,
  «nicht zugestellt» mit Adresse und Grund, `communication.undelivered`), sie beantwortet nichts,
  und eine interne Nachricht sagt es (`mailbox._bounced`). **Was die Gesellschaft schreibt, schreibt die
  Gesellschaft**: automatische Mails (Bestätigung, Newsletter-Bitte) und was direkt
  in Gmail hinausging, haben die Gesellschaft als Absenderin, nicht den Admin des Postfachs. Ist
  das Postfach einer Mail getrennt, wählt die Antwort ihres von Hand – nie still ein anderes.
  **Eine eigene Mail mit Anmelde-Code holt der Abgleich nie herein** (`login_link.carries_code`, Migration 242).
  **Nie verloren**: dasselbe Postfach neu verbunden macht weiter, wo es aufhörte; ist Gmails Stand zu
  alt, kommen alle Mails seit dem letzten Abgleich (seitenweise). Erledigt im ERP =
  gelesen in Gmail. **Ein Anhang** bleibt in Gmail, bis ihn jemand öffnet – dann geht er in den
  Entwurf eines Dokuments (`mailbox.attachment`); ebenso die Fotos des Kontaktformulars. Welche Sorte Datei es ist, sagt ihr
  Inhalt, nicht der Absender (`docs/stand/dokumente-und-log.md`). Mit der
  Freigabe merkt sich das Ereignis `document.origin`, aus welcher Mail und welchem Anhang die Datei
  kam (`communication.note_origin`): an der Mail steht dann **das Dokument statt des Anhangs**
  (Nummer, «Art | Name», ein Klick öffnet es – `communication.filed`).
- **Automatische Mails an eine eingetippte Adresse sind begrenzt** (`services/auto_mail`, Tabelle `auto_mails`: nur eine
  Prüfsumme der Adresse, nach einem Tag gelöscht): der Anmeldelink höchstens 3-mal je Stunde und 10-mal je Tag und Adresse
  (darüber kommt er über Firebase), die Bestätigung des Formulars einmal je Tag. Was ein Mensch sendet, zählt nie.
- **Eine Stelle für jede Mail des Hauses** (`services/outbox.py`): `deliver` (anlegen, bauen, zum
  Versand geben – Dokument, Eingangsbestätigung, Newsletter-Bitte), `build` (auch die
  Antwort aus dem Verlauf), `firm`, `signer`. **Gebaut beim Anlegen, nie beim Versand.**
- **Das eine Tor vor jeder Mail** (`sending.address_problem` ↔ `assert_address`): jede Person im An, Cc und Bcc hat eine E-Mail, sonst
  Abweisung am Feld mit ihrem Namen. Gefragt zuerst in `communication.create` (alle Empfänger, auch beim Rundschreiben, vor jeder
  Papiernummer), in `outbox.deliver`, bei «Neu senden» und noch einmal in `mailbox.send` (die Adresse kann inzwischen geleert sein).
- **Eine Mail-Vorlage – wie ein Brief** (`services/mail_layout.py`, `compose`; Inhaber 28.11.2026,
  **Richtung E «Leicht»** 07.12.2026): eine weisse Karte (4 px wie der Kopf der Website, Knopf ebenso) mit Haarlinie auf hellem Grau, kein
  Kasten im Kasten · **oben steht nur der Betreff** (Inhaber 28.12.2026), kein Logo, keine
  Linie · **drei Schriftgrössen** (Betreff 18 · alles andere 14 wie eine gewöhnliche Gmail-Mail · Fusszeile 12,
  `mail_layout.TEXT_SIZE`) · **die Vorschau im Posteingang ist der erste
  richtige Satz**, nicht die Anrede (`mail_layout.preheader`) · Inhalt und
  «Beste Grüsse aus <Ort der Gesellschaft>» **in derselben Schrift**, gleich darunter (ohne Strich) die **Unterschrift**
  (das Zeichen in der Schräge, Name des Menschen im Namen der Gesellschaft – ohne Funktion –, darunter das Telefon der
  Gesellschaft und die E-Mail des Postfachs; eine automatische Mail unterschreibt die Gesellschaft)
  · **ein Knopf** («… ansehen» aus `mail_link.button`, «Anmelden» …), ohne Adresse darunter · **keine Tabelle in der Mail**
  (Inhaber 10.12.2026): was zählt, steht im Satz, Daten ausgeschrieben («9. Januar 2027»,
  `core/clock.written`), der Rest auf dem Papier hinter dem Knopf; Sätze nahbar, wie man schreibt
  (die Sätze der Papiermails stehen in `domain/papers`:
  Gutschrift und Storno lesen sie über `domain/money`, die Mahnung über `services/reminders`)
  · **ein Bild mitten im Text**: steht ein Satz aus `mail_layout.PICTURES` allein auf einem Absatz (heute
  «[Bild: Heiri Steiner und Clemens Fritsche]»), zeigt die Mail dort das Bild, so breit wie der Text; im Verlauf und im Textteil
  bleibt der Satz stehen. **Hinaus geht das Bild in der Mail selbst** (`mailbox._mime`, `cid:`), nicht als Adresse, denn Outlook
  hält Bilder von aussen zurück; das ERP zeigt es über `/api/v1/mail/picture/…`. Die Datei liegt in `backend/app/assets/mail`
  · **ein Bild mit Knopf** (`mail_layout.TILES`): «[Kachel: Heukran]», «[Kachel: Fahrmischer]» oder «[Kachel: Hallenkran]» allein auf
  einem Absatz zeigt das Bild, daneben einen Satz und einen Knopf auf die Startseite; der Textteil nennt Satz und Adresse (nur deutsch)
  · **neben der Unterschrift ein Bild** (250 × 50, gleich hoch und gleich schräg wie das Zeichen) als einzige Werbefläche
  (heute die Nachfolge HS Steiner → INEXXIO; **der Titel steht im Bild**, je Sprache – Gmail kehrt im dunklen Modus
  Schriftfarben um, Bilder nicht) · beide rutschen am Handy von selbst untereinander (`mail_layout._pair`)
  · unter der Karte **eine ruhige Zeile**, alles grau: am Rand links INEXXIO, rechts «ehemals HS Steiner»
  (`mail_layout.MARK` · `FORMER`; ein mittleres Grau, lesbar auf hell und dunkel, ein Klick führt zur Website), dazwischen Kranbau | Fahrzeugbau |
  Service und darunter Gesellschaft, Anschrift, Website (am Handy unter den Logos; die E-Mail steht nur in der Unterschrift; beim Newsletter der Abmeldelink). Outlook am PC bekommt feste 600 px und kein verstecktes Bild
  (`<!--[if mso]>`), Arial und einen Knopf mit Rand. **Der Textteil sagt dasselbe wie das HTML**: Gruss, wie der Mensch ihn liess
  (`closing_of`), und beim Newsletter der Abmeldelink. Gruss und Bild stehen EINMAL in
  `website/src/config/inquiry.mjs` (`letter`, in jeder Sprache), die Bilder erzeugt
  `website/scripts/make-assets.mjs --mail` nach
  `frontend/public/mail/`; Links öffnen ein neues Fenster, Radius 4 px. Was
  im Verlauf steht, ist Wort für Wort, was hinausging (`messages.html`). Antworten nennen den
  ganzen Faden (`References`); Zitate trennt das Abholen vom Text – **wo das Mailprogramm sie
  markiert** (HTML-Teil: Gmail `gmail_quote`, Outlook `divRplyFwdMsg`, Apple `blockquote
  type=cite` …, `mail_parse.QUOTE_CLASSES` · `QUOTE_STOPS`), sonst an ihren Mustern im Text
  (`mail_parse._QUOTE`; gesucht in einer kurzen Fassung – je Zeile Anfang und Ende –, damit auch eine sehr lange Mail schnell
  gelesen ist, geteilt wird der ganze Text) – und **behält sie**: das Zitat steht in `messages.quote` (Migration 193,
  `mail_parse.text_and_quote`), an der Mail zugeklappt hinter «···» (mit der Signatur), und die KI liest
  es mit (im Verlauf) – bei einer Weiterleitung steht dort die eigentliche Sache;
  eine Grussformel-Erkennung (`domain/communication.is_greeting`). **Ein Unterzeichner**
  für jede Mail (`mail_layout.as_signer`: der Name; im «Von» «Name | INEXXIO», eine automatische Mail nur «INEXXIO»,
  `sender_name`). **Die Eingangsbestätigung** grüsst
  mit dem Namen aus dem Formular, aber nur, wenn er wie ein Name aussieht (`inquiry.salutation_name`:
  Buchstaben, Bindestrich, Apostroph, höchstens 4 Wörter und 40 Zeichen) – sonst «Guten Tag». **Das Bild der Unterschrift
  gehört zum Namen** (U123, 50 px in der Schräge, Ecken 3 px, durchsichtiger Grund; die Form steckt im Bild, also überall gleich):
  - **Unterschreibt ein Mensch**, sein Foto, aus dem persönlichen Postfach wie aus dem der Gesellschaft: eine eigene Kopie seines
    Google-Profilbilds (`services/portrait`), ausgeliefert unter `/api/v1/mail/portrait/<Name>.png`. Der Takt holt sie (`portrait`), das
    Senden nie; bis sie da ist, steht das Zeichen. Googles Buchstabenkachel gilt nicht als Foto, ein Firmenlogo schon.
  - **Das Foto pflegt die Person bei Google**; setzen kann es das ERP dort nicht, am Postfach steht der Link «Profilbild bei Google».
    Wer sein Postfach verbunden hat, dessen Konto fragt der Takt nach dem Bild (`mailbox.picture_url`), sonst gilt das der Anmeldung.
    Ein neues Foto ist eine neue Adresse, alte Mails behalten ihres. Wer nicht mehr zum Personal gehört, dessen Fotos löscht der Takt, die
    alten Mails zeigen danach das Zeichen (Zwischenspeicher bis zu einem Tag).
  - **Unterschreibt die Firma** (automatisch) oder fehlt ein Foto: das Zeichen von INEXXIO weiss auf Rot (`mail_layout.SIGNET`), ein GIF: einmal
    bewegt, unter einer Sekunde, erstes Bild = fertiges Bild (mehr zeigt das klassische Outlook nicht); `make-assets.mjs --mail`.
  - Das Bild **neben dem Absender** in Gmail setzt Google, nie die Mail (`docs/gmail-setup.md`).
- **Drei Versandarten einer E-Mail** (`domain/communication.DELIVERIES`): **Mail** (An/Cc
  sehen einander, Bcc bleibt Bcc) · **Rundschreiben** (Information an mehrere: je Person
  eine eigene Nachricht mit Anrede, im «An» nur sie) · **Newsletter** (ebenso, aber nur an
  Angemeldete, mit Abmeldelink im Fuss und `List-Unsubscribe`-Kopf). Rundschreiben und
  Newsletter sind **je Empfänger eine Nachricht** (`messages.group_id` → die erste,
  `messages.newsletter`) – im Verlauf steht, was hinausging; der Verlauf zeigt die Gruppe
  einmal («an 23»). Hinaus gehen sie im Takt (`mailbox.send_due`, 20 je Lauf, alle 5 Minuten);
  ein Newsletter prüft die Einwilligung beim Senden noch einmal. Die Empfänger wählt heute
  der Mensch von Hand (`MessageIn.to` = Liste von Personen, kein Filter); eine Auswahl per
  KI setzt später genau dort an. **Die Leiste hat drei Arten** (Mail · Anruf · Intern); stehen
  zwei oder mehr im «An» einer neuen Mail, fragt dieselbe Eingabe in der Zeile **«Versand»**:
  «Alle sehen einander» · «Jede Person einzeln» (Rundschreiben), dazu «Als Newsletter» –
  keine eigene Maske; Anrede und Newsletter-Fuss fest sichtbar. **Nur ein Modus**: eine Mail
  geht hinaus oder wartet auf ihr Postfach («nur erfassen» gibt es nicht; ohne verbundenes
  Postfach bietet die Eingabe keine E-Mail an). **Gruss und Unterschrift stehen im Entwurf**
  (Senden U20, Entscheid 12): der Gruss des Postfachs vorbelegt und änderbar (`MessageIn.closing`,
  leer = keiner; `mail_layout.greeting_of`), darunter grau die Unterschrift aus den Stammdaten
  (`ChannelOut.closing` · `signature`); **«Vorschau»** zeigt die Mail selbst
  (`POST /erp/messages/preview`: dieselbe Anlage, zurückgerollt), ein Papier darunter. In der Zeile
  «Dokumente» bietet die Auswahl ein vertrauliches nur an, wenn jeder Empfänger im Schloss steht;
  «Neues ablegen» öffnet den Entwurf eines Dokuments an der Person.
- **Newsletter «Post von INEXXIO»** (`domain/newsletter.py`, `services/newsletter.py`,
  `routers/newsletter.py`): **Einwilligung ist ein Nachweis** (`newsletter_consents`,
  append-only, Quelle + Wortlaut + Zeitpunkt); angemeldet = jüngste Zeile, **zwei
  Zustände**. Double Opt-in über eine Mail mit einem Knopf, immer an eine Person (in ihrem
  Verlauf); nur das Konto meldet direkt an (Adresse bestätigt). **Das ERP meldet niemanden an** – es schickt die Bitte, oder es meldet ab.
  Links signiert an einer Stelle (`core/signed`, Schlüssel `LINK_SECRET`; der frühere aus
  `database_url` gilt nur für Newsletter-Links; fehlt `LINK_SECRET`, lassen sich Claude und Postfächer nicht verbinden); Bestätigungs- und Abmeldeseite mit Knopf (gegen Link-Scanner),
  One-Click nach RFC 8058. Anmeldestellen:
  Häkchen im Anfrage-Formular (nie vorausgewählt; nur dann bittet die Eingangsbestätigung um
  den Klick – ohne Häkchen keine Einladung, Rechtsprüfung November 2026; das Formular geht
  durch die Spam-Prüfung), Konto, Bitte aus dem ERP. **Eine Anmeldeseite auf der Website gibt
  es nicht** (16.12.2026: Bots trugen fremde Adressen ein, jede bekam eine Mail, `docs/attic.md`);
  `/newsletter` leitet auf die Startseite, Links in Bitten an eine blosse Adresse sagen «abgelaufen».
  Die Website trägt nur noch die Ziele der Links (`/newsletter/bestaetigt` · `/abgemeldet`).
  Wörter: `website/src/config/newsletter.mjs`.
- **Kontaktformular der Website** → offene Nachricht im ERP (`services/inquiry`), siehe
  «Website».
