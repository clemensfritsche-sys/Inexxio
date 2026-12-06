"""Artikel – Anlage (= Freigabe) und Freigabebedingungen.

**Ein Artikel entsteht erst bei der Freigabe.** Bis dahin lebt der Entwurf im Browser:
keine Zeile, keine Objektnummer, kein Autosave – wie beim Auftrag (``services/orders.py``).
Die Freigabebedingungen stehen **an dieser einen Stelle**; die Oberfläche fragt sie ab
(``POST /erp/articles/validate``).
"""

from decimal import Decimal
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..models import Article
from . import article_process
from .objects import next_object_id
from ..domain.errors import Invalid, Rejected

# **Angelegt heisst freigegeben** – abgeleitet: ein frischer Artikel hat keinen Nachfolger
# (``Article.status``).

#: Pflichtfelder der Spezifikation (Feldname → Beschriftung) – geprüft hier, nicht im Formular.
_REQUIRED = (
    ("name", "Artikelname"),
)
#: ►►► **Was nur eine Ware braucht** – Masse und Gewicht (Versand, Etikett) und Zolltarif und
#: Ursprung (jeder Beleg ins Ausland, B51). Eine Dienstleistung (Fracht, Paketsteuer, Montage) hat
#: nichts davon – Platzhalter dort stünden später falsch in Listen und Gewichten (B46). ◄◄◄
_REQUIRED_GOODS = (
    ("size", "Abmessungen"),
    ("weight_kg", "Gewicht"),
    ("hs_code", "Zolltarifnummer (HS)"),
    ("origin_country", "Ursprungsland"),
)

#: Wie weit einer Ersetzungskette gefolgt wird – ein Netz gegen Kreise.
MAX_CHAIN = 100


def may_create(article: Article) -> Optional[str]:
    """►►► **Darf dieser Artikel NEUE Einzelinstanzen erzeugen?** ◄◄◄ ``None`` = ja.

    *Ein abgelöster Artikel erzeugt nichts Neues mehr* – gesperrt wird nur die Herkunft
    **Neu**, «Lager» bleibt erlaubt. Gelesen wird die Tatsache ``replaced_by_id``.

    Zwei Formen derselben Regel (wie ``release.pick_problem``/``unpickable``): Freigabe
    und Auswahl-Liste nennen denselben Satz. Geprüft bei der Freigabe; ein laufender
    Auftrag läuft zu Ende (eingefrorene Kopie, §6.5).
    """
    if article.replaced_by_id:
        return (
            f"Artikel {article.object_id} ist durch {article.replaced_by_id} ersetzt – "
            f"ein abgelöster Artikel erzeugt keine neuen Einzelinstanzen. Bestehende "
            f"Stücke lassen sich weiterhin über «Lager» abwickeln, und Neues entsteht "
            f"beim Nachfolger."
        )
    return None


#: Was fehlt, wenn der Artikel noch keinen Prozess hat – mit dem Weg eines Kaufteils, dem
#: häufigsten Fall (Testlauf T3 Nr. 1: «Prozessschrittmodul» sagte nicht, was zu tun ist).
NO_STEP = ("ein Prozessschritt – wie entsteht er? Ein Kaufteil: «Zahlung» als Ausgabe, "
           "danach «Bewegen» ans Lager")


def missing_for_release(draft: dict[str, Any]) -> list[str]:
    """Was fehlt diesem Artikel-Entwurf noch zur Freigabe? Leere Liste = freigebbar.

    1. alle Pflichtfelder der Spezifikation – bei Ware dazu Masse, Gewicht, Zolltarif und
       Ursprung, bei einer Dienstleistung nicht,
    2. mindestens ein Prozessschrittmodul im Erzeugungsprozess.
    """
    # Geprüft auf «nicht gesetzt», nicht auf «unwahr» – ein Gewicht von 0 ist ein Wert.
    wanted = _REQUIRED + (() if draft.get("is_service") else _REQUIRED_GOODS)
    missing = [
        label for key, label in wanted
        if draft.get(key) is None or str(draft.get(key)).strip() == ""
    ]
    if not list(draft.get("steps") or []):
        missing.append(NO_STEP)
    return missing


def validate_draft(db: Session, draft: dict[str, Any]) -> list[str]:
    """Wäre dieser Entwurf freigebbar? Prüft **dieselben** Bedingungen wie die Anlage, dazu
    die Modul-Definitionen durch ihre echte Prüfung – Fehler fallen vor «Freigeben» auf."""
    from ..domain import content
    missing = missing_for_release(draft)
    if missing:
        return missing
    wrong = content.article_problem(draft.get("unit"), draft.get("content"),
                                    draft.get("serialization"))
    if wrong:
        return [wrong]
    try:
        steps = _clean_steps(list(draft.get("steps") or []))
    except Rejected as e:
        return [str(e.detail)]
    from .article_process import step_problems
    return step_problems(db, steps)


def bom_weight(db: Session, steps: list[dict[str, Any]]) -> Optional[Decimal]:
    """►►► **Das Gewicht aus der Stückliste** (B22) – die Summe der verbauten Teile je
    Produkt-Stück. ◄◄◄ Ein Teil mit Inhalt zählt mit seinem Anteil (540 mm aus einer Rolle
    von 50'000 mm = 540/50'000 ihres Gewichts), eine Dienstleistung wiegt nichts. Fehlt einem
    Teil das Gewicht, gibt es keine Summe (eine halbe wäre falsch). Ohne Verbrauch: ``None``."""
    from ..domain import modules
    lines = [ln for s in steps if isinstance(modules.MODULES.get(s.get("module_type") or ""),
                                             modules.Verbrauch)
             for ln in ((s.get("config") or {}).get(modules.Verbrauch.LINES) or [])]
    if not lines:
        return None
    ids = {ln.get("article") for ln in lines}
    found = {a.object_id: a for a in db.query(Article).filter(Article.object_id.in_(ids)).all()}
    total = Decimal(0)
    for ln in lines:
        art = found.get(ln.get("article"))
        if art is None:
            return None
        if art.is_service:
            continue
        if art.weight_kg is None:
            return None
        if ln.get(modules.Verbrauch.AMOUNT) not in (None, "") and art.content:
            total += art.weight_kg * Decimal(str(ln[modules.Verbrauch.AMOUNT])) / art.content
        else:
            total += art.weight_kg * int(ln.get("quantity") or 1)
    return total.quantize(Decimal("0.001"))


def _clean_steps(raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Die Modul-Definitionen durch die echte Prüfung schicken, ohne etwas anzulegen
    (``Module.clean_config``, wie in ``article_process.create_steps``)."""
    from ..domain import modules

    for data in raw:
        module = modules.get(data.get("module_type"))
        module.clean_step(data.get("config"))
    return raw


def create_article(db: Session, draft: dict[str, Any], *, actor_id: int | None) -> Article:
    """Aus einem Entwurf einen freigegebenen Artikel machen. **Eine Transaktion.**

    Erst prüfen, **dann** die Objektnummer ziehen (kein Loch im Nummernkreis). **Ersetzen
    ist Teil der Anlage** (``replaces_object_id``) – kein Zwischenzustand.
    """
    steps = list(draft.pop("steps", None) or [])
    replaces = draft.pop("replaces_object_id", None)
    draft = {k: v for k, v in draft.items() if v is not None}

    missing = missing_for_release({**draft, "steps": steps})
    if missing:
        raise Invalid("Der Artikel ist noch nicht freigebbar – es fehlt: " + ", ".join(missing) + ".")
    from ..domain import content
    content.assert_article(draft.get("unit"), draft.get("content"), draft.get("serialization"))
    _clean_steps(steps)
    predecessor = _predecessor_for(db, replaces)

    # ── Ab hier wird eine Nummer vergeben ────────────────────────────────────
    article = Article(object_id=next_object_id(db, "article"), **draft)
    db.add(article)
    db.flush()
    article_process.create_steps(db, article, steps)
    if predecessor is not None:
        apply_replacement(db, predecessor=predecessor, successor=article)
    return article


def _predecessor_for(db: Session, object_id: Any) -> Optional[Article]:
    """Den zu ersetzenden Artikel laden und **vor** der Nummernvergabe prüfen; Selbstbezug
    und Kreis prüft ``assert_replaceable`` danach."""
    if object_id is None:
        return None
    found = db.query(Article).filter(Article.object_id == int(object_id)).first()
    if found is None:
        raise Invalid(f"Artikel {object_id} gibt es nicht – er kann nicht ersetzt werden.")
    problem = replaceable_problem(found)
    if problem:
        raise Invalid(problem)
    return found


# ---------------------------------------------------------------------------
# Ausser Betrieb nehmen und ersetzen
# ---------------------------------------------------------------------------
#
# **Ein Artikel wird nicht versioniert, er wird ersetzt.** Eine Änderung ist ein anderer
# Artikel; der alte bleibt, weil Stücke, Aufträge und Nachweise auf ihn zeigen. Die eine
# Angabe ``replaced_by_id`` (alt → neu) entsteht **bei der Anlage des Nachfolgers**, und
# **Ersetzen nimmt ausser Betrieb** – das ist ihre Bedeutung.


def replaceable_problem(predecessor: Article) -> Optional[str]:
    """►►► **Lässt sich dieser Artikel ersetzen?** ◄◄◄ ``None`` = ja.

    Ein Vorgänger hat genau **einen** Nachfolger; der bestehende wird genannt. Zwei Formen
    derselben Regel (wie ``may_create``).
    """
    if predecessor.replaced_by_id:
        return (
            f"Artikel {predecessor.object_id} ist bereits ersetzt – Nachfolger ist "
            f"{predecessor.replaced_by_id}. Ersetzt wird immer die neueste Fassung."
        )
    return None


def assert_replaceable(db: Session, predecessor: Article, successor: Article) -> None:
    """Wie ``replaceable_problem`` – nur wirft sie (400), und sie kennt den Nachfolger: dazu
    kommen **Selbstbezug** und **Kreis** über mehrere Stufen."""
    problem = replaceable_problem(predecessor)
    if problem:
        raise Invalid(problem)
    if predecessor.object_id == successor.object_id:
        raise Invalid("Ein Artikel kann sich nicht selbst ersetzen.")
    # Gefragt wird vorwärts ab dem Nachfolger: ein Kreis entsteht, wenn seine Kette beim
    # Vorgänger ankommt.
    if predecessor.object_id in {a.object_id for a in chain_of(db, successor)}:
        raise Invalid(f"Artikel {predecessor.object_id} steht bereits in der Ersetzungskette von "
                f"{successor.object_id} – daraus entstünde ein Kreis.")


def apply_replacement(db: Session, *, predecessor: Article, successor: Article) -> None:
    """Den Vorgänger ablösen — **eine** Angabe, ausser Betrieb ist ihre Bedeutung
    (``Article.status``). Das Audit schreibt der Aufrufer."""
    assert_replaceable(db, predecessor, successor)
    predecessor.replaced_by_id = successor.object_id


def chain_of(db: Session, article: Article) -> list[Article]:
    """Die Ersetzungskette **ab** diesem Artikel: ``[Nachfolger … neuester]`` – zyklensicher
    (``seen``) und gekappt (``MAX_CHAIN``)."""
    out: list[Article] = []
    seen = {article.object_id}
    cur = article
    while cur.replaced_by_id and cur.replaced_by_id not in seen and len(out) < MAX_CHAIN:
        seen.add(cur.replaced_by_id)
        nxt = db.query(Article).filter(Article.object_id == cur.replaced_by_id).first()
        if nxt is None:
            break
        out.append(nxt)
        cur = nxt
    return out


def predecessor_of(db: Session, article: Article) -> Optional[Article]:
    """Wen löst dieser Artikel ab? — die Gegenrichtung von ``replaced_by_id``, als Abfrage
    statt zweiter Spalte."""
    if article.object_id is None:
        return None
    return db.query(Article).filter(Article.replaced_by_id == article.object_id).first()
