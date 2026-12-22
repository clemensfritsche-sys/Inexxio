"""►►► **MWST: Ort der Leistung und Steuercode – rein** (E5 Runde 2, Teil G). ◄◄◄

Soll: ``docs/konzept/neubau/mwst-ort-und-codes.md`` (Gremium 20.12.2026) mit den Entscheiden des Inhabers
(``e5-runde2-entscheide.md`` §H). Keine Datenbank: was die Regel braucht, bekommt sie als ``Place`` (die
Angaben des Auftrags) und die Arten seiner Positionen.

* **Zwei Arten in der Bedienung, drei im Code** (``KINDS``, R1 Korrekturen, Inhaber 20.12.2026): Ware ·
  Arbeit. Im Inland (Lieferadresse **und** Sitz) ist das alles – dort ergeben alle Arbeiten dieselben Codes.
  Nur mit Bezug zum Ausland fragt eine Arbeit **«Wo und woran?»** (``WHERE``): bei uns an einer Maschine oder
  einem Fahrzeug (``work``/``workshop``) · beim Kunden an einer Maschine oder Anlage (``work``/``site``) – beides
  Arbeit an einem Gegenstand, eine Lieferung (MWSTG Art. 3 Bst. d Ziff. 2) – · nur Planung, Beratung, Schulung
  (``service``, Art. 8). Fehlt die Antwort, hält das Papier mit Satz am Feld (``where_problem``). Spesen, Reise und
  Transport folgen der Hauptleistung (Art. 19 Abs. 4) – man erfasst sie mit deren Art.
* **Inland** = Schweiz, Liechtenstein und Büsingen (PLZ 78266) – ``inland``.
* ``decide`` – **die Entscheidungstabelle als EINE Funktion**: je Position die wählbaren Codes (der erste ist der
  Vorschlag; ausser im Inland steht genau einer fest) und, wo kein Papier gehen darf, der Halt mit Satz und Feld.
  Wo der Mensch wählen muss (**Montage ausserhalb der Schweiz**: «nur aufstellen, anschliessen, Probelauf» →
  ``export`` · «eingebaut, angepasst oder Abnahme vor Ort» → ``abroad``), ist es eine Pflichtwahl ohne Vorgabe
  am Auftrag (``ASSEMBLY``), und sie gilt für alle Waren und Arbeiten des Auftrags.
* **Halt «Registrierung DE/AT nötig»** (``register``, Aufgabe ``money-register``): Privatkunde in DE/AT mit
  Lieferung im Ausland (Arbeit beim Kunden, Werklieferung) und DDP mit Ware nach DE/AT. Halt ohne Registrierung:
  ein Unternehmer in AT ohne UID.
* ``notes`` – was ausser dem Pflichtsatz des Codes auf das Papier gehört; ``hints`` – was der Mensch wissen muss
  (Ausfuhrnachweis, EXW, 48-h-Regel, Unternehmerbescheinigung DE).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

#: Die Arten einer Position – Schlüssel → Wort (``voucher_lines.kind``). In der Bedienung gibt es nur «Ware» und
#: «Arbeit»; ``service`` ist eine Arbeit, die nur plant, berät oder schult (die Antwort auf «Wo und woran?»).
GOODS, WORK, SERVICE = "goods", "work", "service"
KINDS: dict[str, str] = {GOODS: "Ware", WORK: "Arbeit", SERVICE: "Arbeit: nur Planung, Beratung, Schulung"}

#: ►► **Der Ort der Arbeit** (``voucher_lines.work_place``) – nur bei ``work``; Pflicht erst mit Bezug zum Ausland
#: (``where_problem``). ◄◄ Beim Kunden heisst: im Land der Lieferadresse des Auftrags.
WORKSHOP, SITE = "workshop", "site"
WORK_PLACES: dict[str, str] = {WORKSHOP: "bei INEXXIO", SITE: "beim Kunden"}

#: ►►► **«Wo und woran?» – die Frage an eine Arbeit mit Bezug zum Ausland** (Antwort → Art, Ort der Arbeit). ◄◄◄
#: Schlüssel = der Ort bzw. ``service``; Wort und die Hilfe (ⓘ).
WHERE_QUESTION = "Wo und woran?"
WHERE: dict[str, tuple[str, str]] = {
    WORKSHOP: ("bei uns, an einer Maschine oder einem Fahrzeug", "Service, Reparatur, Prüfung, Umbau bei INEXXIO."),
    SITE: ("beim Kunden, an einer Maschine oder Anlage", "Service, Reparatur, Prüfung, Montage vor Ort."),
    SERVICE: ("nur Planung, Beratung, Schulung", "Engineering, Pläne, Beratung, Schulung – ohne Arbeit an "
                                                  "einem Gegenstand."),
}

#: ►► **Die Montage ausserhalb der Schweiz** (``vouchers.assembly``) – Pflichtwahl ohne Vorgabe, sobald der
#: Auftrag Ware hat und Arbeit beim Kunden im Ausland (MWST-Info 06 Ziff. 2.3, 3.1, 3.3). ◄◄
ATTACH, INSTALL = "attach", "install"
ASSEMBLY: dict[str, str] = {ATTACH: "nur aufstellen, anschliessen, Probelauf",
                            INSTALL: "eingebaut, angepasst oder Abnahme vor Ort"}

#: Die Codes, um die es hier geht (Wörter und Sätze in ``domain/money.CODES``).
NORMAL, REDUCED, LODGING = "normal", "reduced", "lodging"
#: ►► E15 (R73): die **Vermietung** eines Betriebsmittels – der Normalsatz, eigener Code für Vermerk und Regeln (nur im
#: Inland, Zahlungsfrist über 0, keine Eigentumswahl). ◄◄
RENT = "rent"
EXPORT, ABROAD, REVERSE, OUTSIDE = "export", "abroad", "reverse", "outside"
#: Was im Inland wählbar ist – die drei Sätze wie bisher (das Gremium nennt die Beherbergung «nicht
#: angeboten»; sie bleibt wählbar, bis der Inhaber sie wegnimmt – eine bestehende Position soll nicht still
#: ungültig werden).
DOMESTIC: tuple[str, ...] = (NORMAL, REDUCED, LODGING)

#: Das Inland der Schweizer MWST (MWSTG Art. 3 Bst. a) – dazu die Gemeinde Büsingen.
HOME_COUNTRIES = frozenset({"CH", "LI"})
BUESINGEN = ("DE", "78266")
#: Wo INEXXIO sich registrieren müsste, statt zu verrechnen (Inhaber 20.12.2026, §H 3).
REGISTER_COUNTRIES = frozenset({"DE", "AT"})
#: Die Lieferbedingung, die die Einfuhr in DE/AT zu unserer macht.
DDP, EXW = "DDP", "EXW"

#: ►► **Die Sätze der Halte und Hinweise** – eine Stelle. ◄◄
NEED_WHERE = ("Wo und woran wird gearbeitet? Der Auftrag hat Bezug zum Ausland – wählen: "
              + " oder ".join(f"«{w}»" for w, _ in WHERE.values()) + ".")
NEED_ASSEMBLY = ("Montage im Ausland: wählen, ob nur aufgestellt, angeschlossen und probegelaufen wird "
                 "(Ausfuhr) oder ob eingebaut, angepasst oder vor Ort abgenommen wird (Lieferung im Ausland) – "
                 "die Wahl gilt für alle Waren und Arbeiten des Auftrags.")
REGISTER_PRIVATE = ("Registrierung {country} nötig: eine Lieferung im Ausland an eine Privatperson in {country} "
                    "müsste INEXXIO dort selbst versteuern – so wird kein Papier gestellt.")
REGISTER_DDP = ("Registrierung {country} nötig: mit DDP wäre INEXXIO Einführerin in {country} und schuldete dort "
                "die Einfuhrsteuer – DAP statt DDP vereinbaren.")
NEED_UID = ("Für eine Lieferung oder Arbeit an ein Unternehmen in Österreich steht seine UID auf dem "
            "Papier (§ 11 Abs. 1a UStG AT) – zuerst die UID der Firma erfassen.")
NOTE_SHIFT = "Steuerschuldnerschaft des Leistungsempfängers"
HINT_PROOF = ("Ausfuhr: ohne Ausfuhrnachweis schuldet INEXXIO die MWST von 8.1 % im Hundert (8.1/108.1) – "
              "die Veranlagungsverfügung Export im Feld «Ausfuhrnachweis» ablegen. Fehlt sie, beim Spediteur "
              "nachfragen: spätestens 60 Tage nach der Ausfuhr, danach geht es beim Zoll nicht mehr. Kommt eine "
              "XML-Datei dazu, sie mit ablegen – sie ist das Original.")
NEED_INCOTERM = ("Mit Ausfuhr braucht das Papier eine Lieferbedingung mit Ort (z. B. DAP Konstanz) – Spediteur "
                 "und Zoll lesen sie.")
NEED_INCOTERM_PLACE = "Die Lieferbedingung braucht ihren benannten Ort (z. B. «DAP Konstanz»)."
HINT_EXW = "Ab Werk (EXW): Kopie der Ausfuhrverfügung anfordern – INEXXIO als Versender."
HINT_48H = ("Arbeit bei INEXXIO, danach ausgeführt: steuerfrei nur bei direkter Ausfuhr – auf eigenen "
            "Rädern innert 48 Stunden nach der Übergabe (MWST-Info 04 Ziff. 8.2.2.3); der Ausfuhrnachweis ist Pflicht.")
HINT_DE = ("Lieferung im Ausland an ein Unternehmen in Deutschland: Steuernummer oder Unternehmerbescheinigung "
           "des Kunden einholen (§ 13b UStG).")


@dataclass(frozen=True)
class Place:
    """Die Angaben des Auftrags, aus denen der Ort folgt – Lieferadresse (Land, PLZ), Sitz bzw. Wohnort des
    Empfängers (Land, PLZ), für die Firma oder privat (``orders.business``), die UID, die Lieferbedingung und
    die Wahl der Montage."""

    delivery_country: Optional[str] = None
    delivery_zip: Optional[str] = None
    seat_country: Optional[str] = None
    seat_zip: Optional[str] = None
    business: bool = False
    uid: Optional[str] = None
    incoterm: Optional[str] = None
    assembly: Optional[str] = None
    #: Der benannte Ort der Lieferbedingung (E5b-2: Pflicht mit Ausfuhr, ``incoterm_problem``).
    incoterm_place: Optional[str] = None


@dataclass(frozen=True)
class Decision:
    """Was an einer Position gilt: die wählbaren Codes (der erste ist der Vorschlag) und, wenn kein Papier
    gehen darf, der Halt (Satz, Feld) – ``register``: es bräuchte eine Registrierung in DE/AT."""

    codes: tuple[str, ...]
    halt: Optional[str] = None
    field: Optional[str] = None
    register: bool = False


def _country(value: Optional[str]) -> str:
    return (value or "").strip().upper()


def inland(country: Optional[str], zip_code: Optional[str] = None) -> bool:
    """►► **Im Inland der Schweizer MWST?** – CH, LI und Büsingen (DE 78266). Ohne Land: ja – eine unbekannte
    Anschrift macht niemanden zum Exporteur. ◄◄"""
    code = _country(country)
    if not code or code in HOME_COUNTRIES:
        return True
    return (code, (zip_code or "").strip()) == BUESINGEN


def foreign(place: Place) -> bool:
    """►► **Bezug zum Ausland?** – Lieferadresse oder Sitz ausserhalb des Inlands. Nur dann fragt eine Arbeit
    «Wo und woran?». ◄◄"""
    return not inland(place.delivery_country, place.delivery_zip) or not inland(place.seat_country, place.seat_zip)


def where_problem(kind: str, work_place: Optional[str], place: Place) -> Optional[str]:
    """►► **Warum eine Arbeit noch nicht verrechnet werden kann** – mit Bezug zum Ausland ohne Antwort auf «Wo
    und woran?»; sonst ``None``. ◄◄"""
    if kind == WORK and work_place is None and foreign(place):
        return NEED_WHERE
    return None


def site_abroad(place: Place, lines: Iterable[tuple[str, Optional[str]]]) -> bool:
    """Gibt es Arbeit beim Kunden ausserhalb des Inlands? ``lines`` = (Art, Ort der Arbeit) je Position."""
    return not inland(place.delivery_country, place.delivery_zip) and any(
        k == WORK and w == SITE for k, w in lines)


def needs_assembly(place: Place, lines: Iterable[tuple[str, Optional[str]]]) -> bool:
    """►► **Gilt die Pflichtwahl «Montage»?** – Ware und Arbeit beim Kunden im Ausland am selben Auftrag. ◄◄"""
    rows = list(lines)
    return site_abroad(place, rows) and any(k == GOODS for k, _ in rows)


def _object_code(place: Place, rows: list[tuple[str, Optional[str]]]) -> Decision:
    """Der Code für Ware und Arbeit an einem Gegenstand im Ausland – für alle gleich (die Wahl der Montage gilt
    für den ganzen Auftrag)."""
    if not site_abroad(place, rows):
        return Decision((EXPORT,))
    if not any(k == GOODS for k, _ in rows):
        return Decision((ABROAD,))
    if place.assembly not in ASSEMBLY:
        return Decision((EXPORT,), halt=NEED_ASSEMBLY, field="assembly")
    return Decision((EXPORT,) if place.assembly == ATTACH else (ABROAD,))


def _halt(place: Place, found: Decision, country: str, *, goods: bool = False) -> Decision:
    """Die Halte nach dem Code: Registrierung DE/AT (privat mit ``abroad``; DDP, sobald Ware nach DE/AT geht –
    gleich mit welchem Code, auch als Werklieferung ``abroad``: die Einfuhr wäre unsere), UID in AT."""
    code = found.codes[0]
    if code == ABROAD and not place.business and country in REGISTER_COUNTRIES:
        return Decision(found.codes, halt=REGISTER_PRIVATE.format(country=country), field="business",
                        register=True)
    if goods and (place.incoterm or "").upper() == DDP and country in REGISTER_COUNTRIES:
        return Decision(found.codes, halt=REGISTER_DDP.format(country=country), field="incoterm",
                        register=True)
    if code in (ABROAD, REVERSE) and place.business and country == "AT" and not (place.uid or "").strip():
        return Decision(found.codes, halt=NEED_UID, field="uid")
    return found


def decide(kind: str, work_place: Optional[str], place: Place,
           lines: Iterable[tuple[str, Optional[str]]]) -> Decision:
    """►►► **Der Code einer Position – die Entscheidungstabelle** (``mwst-ort-und-codes.md``). ◄◄◄

    ``kind``/``work_place`` = die Position, ``lines`` = (Art, Ort der Arbeit) aller Positionen des Auftrags
    (mit dieser). Dienstleistung: Empfänger im Inland → Inland, Unternehmer im Ausland → ``reverse``, privat →
    ``outside``. Ware und Arbeit: Lieferadresse im Inland → Inland (auch Arbeit beim Kunden, Montage in CH, LI,
    Büsingen); sonst ``export`` (Versand, Arbeit bei INEXXIO mit Ausfuhr) – oder mit Arbeit beim Kunden im Ausland
    ``abroad`` bzw. nach der Wahl der Montage. Danach die Halte (``_halt``). Vermieten lässt sich nur eine
    Ware im Inland (E15, R73). Eine Arbeit ohne Ort mit Bezug zum
    Ausland hält am Feld ``work_place`` (``where_problem``) – mit dem Code, den Ware dort hätte."""
    rows = list(lines)
    where = where_problem(kind, work_place, place)
    if where:
        home = inland(place.delivery_country, place.delivery_zip)
        return Decision(DOMESTIC if home else (EXPORT,), halt=where, field="work_place")
    if kind == SERVICE:
        if inland(place.seat_country, place.seat_zip):
            return Decision(DOMESTIC)
        found = Decision((REVERSE,) if place.business else (OUTSIDE,))
        return _halt(place, found, _country(place.seat_country))
    if inland(place.delivery_country, place.delivery_zip):
        return Decision((*DOMESTIC, RENT) if kind == GOODS else DOMESTIC)
    return _halt(place, _object_code(place, rows), _country(place.delivery_country),
                 goods=any(k == GOODS for k, _ in rows))


def order_halt(place: Place, lines: Iterable[tuple[str, Optional[str]]]) -> Optional[Decision]:
    """►► **Der erste Halt des Auftrags** – oder ``None``: über alle Positionen ``decide``; der Halt einer
    Position steht an ihrem Feld ``lines.<i>.work_place`` (``i`` ab 0, in der Reihenfolge der Positionen). ◄◄"""
    rows = list(lines)
    for i, (k, w) in enumerate(rows):
        found = decide(k, w, place, rows)
        if found.halt:
            if found.field == "work_place":
                return Decision(found.codes, halt=found.halt, field=f"lines.{i}.work_place")
            return found
    return None


def notes(codes: Iterable[str], place: Place) -> list[str]:
    """►► **Was ausser dem Pflichtsatz des Codes auf das Papier gehört** – bei ``abroad`` an ein Unternehmen
    in DE/AT «Steuerschuldnerschaft des Leistungsempfängers» (§ 14a Abs. 5 UStG DE; § 19 Abs. 1 UStG AT); die
    UID steht in den Angaben («Ihre UID»). ◄◄"""
    country = _country(place.delivery_country)
    if ABROAD in set(codes) and place.business and country in REGISTER_COUNTRIES:
        return [NOTE_SHIFT]
    return []


def hints(codes: Iterable[str], place: Place, lines: Iterable[tuple[str, Optional[str]]]) -> list[str]:
    """►► **Was der Mensch wissen muss** – nie ein Halt: Ausfuhrnachweis (und EXW), die 48-h-Regel bei Arbeit
    bei INEXXIO mit Ausfuhr, die Unternehmerbescheinigung in DE. ◄◄"""
    found, rows = set(codes), list(lines)
    out: list[str] = []
    if EXPORT in found:
        out.append(HINT_PROOF)
        if (place.incoterm or "").upper() == EXW:
            out.append(HINT_EXW)
        if any(k == WORK and w == WORKSHOP for k, w in rows):
            out.append(HINT_48H)
    if ABROAD in found and place.business and _country(place.delivery_country) == "DE":
        out.append(HINT_DE)
    return out


def work_place_problem(kind: str, work_place: Optional[str]) -> Optional[str]:
    """Warum der Ort der Arbeit nicht passt – oder ``None``: einer aus ``WORK_PLACES`` und nur bei ``work``
    (leer ist erlaubt; Pflicht wird er erst mit Bezug zum Ausland, ``where_problem``)."""
    if work_place is not None and work_place not in WORK_PLACES:
        return ("Der Ort der Arbeit ist " + " oder ".join(f"«{w}»" for w in WORK_PLACES.values()) + ".")
    if kind != WORK and work_place is not None:
        return "Einen Ort der Arbeit gibt es nur bei einer Arbeit an einem Gegenstand."
    return None


def assembly_problem(value: Optional[str]) -> Optional[str]:
    """Warum die Wahl der Montage nicht passt – oder ``None`` (leer ist erlaubt: noch nicht gewählt)."""
    if value is not None and value not in ASSEMBLY:
        return (f"«{value}» ist keine Wahl der Montage. Möglich: "
                + ", ".join(f"{k} ({w})" for k, w in ASSEMBLY.items()) + ".")
    return None


def incoterm_problem(place: Place, codes: Iterable[str]) -> Optional[tuple[str, str]]:
    """►► **Lieferbedingung mit Ort – Pflicht, sobald eine Position ``export`` trägt** (E5b-2, A3) – (Feld, Satz)
    oder ``None``: ohne Klausel am Feld ``incoterm``, ohne benannten Ort am Feld ``incoterm_place``. EXW behält
    seinen Hinweis (``hints``). ◄◄"""
    if EXPORT not in set(codes):
        return None
    if not (place.incoterm or "").strip():
        return "incoterm", NEED_INCOTERM
    if not (place.incoterm_place or "").strip():
        return "incoterm_place", NEED_INCOTERM_PLACE
    return None

