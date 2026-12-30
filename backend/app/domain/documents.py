"""►►► **Das Dokument als Regel – ohne Datenbank.** ◄◄◄

Neun Regeln tragen alles (``docs/dokumente.md``). Hier steht, was davon ohne Datenbank
gilt: woher ein Dokument kommen kann, welche Pflichtfelder es gibt, wie ein Teil eines
Datensatzes heisst und wie der Zustand aus den Fakten folgt.

**An der Art hängt nichts.** Sie ist freier Text; keine Regel fragt sie ab.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Optional

from . import document_states as ds
from .errors import Invalid

#: Woher ein Dokument kam – nur Auskunft. Jede Quelle endet in derselben Freigabe.
SOURCES: dict[str, str] = {
    "file": "Datei",
    "scan": "Scan",
    "compose": "Verfasst",
    "mail": "Mail",
    "form": "Kontaktformular",
    "pay": "Lohn",
    "books": "Buchhaltung",
    "vat": "MWST",
    "invoice": "Rechnung",
    "payment": "Zahlung",
    "bank": "Bankdatei",
    "offer": "Offerte",
    "onshape": "Onshape",
    "piece": "Stück",
    "order": "Auftrag",
}

#: ►►► **Die Pflichtfelder** – eine Referenz, die ihr Datensatz braucht. ◄◄◄ Sie hat auf der
#: Dokumentseite ein Schloss statt ×: geändert wird sie nur dort, wo das Feld steht, und
#: leer wird sie nie (Regel 6). Schlüssel → was auf dem Schloss steht.
FIELDS: dict[str, str] = {
    "time.proof": "Nachweis einer Absenz",
    "company.agb": "AGB der Gesellschaft",
    "company.privacy": "Datenschutzerklärung der Gesellschaft",
    "staff.contract": "Arbeitsvertrag",
    "staff.permit": "Ausländerausweis",
    "staff.allowance": "Verfügung der Familienzulage",
    "staff.registration": "Anmeldung EO bzw. Unfallmeldung",
    "staff.notice": "Kündigung bzw. Aufhebungsvertrag",
    "staff.uvg": "Abredeversicherung",
    "staff.reference": "Arbeitszeugnis",
    "pay.expense": "Spesenquittung",
    "pay.slip": "Lohnabrechnung",
    "pay.file": "Zahlungsdatei der Löhne",
    # E7 (Tor T11): der Zahlungsauftrag für die zweite Person – mit ihrer Unterschrift entsteht die Datei
    "pay.order": "Zahlungsauftrag der Löhne",
    "pay.qst": "Quellensteuer-Abrechnung",
    "pay.certificate": "Lohnausweis",
    "pay.year": "Jahresliste des Lohns",
    "company.qst_tariff": "Quellensteuer-Tarifdatei",
    # Buchhaltung 1b: die Datei der MWST-Abrechnung an der Gesellschaft (Teil ``vat:2027-Q1-<n>``) – eingefroren
    "vat.return": "MWST-Abrechnung",
    # Buchhaltung 4: das Inventar und die Jahresrechnung (Teile ``books:inventory-<Jahr>-<n>`` · ``books:year-<Jahr>-<n>``)
    "books.inventory": "Inventar",
    "books.year": "Jahresrechnung",
    # Neubau E2: das Rechnungspapier am Auftrag (nie abgelöst, nie gelöscht – R60, R71)
    "money.invoice": "Rechnung",
    # Neubau E3: die Quittung einer Vorauszahlung (R65) – eingefroren wie die Rechnung
    "money.receipt": "Quittung",
    # Neubau E4: die Offerte am Auftrag – eine neue löst die alte ab, eine angenommene ist eingefroren
    "money.offer": "Offerte",
    # Neubau E5a: die Gutschrift zu einer Rechnung und die Mahnung – eingefroren wie die Rechnung (R60);
    # der Zahlungsbefehl einer Betreibung legt ein Mensch ab (Teil ``money:collect-<Rechnungsnr>``)
    "money.credit": "Gutschrift",
    "money.reminder": "Mahnung",
    "money.collection": "Betreibung",
    # E5 Runde 2 G: der Ausfuhrnachweis (Veranlagungsverfügung Export) am Auftrag mit Ausfuhr
    "money.export_proof": "Ausfuhrnachweis",
    # E6-1: die Lieferantenrechnung am Auftrag bzw. an der Gesellschaft – gesetzt nur durch das Buchen (Teil
    # ``money:bill-<Journalnr>``), danach eingefroren wie jedes Papier eines Geldereignisses
    "money.bill": "Lieferantenrechnung",
    # E6-2: die Veranlagungsverfügung der Einfuhr – gesetzt nur durch das Buchen der Einfuhr (Teil
    # ``money:import-<Journalnr>``), danach eingefroren
    "money.import": "Veranlagungsverfügung Einfuhr",
    # E8: das 3D-Modell (STEP) je Artikel-Fassung (Teil ``article:<n>``, gesetzt nur durch die Freigabe, danach
    # eingefroren)
    "article.step": "3D-Modell einer Fassung",
    # Die weiteren Unterlagen einer Artikel-Fassung (Teil ``article:<n>-<Objektnummer>``) – ebenso gesetzt nur durch die
    # Freigabe und danach eingefroren
    "article.file": "Unterlage einer Fassung",
    # Produkte, Stufe 1: die Bilder eines Teils auf der Website (Teil ``article:frei`` · ``article:masse`` · ``article:eingebaut``)
    "article.picture": "Bild auf der Website",
    # Produkte, Stufe 3: die Anleitung, die der QR am Schild offen zeigt – am Artikel oder am Stück (``services/device``)
    "device.manual": "Anleitung für die Geräteseite",
    # E9: das Zeugnis eines Stücks (R12, nach der Rückverfolgung) und der Auftrag zum Verschrotten für die zweite
    # Person (T12, Teil ``piece:scrap-<n>``)
    "piece.certificate": "Zeugnis",
    "piece.scrap": "Auftrag zum Verschrotten",
    # E13: die Papiere des Schlusses – gesetzt nur durch das ERP (Lieferschein und Prüfprotokoll am Auftrag, Teil
    # ``order:delivery-<n>`` · ``order:protocol-<n>``; die Konformitätserklärung am Stück, ``piece:conformity-<n>``)
    "order.delivery": "Lieferschein",
    "order.protocol": "Prüfprotokoll",
    "piece.conformity": "Konformitätserklärung",
}

#: Ein Teil ohne eigene Seite: ``time:<id>`` (Absenz) · ``staff:<…>`` (Anstellung und
#: Personalangaben einer Person: ``staff:<Id des Vertrags>``, ``staff:permit``,
#: ``staff:allowance-<Kind>``, die Anmeldung einer Absenz ``staff:eo-<Id>`` · ``staff:suva-<Id>``, beim
#: Austritt ``staff:notice`` · ``staff:uvg`` · ``staff:reference`` · die Abmeldungen ``staff:pk-out`` ·
#: ``staff:fak-out`` · ``staff:suva-<Id>-out``) ·
#: ``pay:<…>`` (Lohn: an der Person ``pay:2027-01``, der Lohnausweis ``pay:2027``, eine Spesenquittung
#: ``pay:expense-<…>``, an der Gesellschaft die Zahlungsdatei ``pay:2027-01``, die Quellensteuer
#: ``pay:qst-SG-2027-Q1`` und die Jahreslisten ``pay:2027-ahv`` · ``-suva`` · ``-pk``) ·
#: ``qst:<Kanton>-<Jahr>`` (Tarifdatei der Quellensteuer an der Gesellschaft) ·
#: ``money:<Art>-<Nummer>`` (E4: eine Anzahlungs- oder Teilrechnung im Feld ``money.invoice`` am Auftrag,
#: ``money:deposit-100000123`` – die Schlussrechnung steht ohne Teil; je Quittung ``money:receipt-<Nummer>``
#: im Feld ``money.receipt``; E5a: ``money:credit-<Nummer>`` im Feld ``money.credit``, die Rechnung
#: «Stornogebühr» ``money:fee-<Nummer>``, die Mahnung ``money:reminder-<Rechnungsnr>-<Stufe>`` im Feld
#: ``money.reminder``, der Zahlungsbefehl ``money:collect-<Rechnungsnr>`` im Feld ``money.collection``; E6-1: die
#: Lieferantenrechnung ``money:bill-<Journalnr>`` im Feld ``money.bill``; E6-2: die Einfuhr
#: ``money:import-<Journalnr>`` im Feld ``money.import``) · ``piece:scrap-<n>`` (E9: der Auftrag zum Verschrotten) ·
#: ``vat:<Quartal>-<n>`` (die Datei einer MWST-Abrechnung an der Gesellschaft) · ``books:plan-<n>`` (der Kontenplan) · ``books:inventory-…`` · ``books:year-…`` (Inventar, Jahresrechnung) · E13: ``order:delivery-<n>`` · ``order:protocol-<n>`` (Lieferschein, Prüfprotokoll) · ``piece:conformity-<n>``.
PART = re.compile(r"^(time|staff|pay|qst|vat|books|money|article|piece|order):[0-9A-Za-z\-]{1,48}$")

#: Teile, die nur die Person selbst und der Admin sehen (``services/access``) – an einer
#: Gesellschaft heisst das: nur der Admin.
PRIVATE_PARTS = ("time", "staff", "pay", "qst", "vat", "books")
#: ►► **Die eine Ausnahme**: den Zahlungsauftrag der Löhne (``pay:2027-01-order-1``) sieht auch, wer in seinem **Schloss** steht – die
#: zweite Person unterschreibt, was sie liest, ohne Admin zu sein (Tor T11). Kein anderes Papier des Lohns, auch nicht mit Schloss. ◄◄
SIGNED_PART = r"^pay:[0-9]{4}-[0-9]{2}-order-[0-9]+$"

ART_MAX, NAME_MAX, REASON_MAX = 80, 200, 300


def clean(value: object, limit: int) -> str:
    """Ein Feld, wie es gespeichert wird: getrimmt, ohne Zeilenumbruch, gekürzt."""
    return " ".join(str(value or "").split())[:limit]


#: ►► **Die Angaben eines Dokuments** (``facts``) – ein JSON-Objekt, höchstens so gross. ◄◄
#: Das Lesen der KI liefert höchstens 80 Angaben à 80 + 300 Zeichen; mehr nimmt niemand an.
FACTS_MAX_BYTES = 64 * 1024


def clean_facts(value: Any) -> Optional[dict]:
    """**Die Angaben, wie sie gespeichert werden** – ein Objekt (Bezeichnung → Wert) oder nichts.
    Eine Liste, ein Text oder ein übergrosses Objekt wird abgewiesen: die Dokumentseite liest
    sie als Objekt, und was einmal gespeichert ist, bleibt."""
    if value is None or value == {}:
        return None
    if not isinstance(value, dict):
        raise Invalid("Die Angaben eines Dokuments sind Bezeichnung und Wert – keine Liste, kein Text.",
                      field="facts")
    if len(json.dumps(value, ensure_ascii=False).encode("utf-8")) > FACTS_MAX_BYTES:
        raise Invalid(f"Die Angaben eines Dokuments sind zu gross (höchstens {FACTS_MAX_BYTES // 1024} KB).",
                      field="facts")
    return value


def part_kind(part: str | None) -> str | None:
    return part.split(":", 1)[0] if part else None


@dataclass(frozen=True)
class Facts:
    """Was den Zustand bestimmt – mehr nicht."""

    deleted: bool
    requested: int     # verlangte Unterschriften
    signed: int
    declined: int
    #: Hängt es an einem anderen Dokument (abgelöst durch einen Scan, Anlage)? Dann wartet es
    #: auf niemanden mehr – offene Bitten zählen nicht.
    hangs: bool = False
    #: Blöcke auf dem Papier, um die noch niemand gebeten wurde.
    open: int = 0


def status(f: Facts) -> str:
    """►►► **Der Zustand – abgeleitet, nie gespeichert.** ◄◄◄ Freigegeben ist ein Dokument erst,
    wenn alle verlangten Unterschriften da sind (Regel 7) – verlangt ist auch ein Block auf dem Papier, um den noch
    niemand gebeten wurde."""
    if f.deleted:
        return ds.GELOESCHT
    if f.declined:
        return ds.ABGELEHNT
    if f.signed < f.requested and not f.hangs:
        return ds.UNTERSCHRIFT_ANGEFRAGT
    if f.open and not f.hangs:
        return ds.UNTERSCHRIFT_OFFEN
    return ds.FREIGEGEBEN
