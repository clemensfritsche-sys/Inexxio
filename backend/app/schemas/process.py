"""Vorlage, Fassung, Auftrag – was hinein- und herausgeht (``services/templates`` · ``versions`` ·
``orders``; Neubau E2). Jedes Feld sagt selbst, was es braucht (Leitbild «Das Feld erklärt sich»)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from ..domain import order_states
from ..domain import template as tpl
from .common import NamedRef
from .money import LineIn

_NAME = "Der Name der Vorlage, z. B. «Service Regie» (Pflicht, höchstens 200 Zeichen)."
_NR = "Objektnummer (9-stellig)"


# ─── Hinein ──────────────────────────────────────────────────────────────────────────────

class TemplateIn(BaseModel):
    """Eine Vorlage anlegen – noch ohne Fassung."""
    name: str = Field(min_length=1, max_length=200, description=_NAME)


class TemplatePatch(BaseModel):
    """Den Namen einer Vorlage ändern – nur vor der ersten Fassung; was fehlt, bleibt."""
    name: Optional[str] = Field(None, min_length=1, max_length=200, description=(
        _NAME + " Nur vor der ersten Fassung – danach gehört der Name zur Fassung und ändert sich "
        "nur mit einer neuen (`name` beim Freigeben)."))


class VersionIn(BaseModel):
    """Die nächste Fassung einer Vorlage freigeben (Tor T1: Grund und keine Lücke)."""
    content: dict[str, Any] = Field(description=tpl.DESCRIPTION)
    name: Optional[str] = Field(None, max_length=200, description=(
        "Der Name, den die Vorlage mit dieser Fassung trägt (höchstens 200 Zeichen); leer = der "
        "bisherige. Der Name ändert sich nur so – mit einer neuen Fassung."))
    reason: str = Field(max_length=2000, description=(
        "Warum diese Fassung (Pflicht, nicht leer, höchstens 2000 Zeichen), z. B. «Erste Fassung» "
        "oder «Rechnung am Schluss statt keine Rechnung»."))


class RemovalIn(BaseModel):
    """Ein Teil, das aus dem Gerät kommt – eine Entnahme (`use`) oder ein nie erfasstes Teil (`article`)."""
    use: Optional[int] = Field(None, description=(
        "Die Entnahme, die laut ERP im Gerät steckt (`use` aus GET /erp/pieces/{nr}/inside) – oder leer, dann `article`."))
    article: Optional[int] = Field(None, description=(
        f"{_NR} des Artikels eines Teils, das nie erfasst wurde (älteres Gerät) – statt `use`."))
    quantity: Optional[Decimal] = Field(None, gt=0, max_digits=14, decimal_places=3, description=(
        "Wie viel herauskommt, in der Einheit des Artikels; leer = alles, was drinsteckt (bei `article`: 1)."))
    count: Optional[int] = Field(None, ge=1, le=50, description=(
        "Wie viele Stücke (1–50) – nur bei `article`; leer = 1."))


class OrderIn(BaseModel):
    """Einen Auftrag anlegen – Anlegen ist Freigeben (R24)."""
    template: int = Field(description=f"{_NR} der Vorlage, nach der der Auftrag läuft.")
    version: Optional[int] = Field(None, ge=1, description=(
        "Die Fassung n der Vorlage (1, 2, …); leer = die jüngste freigegebene."))
    party: int = Field(description=(
        f"{_NR} der Person, für die der Auftrag ist – immer eine Person, nie eine Firma "
        "(die Firma steht an ihr)."))
    company: Optional[int] = Field(None, description=(
        f"{_NR} der eigenen Gesellschaft, die den Auftrag führt; leer = die Gesellschaft der "
        "handelnden Person (sonst der Betreiber)."))
    title: Optional[str] = Field(None, max_length=200, description=(
        "Der Titel des Auftrags, z. B. «Kran Halle 2 prüfen» (höchstens 200 Zeichen)."))
    not_before: Optional[date] = Field(None, description=(
        "Termin am Start: nicht vor diesem Tag (JJJJ-MM-TT)."))
    due: Optional[date] = Field(None, description=(
        "Termin am Schluss: fertig bis zu diesem Tag (JJJJ-MM-TT), nicht vor «nicht vor»."))
    belongs_to: Optional[int] = Field(None, description=(
        f"{_NR} eines anderen Auftrags, zu dem dieser gehört (leer = keiner)."))
    business: Optional[bool] = Field(None, description=(
        "Bestellt die Person für ihre Firma (true) oder privat (false)? Nur mit Firma wählbar; "
        "leer = für die Firma, wenn die Person einer zugeordnet ist, sonst privat."))
    article: Optional[int] = Field(None, description=(
        f"{_NR} des Artikels, dessen Stücke mit dem Auftrag entstehen – nur, wenn die Vorlage mit "
        "«Neue Stücke» beginnt (dort Pflicht); verlangt sie Geld vorher (Zusage oder Anzahlung), leer: dann entstehen "
        "sie erst danach."))
    count: Optional[int] = Field(None, ge=1, le=500, description=(
        "Wie viele neue Stücke (1–500) – nur mit «Neue Stücke» am Start der Vorlage (dort Pflicht, ausser sie "
        "verlangt Geld vorher)."))
    piece: Optional[int] = Field(None, description=(
        f"{_NR} eines vorhandenen Stücks, das der Auftrag gleich greift – nur, wenn die Vorlage mit «Vorhandene "
        "Stücke» beginnt; leer = später am Auftrag greifen."))
    device: Optional[int] = Field(None, description=(
        f"{_NR} des Stücks (Gerät), aus dem ausgebaut wird – nur, wenn die Vorlage mit «Aus einem Stück» beginnt "
        "(dort Pflicht)."))
    removals: Optional[list[RemovalIn]] = Field(None, max_length=50, description=(
        "Was aus dem Gerät kommt (1–50 Teile) – nur mit «Aus einem Stück» am Start der Vorlage (dort Pflicht)."))
    deadline: Optional[int] = Field(None, description=(
        f"{_NR} des Dokuments, dessen Frist («gültig bis») dieser Auftrag erledigt – solange er läuft, ruht sie; "
        "leer = keine."))
    inquiry: Optional[int] = Field(None, ge=1, description=(
        "Die Nummer der Anfrage der Website (Nachricht), aus der er entsteht – sie steht dann auch am Auftrag, und die "
        "Offerte beantwortet sie; leer = keine."))
    lines: list[LineIn] = Field(default_factory=list, max_length=50, description=(
        "Die Positionen, wenn sie schon feststehen (höchstens 50) – was der Kunde bezahlt, der Reihe nach; leer = "
        "später am Auftrag."))
    currency: Optional[Literal["CHF", "EUR"]] = Field(None, description=(
        "Die Währung der Preise in `lines`: CHF oder EUR. Leer = CHF; steht die Rechnungsanschrift im Euroraum, ist sie "
        "mit Positionen Pflicht."))
    sure: bool = Field(False, description=(
        "Ja, wenn die Rückfrage (409 `ask`: derselbe Auftrag entstand vor wenigen Minuten) beantwortet ist und es wirklich "
        "ein weiterer ist."))


class InquiryLineOut(BaseModel):
    """Eine Position, wie sie im Entwurf steht."""
    kind: str = Field("goods", description="Ware oder Arbeit – änderbar im Entwurf.")
    text: str = Field(description="Die Bezeichnung.")
    quantity: str = Field("1", description="Die Menge.")
    price: str = Field(description="Netto je Einheit in Franken; leer = der Kunde sah keinen festen Preis.")
    article: Optional[int] = Field(None, description="Der Artikel, wenn ein Teil gewählt war.")


class InquiryDraftOut(BaseModel):
    """Der Entwurf eines Auftrags aus einer Anfrage der Website – angelegt ist noch nichts."""
    party: int = Field(description=f"{_NR} der anfragenden Person.")
    title: str = Field(description="Vorschlag für den Titel; leer = keiner.")
    template: Optional[int] = Field(None, description=f"{_NR} der vorgeschlagenen Vorlage; leer = bitte wählen.")
    lines: list[InquiryLineOut] = Field(description="Die Positionen; leer = nur Text.")
    text: str = Field(description="Was der Kunde schrieb und wählte.")


class PartyOrderOut(BaseModel):
    """Ein Auftrag einer Person oder Firma, mit dem, was er kostet und wie er steht."""
    object_id: int = Field(description=f"{_NR} des Auftrags.")
    name: str = Field(description="Sein Titel, sonst der Name der Vorlage.")
    party: NamedRef = Field(description="Die Person, für die er ist.")
    state: str = Field(description="Wie er steht, in Worten.")
    created_at: datetime = Field(description="Wann er entstand.")
    due: Optional[date] = Field(None, description="Fertig bis.")
    currency: Optional[str] = Field(None, description="Die Währung der Preise.")
    lines: list[str] = Field(description="Je Position: Menge, Einheit, Bezeichnung, Preis netto je Einheit.")
    net: Optional[Decimal] = Field(None, description="Das Total netto; leer = noch keine Position.")


class OrderPatch(BaseModel):
    """Titel, Termine oder «für die Firma · privat» ändern; die Fassung ändert sich nie (R24)."""
    title: Optional[str] = Field(None, max_length=200, description=(
        "Der Titel (höchstens 200 Zeichen); leer = keiner."))
    not_before: Optional[date] = Field(None, description=(
        "Termin am Start: nicht vor diesem Tag (JJJJ-MM-TT); null = keiner."))
    due: Optional[date] = Field(None, description=(
        "Termin am Schluss: fertig bis (JJJJ-MM-TT), nicht vor «nicht vor»; null = keiner."))
    business: Optional[bool] = Field(None, description=(
        "Bestellt die Person für ihre Firma (true) oder privat (false)? Nur mit Firma wählbar; "
        "änderbar, solange kein Papier (Offerte, Rechnung, Quittung) freigegeben ist."))
    belongs_to: Optional[int] = Field(None, description=(
        f"{_NR} des Auftrags, zu dem dieser gehört – jederzeit änderbar, nie im Kreis; null = keiner."))


# ─── Heraus ──────────────────────────────────────────────────────────────────────────────

class VersionOut(BaseModel):
    """Eine freigegebene Fassung – eingefroren."""
    n: int = Field(description=(
        "Die Fassung je Vorlage (1, 2, …) – an der Vorlage selbst heisst sie nur so, «Fassung 2»."))
    version_nr: str = Field(description=(
        "Nummer mit Fassung, z. B. «100000123-2» (R4) – so nennt man sie von aussen (Auftrag, Papier)."))
    name: str = Field(description="Der Name, den die Vorlage mit dieser Fassung trägt.")
    reason: str = Field(description="Warum diese Fassung.")
    released_by: Optional[NamedRef] = Field(None, description="Wer sie freigab.")
    released_at: datetime = Field(description="Wann sie freigegeben wurde (UTC).")
    content: dict[str, Any] = Field(description="Der eingefrorene Inhalt (``domain/template``).")
    state: str = Field("valid", description=(
        "Der Zustand (abgeleitet, E11): ``valid`` gilt · ``old`` abgelöst · ``waiting`` wartet auf die zweite Person "
        "(sie ändert eine Prüfung, T9) · ``skipped`` nie gültig."))
    hint: Optional[str] = Field(None, description=(
        "Hinweis: Nach der letzten Prüfung kommt noch ein Schritt, dann geht Sicherheitsrelevantes nur mit Grund hinaus. Sonst leer."))
    second: bool = Field(False, description="Diese Fassung ändert eine Prüfung – eine zweite Person bestätigt (R22).")
    confirmed_by: Optional[NamedRef] = Field(None, description="Wer sie als zweite Person bestätigte.")
    may_confirm: bool = Field(False, description="Ich kann sie jetzt als zweite Person bestätigen.")
    confirm_problem: Optional[str] = Field(None, description=(
        "Warum ich sie nicht bestätigen kann (nur an einer wartenden Fassung)."))


class TemplateOut(BaseModel):
    """Eine Vorlage mit ihren Fassungen und dem Schloss «Fassung freigeben» (R84)."""
    object_id: int = Field(description=f"{_NR} der Vorlage.")
    name: str = Field(description=(
        "Der Name – der ihrer jüngsten Fassung, ohne Fassung der des Entwurfs."))
    rename_problem: Optional[str] = Field(None, description=(
        "Warum sich der Name nicht frei ändern lässt (ab der ersten Fassung: nur mit einer neuen); "
        "leer = frei änderbar."))
    versions: list[VersionOut] = Field(description="Die Fassungen, die erste zuerst.")
    draft: dict[str, Any] = Field(description=(
        "Wovon der nächste Entwurf ausgeht: der Inhalt der jüngsten Fassung, sonst der leere."))
    gaps: list[str] = Field(description="Die Lücken dieses Entwurfs, je ein Satz (Tor T1).")
    may_release: bool = Field(description="Darf ich eine Fassung freigeben (R23)?")
    release_problem: Optional[str] = Field(None, description=(
        "Warum nicht – der Satz des Schlosses (Recht oder erste Lücke); leer = frei, es fehlt "
        "höchstens der Grund."))
    created_at: datetime = Field(description="Wann angelegt (UTC).")


#: Der Zustand in Worten – aus dem Katalog, den auch die Oberfläche liest.
ORDER_STATE = ("Der Zustand: " + ", ".join(f"'{s.value}' = {s.label}" for s in order_states.CATALOG)
               + "; leer = er läuft.")


class SubOrderOut(BaseModel):
    """Ein Auftrag, der zu diesem gehört – wie weit er ist."""
    object_id: int = Field(description=f"{_NR} des Auftrags.")
    title: Optional[str] = Field(None, description="Der Titel.")
    done: int = Field(description="Erledigte Schritte (über alle Stücke).")
    total: int = Field(description="Alle Schritte (über alle Stücke); 0 = ohne Schritte.")
    state: Optional[str] = Field(None, description=ORDER_STATE)
    due: Optional[date] = Field(None, description="Fertig bis.")


class OrderOut(BaseModel):
    """Ein Auftrag – nach welcher Fassung, für wen, wer führt ihn, bis wann."""
    object_id: int = Field(description=f"{_NR} des Auftrags.")
    title: Optional[str] = Field(None, description="Der Titel.")
    party: NamedRef = Field(description="Für wen (eine Person).")
    company: NamedRef = Field(description="Die eigene Gesellschaft, die ihn führt.")
    template: NamedRef = Field(description=(
        "Die Vorlage – mit dem Namen **seiner** Fassung (der Name gehört zur Fassung)."))
    version: int = Field(description="Die Fassung n, nach der er läuft (fest, R24).")
    version_nr: str = Field(description=(
        "Vorlage mit Fassung, z. B. «100000123-2» (R4) – so nennt der Auftrag die Fassung, nach der er läuft."))
    business: bool = Field(description=(
        "Bestellt für die Firma (true) oder privat (false) – die Rechnung geht an die Firma «z. H.» "
        "der Person bzw. an die Person."))
    firm: Optional[NamedRef] = Field(None, description=(
        "Die Firma der Person – nur dann gibt es die Wahl; leer = privat (und in der Liste immer leer)."))
    may_buyer: bool = Field(False, description="Lässt sich «für die Firma · privat» jetzt ändern?")
    why_buyer: Optional[str] = Field(None, description="Warum nicht – der Satz (`money.buyer_problem`).")
    billing: Optional[str] = Field(None, description=(
        "Die Verrechnung aus seiner Fassung: 'none' (keine Rechnung) · 'at_end' (Rechnung am Schluss) · "
        "'offer' (Offerte → Schlussrechnung) · 'deposit' (Offerte → Anzahlung → Schlussrechnung)."))
    not_before: Optional[date] = Field(None, description="Termin am Start: nicht vor.")
    due: Optional[date] = Field(None, description="Termin am Schluss: fertig bis.")
    belongs_to: Optional[NamedRef] = Field(None, description="Der Auftrag, zu dem er gehört.")
    parts: list[SubOrderOut] = Field(default_factory=list, description=(
        "Die Aufträge, die zu diesem gehören (in der Liste immer leer)."))
    deadline: Optional[NamedRef] = Field(None, description=(
        "Das Dokument, dessen Frist dieser Auftrag erledigt (in der Liste immer leer)."))
    device: Optional[NamedRef] = Field(None, description="Das Gerät, aus dem ausgebaut wurde (in der Liste immer leer).")
    loop: Optional[NamedRef] = Field(None, description=(
        "Der erste Auftrag der Wiederholung bzw. der Mietvertrag, aus dem dieser entstand; leer = keiner."))
    loop_on: Optional[date] = Field(None, description="Für welchen Termin er entstand (nur aus einer Wiederholung).")
    rent_from: Optional[date] = Field(None, description="Nur bei einer Miete: der Beginn des Zeitraums seiner Rechnung.")
    rent_to: Optional[date] = Field(None, description=(
        "Nur bei einer Miete: das Ende dieses Zeitraums. Zusammen mit `loop` ist es ein Mietmonat – er hat keine "
        "Schritte und keine Stücke, nur die Rechnung."))
    state: Optional[str] = Field(None, description=ORDER_STATE)
    created_at: datetime = Field(description="Wann angelegt (= freigegeben, UTC).")
    lock: Optional[str] = Field(None, description=(
        "Das Schloss oben am Auftrag (T2): warum die Arbeit noch nicht beginnt – «Wartet auf die Zusage.» "
        "bzw. auf die Anzahlung; leer = offen (und in der Liste immer leer)."))
