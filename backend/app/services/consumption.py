"""**Was ein Verbrauchsmodul braucht, und woher es das nimmt.**

Die Rechnung ist eine Zeile: *Menge je Stück × Stücke, die davorstehen*. Sie steht hier
und nicht in der Definition, weil sie beim **Erreichen** des Moduls fällig ist – vorher
weiss niemand, wie viele Produkte ankommen (§1). Eine Vorlage, die eine Auftragsmenge
nennt, ist bei der zweiten Menge falsch.

**Dieses Modul schreibt nichts.** Es plant: es sagt, was fehlt, und es sagt, welche
Stücke genommen würden. Geschrieben wird an der einen Stelle, an der jeder Statuswechsel
geschrieben wird (``process._enter_at_step`` / ``process._pass``) – ein zweiter
Schreibweg wäre genau das, was es hier nicht geben darf.

**Genommen wird nur, was frei bei uns ist** – Zustand ``Freigegeben`` und keine offene
Zugehörigkeit. Bewusst **nicht** ``statuses.REGULAR_STARTS``: ein verkauftes Stück beginnt
zwar regulär (Service beim Kunden), gehört aber der Partei und wird nie verbaut. Damit macht
ein Verbrauch einen Auftrag nie stillschweigend zur Abweichung, und weder ein gesperrtes noch
ein verkauftes Stück kann versehentlich verbaut werden.
"""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import Numeric, case, cast, func, or_
from sqlalchemy.orm import Session

from ..domain import content, modules, statuses as st
from ..models import Article, Instance, InstanceUnit, OrderUnit, ProcessEvent, ProcessStep
from . import places
from ..domain.errors import Conflict, Invalid


@dataclass
class Source:
    """Eine Instanz, aus der genommen werden könnte — und wie viel dort frei liegt."""

    instance_object_id: int
    #: Frei: Stücke – bei einem Artikel mit Inhalt der **Rest** dieses Stücks.
    free: Any
    #: **Davon am Arbeitsort.** Ohne diese Zahl müsste die Oberfläche raten, aus welcher
    #: Kiste genommen werden kann – und «am Ort» ist eine Aussage über die *Kette*, die
    #: sie gar nicht auflösen kann. Ohne Ortsanforderung gleich ``free``.
    here: Any = 0
    #: **Wo diese Kiste liegt.** Die Antwort auf «warum sind sie nicht hier» – ohne sie
    #: nennt die Zeile eine Zahl und verschweigt den Grund.
    place: Optional[places.Place] = None


@dataclass
class Need:
    """Eine Zeile der Stückliste, gegen die Wirklichkeit gehalten.

    ``required`` ist die Rechnung dieses Augenblicks (Menge je Stück × wartende Stücke),
    ``available`` der freie Bestand. Fehlt etwas, ist das **kein Zustand des Auftrags** –
    das Modul ist schlicht nicht fertig, und es sagt in Klartext, woran es liegt (§4).
    """

    article_object_id: int
    article_name: str
    #: Stück je Produkt – bei einem Artikel mit Inhalt die **Menge** je Produkt (540 mm).
    per_unit: Any
    required: Any
    available: Any
    #: **Davon am Arbeitsort** – frei *und* dort, wo das Produkt liegt. Ohne
    #: Ortsanforderung (``place is None``) ist es dasselbe wie ``available``.
    here: Any = 0
    #: Die Einheit der Zahlen: «Stk» – oder die des Artikels mit Inhalt («mm»).
    unit: str = content.PIECE
    #: Inhalt je Stück (``domain/content``); ``None`` = gewöhnliches Teil.
    content: Optional[Decimal] = None
    #: **Wo das Material liegen muss** – abgeleitet aus dem Ort des Produkts, nicht
    #: konfiguriert. ``None`` heisst: dieses Modul verlangt keinen Ort.
    place: Optional[places.Place] = None
    sources: list[Source] = field(default_factory=list)

    @property
    def missing(self) -> int:
        """Was an Menge fehlt – unabhängig davon, wo es liegt."""
        return max(0, self.required - self.available)

    @property
    def misplaced(self) -> int:
        """Was da ist, aber **nicht hier**. Der Fall, den ein Transport löst."""
        return max(0, min(self.required, self.available) - self.here)

    def plan(self, want: Optional[int] = None) -> list[int]:
        """►► **Aus welchen Kisten käme die Menge** – die Kisten, die ``_take`` nähme, in
        seiner Reihenfolge: älteste zuerst (``sources`` sind so sortiert), mit Ortsanforderung
        nur, was am Ort liegt. Die Oberfläche liest den Plan und rechnet ihn nicht nach.
        ``want`` = für wie viel (Vorgabe: der ganze Bedarf des Moduls). ◄◄"""
        out: list[int] = []
        left = self.required if want is None else want
        for src in self.sources:
            if left <= 0:
                break
            usable = src.here if self.place is not None else src.free
            if usable > 0:
                out.append(src.instance_object_id)
                left -= usable
        return out


def _free(db: Session, article_object_id: Optional[int],
          statuses: tuple[str, ...] = (st.FREIGEGEBEN,)):
    """Die **freien** Stücke eines Artikels – als Abfrage, noch nicht geladen.

    Frei heisst zweierlei: bei uns (``statuses``, für den Verbrauch nur ``Freigegeben``)
    **und** ohne offene Zugehörigkeit. Beides zusammen ist die Aussage «regulär verfügbar»; die zweite Hälfte
    deckt ein Stück ab, dessen Zustand an der Schreibstelle vorbei verstellt wurde.

    Zwei Leser, zwei Formen derselben Menge: die Auskunft (``needs``) **zählt** sie je
    Kiste und Ort, die Zuteilung (``plan``) **nimmt** genau so viele, wie sie braucht.
    """
    return (
        db.query(InstanceUnit, Instance)
        .join(Instance, Instance.id == InstanceUnit.instance_id)
        .join(Article, Article.id == Instance.article_id)
        .outerjoin(
            OrderUnit,
            (OrderUnit.instance_unit_id == InstanceUnit.id)
            & (OrderUnit.released_at.is_(None)),
        )
        .filter(
            *((Article.object_id == article_object_id,) if article_object_id else ()),
            InstanceUnit.status.in_(statuses),
            OrderUnit.id.is_(None),
        )
    )


def free_numbers(db: Session, article_object_id: Optional[int], want: int, *,
                 statuses: tuple[str, ...] = (st.FREIGEGEBEN,)) -> list[str]:
    """►► **Die ältesten freien Stücke eines Artikels, als Nummern** – FIFO an EINER Stelle.

    Älteste zuerst heisst aufsteigende ``id`` (ein Stück entsteht mit seiner Instanz). Zwei
    Leser, verschiedene ``statuses``: die Schlaufe und der Verbrauch nehmen nur, was bei uns
    ``Freigegeben`` ist (ein Nachfolger startet so nie als Abweichung); die **Vorauswahl im
    Entwurf** nimmt alles, was im Regal liegt (``IN_STOCK_UNIT_STATUSES``) – auch Gesperrtes,
    denn das Greifen IST das Aufheben der Sperre. Gebunden ist nie frei. ◄◄"""
    from .instances import unit_number
    if want <= 0:
        return []
    rows = _free(db, article_object_id, statuses).order_by(InstanceUnit.id).limit(want).all()
    return [unit_number(inst, unit) for unit, inst in rows]


def _counted(db: Session, article_object_id: int) -> list[tuple[int, Optional[places.Place], int]]:
    """Die freien Stücke **gezählt** – je Kiste und Ort eine Zeile, nicht je Stück."""
    rows = (
        _free(db, article_object_id)
        .with_entities(Instance.object_id, InstanceUnit.place_object_id,
                       InstanceUnit.place_unit_id, func.count(InstanceUnit.id))
        .group_by(Instance.object_id, InstanceUnit.place_object_id, InstanceUnit.place_unit_id)
        .all()
    )
    return [(int(nr), places.place_from(po, pu), int(n)) for nr, po, pu, n in rows]


def _take(db: Session, article_object_id: int, need: int, *,
          instances: Optional[list[int]] = None,
          at: Optional[places.Place] = None) -> list[InstanceUnit]:
    """**Genau so viele freie Stücke, wie gebraucht werden** – FIFO, gesperrt beim Lesen.

    ``instances`` schränkt auf die genannten Instanzen ein und **hält deren Reihenfolge**:
    wer eine andere Instanz wählt, hat damit auch gesagt, welche zuerst. ``at`` schränkt
    auf einen **Ort** ein: nur was dort (oder darin) liegt – «am Ort» ist eine Aussage über
    die *Kette*, also werden erst die Orte bestimmt, die dazugehören, und dann in SQL nur
    noch die Stücke dort genommen.

    ``FOR UPDATE SKIP LOCKED``: was ein gleichzeitiger Vorgang gerade hält (eine Freigabe,
    die dieses Stück greift), wird übersprungen statt doppelt vergeben.
    """
    q = _free(db, article_object_id)
    rank = InstanceUnit.id
    if instances is not None:
        q = q.filter(Instance.object_id.in_(instances))
        rank = case({nr: pos for pos, nr in enumerate(instances)}, value=Instance.object_id)
    if at is not None:
        covered = places.within(db, [p for _, p, _ in _counted(db, article_object_id)], at)
        if not covered:
            return []
        q = q.filter(or_(
            InstanceUnit.place_object_id.in_([p for k, p in covered if k == places.OBJECT]),
            InstanceUnit.place_unit_id.in_([p for k, p in covered if k == places.UNIT]),
        ))
    rows = (q.order_by(rank, InstanceUnit.id).limit(need)
            .with_for_update(of=InstanceUnit, skip_locked=True).all())
    return [u for u, _ in rows]


def required_place(step: ProcessStep,
                   products: list[InstanceUnit]) -> Optional[places.Place]:
    """**Wo muss das Material dieses Moduls liegen?** — die eine Ableitung.

    Der Modultyp deklariert die Frage (``Module.material_place``), beantwortet wird sie
    aus dem **Ort der Produkte**: die Komponenten müssen dorthin, wo verbaut wird. Ein
    eigenes Ortsfeld am Modul wäre eine zweite Ortsangabe, und zwei können sich
    widersprechen.

    **Wo nichts steht, wird nichts verlangt.** Liegen die Produkte nirgends – oder an
    *verschiedenen* Orten – gibt es keine Anforderung: eine erfundene sperrte das Modul
    auf einen Ort, den nur ein Teil der Stücke teilt. Das ist zugleich der Grund, warum
    diese Änderung keinen bestehenden Ablauf anhält: ohne Ort am Produkt ändert sich
    nichts.
    """
    if modules.get(step.module_type).material_place != modules.AT_PRODUCT:
        return None
    return places.common_holder(products)


def needs(db: Session, step: ProcessStep, *,
          products: list[InstanceUnit]) -> list[Need]:
    """**Was braucht dieses Modul jetzt — und ist es da?**

    ``products`` sind die Produkt-Stücke, für die gerechnet wird. Am Modul ist das alles,
    was davorsteht; in einem einzelnen Vorgang sind es die Stücke der einen verifizierten
    Instanz. Dieselbe Rechnung, anderer Ausschnitt – zwei Formeln wären zwei Antworten
    auf eine Frage.

    Sie kommen als **Stücke** und nicht als Zahl, weil neben der Menge auch der **Ort**
    daraus folgt: wo verbaut wird, ist der Ort der Produkte.

    Ein Modul ohne Stückliste gibt eine leere Liste zurück; die Aufrufstelle braucht
    darum keine Fallunterscheidung nach dem Modultyp.
    """
    rows = modules.lines_of(step.config)
    if not rows:
        return []
    names = {
        a.object_id: a.name
        for a in db.query(Article)
        .filter(Article.object_id.in_([r["article"] for r in rows]))
        .all()
    }
    where = required_place(step, products)
    arts = _articles(db, [r["article"] for r in rows])
    out: list[Need] = []
    for row in rows:
        art = arts.get(row["article"])
        if row[modules.Verbrauch.AMOUNT] is not None and art is not None and art.content:
            out.append(_content_need(db, row, art, len(products), where))
            continue
        # **Zwei Zahlen, eine Abfrage.** «Verfügbar» und «hier» sind dieselbe Menge,
        # einmal ungefiltert und einmal auf den Arbeitsort eingeschränkt; gezählt wird je
        # Kiste und Ort, die Kette einmal je Ort.
        counted = _counted(db, row["article"])
        covered = places.within(db, [p for _, p, _ in counted], where) if where else None
        by_instance: dict[int, int] = {}
        here_instance: dict[int, int] = {}
        at_instance: dict[int, list[Optional[places.Place]]] = {}
        for nr, place, n in counted:
            by_instance[nr] = by_instance.get(nr, 0) + n
            if covered is None or place in covered:
                here_instance[nr] = here_instance.get(nr, 0) + n
            at_instance.setdefault(nr, []).append(place)
        out.append(Need(
            article_object_id=row["article"],
            article_name=names.get(row["article"], f"Artikel {row['article']}"),
            per_unit=row["quantity"],
            required=row["quantity"] * len(products),
            available=sum(by_instance.values()),
            here=sum(here_instance.values()),
            place=where,
            sources=[Source(instance_object_id=nr, free=n,
                            here=here_instance.get(nr, 0),
                            place=places.one_place(at_instance.get(nr, [])))
                     for nr, n in sorted(by_instance.items())],
        ))
    return out


def plan(db: Session, *, step: ProcessStep, products: list[InstanceUnit],
         sources: Optional[list[int]] = None) -> "Built":
    """**Welches Stück kommt in welches Produkt?** — ``{Produkt-Stück: [Komponenten]}``.

    Zugeteilt wird **je Produkt-Stück** (§3): das ist die Körnung, in der die Genealogie
    später gelesen wird, und sie entsteht hier, nicht hinterher aus einer Vermutung.
    Welche Schraube in welches Getriebe geht, ist dabei keine menschliche Entscheidung –
    Schrauben desselben Artikels sind austauschbar. Entscheidend ist, dass die Zuordnung
    **aufgeschrieben** wird; darum ist sie hier deterministisch (FIFO) statt geraten.

    ``sources`` sind die Instanzen, die der Mensch gewählt bzw. gescannt hat. Ohne sie
    gilt der ganze freie Bestand des Artikels. Es ist **keine Vorgabe von Mengen**: wie
    viel gebraucht wird, sagt die Stückliste, und ein zweiter Weg, das zu bestimmen, wäre
    ein zweiter Massstab.

    Reicht es nicht, ist das ein Fehler mit Namen und Zahlen – **bevor** irgendetwas
    geschrieben ist. Ein Modul, das die Hälfte verbaut und dann abbricht, hinterlässt
    einen Zustand, den niemand gewollt hat.

    **Und «reichen» heisst: hier.** Genommen wird nur, was am Arbeitsort liegt
    (``required_place``) – das ist die Schreibform derselben Regel, die ``needs`` als
    Auskunft zeigt. Zwei Formen, ein Massstab; ein milderer hier wäre eine Zeile, die
    «0 hier» meldet, und ein Modul, das trotzdem verbaut.
    """
    rows = modules.lines_of(step.config)
    if not rows:
        if sources:
            raise Invalid(f"«{modules.label(step.module_type)}» verbaut nichts – "
                        f"hier ist keine Komponente zu wählen.")
        return Built({})
    if not products:
        return Built({})

    names = {
        a.object_id: a.name
        for a in db.query(Article)
        .filter(Article.object_id.in_([r["article"] for r in rows]))
        .all()
    }
    where = required_place(step, products)
    arts = _articles(db, [r["article"] for r in rows])
    out = Built({p.id: [] for p in products})
    for row in rows:
        art = arts.get(row["article"])
        if row[modules.Verbrauch.AMOUNT] is not None and art is not None and art.content:
            out.drawn += _draw(db, art, row[modules.Verbrauch.AMOUNT], products,
                               sources=sources, at=where)
            continue
        need = row["quantity"] * len(products)
        free = _take(db, row["article"], need, instances=sources or None, at=where)
        if len(free) < need:
            name = names.get(row["article"], f"Artikel {row['article']}")
            # **Der Grund gehört in die Meldung.** «3 verfügbar» ist wahr und nutzlos,
            # wenn 40 im Regal liegen und nur der Ort nicht stimmt – dann ist die
            # Handlung ein Transport und nicht eine Beschaffung.
            everywhere = _free(db, row["article"])
            if sources:
                everywhere = everywhere.filter(Instance.object_id.in_(sources))
            elsewhere = everywhere.count() - len(free) if where else 0
            here = places.describe(db, where) if where else None
            raise Conflict(f"{name} ({row['article']}): gebraucht werden {need} Stück "
                    f"({row['quantity']} je Einzelinstanz × {len(products)}), "
                    f"verfügbar sind {len(free)}"
                    + (f" bei «{here.label}»" if here else "")
                    + (f" – {elsewhere} liegen woanders." if elsewhere else
                       (" – und zwar nur aus den gewählten Instanzen." if sources else ".")))
        # **Der Reihe nach, Produkt für Produkt.** Nicht rundum verteilt: ein Getriebe
        # bekommt seine vier Schrauben, dann das nächste. Das ist die Reihenfolge, in der
        # gearbeitet wird, und darum die, die im Nachweis stehen soll.
        pos = 0
        for product in products:
            out[product.id].extend(free[pos:pos + row["quantity"]])
            pos += row["quantity"]
    return out


def payloads(assignment: dict[int, list[InstanceUnit]],
             *, verification: Optional[str]) -> dict[int, dict[str, Any]]:
    """Je Komponente ihr Log-Eintrag: **worin sie verbaut wurde**.

    Das ist die ganze Genealogie-Mechanik – kein Feld am Datensatz, keine Tabelle, keine
    Beziehung. Der Log hält fest, was passiert ist, und was passiert ist, war «dieses
    Stück ging in jenes». Eine Spalte ``into_instance_id`` wäre eine zweite Wahrheit
    daneben, die bei einer Demontage rückwirkend gelöscht würde.
    """
    return {
        component.id: {"into": product_id, "verification": verification}
        for product_id, components in assignment.items()
        for component in components
    }


# ---------------------------------------------------------------------------
# ►►► MATERIAL MIT INHALT – die Rolle bleibt, die Menge geht (``domain/content``) ◄◄◄
# ---------------------------------------------------------------------------

class Built(dict):
    """Was ein Verbrauch nimmt: je Produkt-Stück die **verbauten Stücke** (wie bisher) –
    dazu ``drawn``, die **Entnahmen** aus Stücken mit Inhalt (die Rolle bleibt im Lager)."""

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self.drawn: list[Draw] = []


@dataclass
class Draw:
    """Eine Entnahme: **so viel aus diesem Stück in jenes Produkt**."""

    product: InstanceUnit
    roll: InstanceUnit
    amount: Decimal


def _articles(db: Session, numbers: list[int]) -> dict[int, Article]:
    return {a.object_id: a for a in db.query(Article).filter(Article.object_id.in_(numbers)).all()}


def rests(db: Session, unit_ids: list[int]) -> dict[int, Decimal]:
    """►►► **Der Rest eines Stücks mit Inhalt** – Inhalt minus alle Entnahmen aus dem Log. ◄◄◄

    Eine Ableitung, keine Spalte (Regel 8 des Bauplans): gezählt werden die Ereignisse, die eine
    Menge (``amount``) aus diesem Stück nennen. Stücke ohne Inhalt fehlen in der Antwort.
    """
    if not unit_ids:
        return {}
    full = dict(db.query(InstanceUnit.id, Article.content)
                .join(Instance, Instance.id == InstanceUnit.instance_id)
                .join(Article, Article.id == Instance.article_id)
                .filter(InstanceUnit.id.in_(unit_ids), Article.content.isnot(None)).all())
    if not full:
        return {}
    taken = dict(db.query(ProcessEvent.instance_unit_id,
                          func.sum(cast(ProcessEvent.payload[modules.Verbrauch.AMOUNT].astext,
                                        Numeric)))
                 .filter(ProcessEvent.instance_unit_id.in_(list(full)),
                         ProcessEvent.payload.has_key(modules.Verbrauch.AMOUNT))
                 .group_by(ProcessEvent.instance_unit_id).all())
    return {uid: Decimal(c) - Decimal(taken.get(uid) or 0) for uid, c in full.items()}


def _rolls(db: Session, art: Article, *, instances: Optional[list[int]] = None,
           at: Optional[places.Place] = None, lock: bool = False
           ) -> list[tuple[InstanceUnit, int, Optional[places.Place], Decimal]]:
    """Die **freien Stücke mit Rest** – je Stück (Stück, Instanznummer, Ort, Rest), die
    angebrochenen zuerst, dann die ältesten. ``at`` = nur am Ort, ``instances`` = nur die
    gescannten; ``lock`` sperrt beim Lesen (``SKIP LOCKED`` wie ``_take``)."""
    q = _free(db, art.object_id)
    if instances is not None:
        q = q.filter(Instance.object_id.in_(instances))
    if at is not None:
        covered = places.within(db, [p for _, p, _ in _counted(db, art.object_id)], at)
        if not covered:
            return []
        q = q.filter(or_(
            InstanceUnit.place_object_id.in_([p for k, p in covered if k == places.OBJECT]),
            InstanceUnit.place_unit_id.in_([p for k, p in covered if k == places.UNIT]),
        ))
    q = q.order_by(InstanceUnit.id)
    if lock:
        q = q.with_for_update(of=InstanceUnit, skip_locked=True)
    found = q.all()
    left = rests(db, [u.id for u, _ in found])
    rows = [(u, int(i.object_id), places.place_from(u.place_object_id, u.place_unit_id),
             left.get(u.id, Decimal(0))) for u, i in found]
    rows = [r for r in rows if r[3] > 0]
    # Die angebrochene zuerst – sonst liegen bald zehn halbe Rollen im Regal.
    return sorted(rows, key=lambda r: (r[3] >= art.content, r[0].id))


def _content_need(db: Session, row: dict[str, Any], art: Article, count: int,
                  where: Optional[places.Place]) -> Need:
    """Der Bedarf einer Zeile mit Menge: gebraucht = Menge × Produkte, verfügbar = Summe der
    Reste, davon am Ort; je Stück eine Quelle (die Rolle, die man scannt)."""
    every = _rolls(db, art)
    near = {r[0].id for r in _rolls(db, art, at=where)} if where else {r[0].id for r in every}
    return Need(
        article_object_id=art.object_id, article_name=art.name,
        per_unit=row[modules.Verbrauch.AMOUNT],
        required=row[modules.Verbrauch.AMOUNT] * count,
        available=sum((r[3] for r in every), Decimal(0)),
        here=sum((r[3] for r in every if r[0].id in near), Decimal(0)),
        place=where, unit=art.unit, content=art.content,
        sources=[Source(instance_object_id=nr, free=rest,
                        here=rest if u.id in near else Decimal(0), place=place)
                 for u, nr, place, rest in every],
    )


def _draw(db: Session, art: Article, amount: Decimal, products: list[InstanceUnit], *,
          sources: Optional[list[int]], at: Optional[places.Place]) -> list[Draw]:
    """►► **Aus welcher Rolle für welches Produkt** – je Produkt **eine** Rolle mit genug Rest
    (Regel 5), am Ort, die gescannten, wenn gescannt. Reicht es nicht, ein Satz mit Zahlen –
    **bevor** etwas geschrieben ist (Regel 6: wie bei jedem Teil, keine Ausnahme). ◄◄"""
    rolls = _rolls(db, art, instances=sources or None, at=at, lock=True)
    left = {u.id: rest for u, _, _, rest in rolls}
    out: list[Draw] = []
    for product in products:
        roll = next((u for u, _, _, _ in rolls if left[u.id] >= amount), None)
        if roll is None:
            best = max(left.values(), default=Decimal(0))
            here = places.describe(db, at) if at else None
            raise Conflict(
                f"{art.name} ({art.object_id}): je Produkt gebraucht "
                f"{content.show(amount, art.unit)} aus einem Stück – "
                + (f"das grösste freie hat noch {content.show(best, art.unit)}"
                   if left else "kein freies Stück mit Rest")
                + (f" bei «{here.label}»" if here else "")
                + (" unter den gewählten" if sources else "") + ".")
        left[roll.id] -= amount
        out.append(Draw(product=product, roll=roll, amount=amount))
    return out


def line_problems(db: Session, steps: list[dict[str, Any]]) -> list[str]:
    """►► **Passt die Stückliste zu ihren Artikeln?** (Regel 4) – je Zeile: ein Artikel mit
    Inhalt nennt eine Menge daraus, höchstens den Inhalt eines Stücks; einer ohne Inhalt nennt
    ganze Stück. Geprüft beim Modellieren, wie der Partner (``step_party_problems``). ◄◄"""
    rows = [r for s in steps for r in modules.lines_of(s.get("config"))]
    arts = _articles(db, [r["article"] for r in rows])
    out: list[str] = []
    for r in rows:
        art, amount = arts.get(r["article"]), r[modules.Verbrauch.AMOUNT]
        if art is None:
            out.append(f"Artikel {r['article']} gibt es nicht.")
        elif art.content and amount is None:
            out.append(f"Artikel {art.object_id} «{art.name}» hat einen Inhalt "
                       f"({content.show(art.content, art.unit)} je Stück) – die Stückliste "
                       f"nennt eine Menge daraus in {art.unit}, nicht ganze Stück.")
        elif not art.content and amount is not None:
            out.append(f"Artikel {art.object_id} «{art.name}» hat keinen Inhalt – die "
                       f"Stückliste nennt ganze Stück.")
        elif amount is not None and amount > art.content:
            out.append(f"Artikel {art.object_id} «{art.name}»: "
                       f"{content.show(amount, art.unit)} je Produkt ist mehr, als ein Stück "
                       f"enthält ({content.show(art.content, art.unit)}) – eine Entnahme kommt "
                       f"aus genau einem Stück.")
    return out


def assert_lines(db: Session, steps: list[dict[str, Any]]) -> None:
    """Die Prüfung zu ``line_problems``."""
    wrong = line_problems(db, steps)
    if wrong:
        raise Invalid(wrong[0])


def shown_rests(db: Session, instance_ids: list[int]) -> dict[int, str]:
    """►► **Der Rest je Instanz, lesbar** («noch 23 m») – Summe der Reste ihrer Stücke im
    Bestand (``statuses.IN_STOCK_UNIT_STATUSES``). Nur Artikel mit Inhalt; sonst fehlt die
    Instanz in der Antwort. Für Bestand, Feed und Instanz – eine Stelle. ◄◄"""
    if not instance_ids:
        return {}
    rows = (db.query(InstanceUnit.id, InstanceUnit.instance_id, Article.unit)
            .join(Instance, Instance.id == InstanceUnit.instance_id)
            .join(Article, Article.id == Instance.article_id)
            .filter(InstanceUnit.instance_id.in_(instance_ids), Article.content.isnot(None),
                    InstanceUnit.status.in_(st.IN_STOCK_UNIT_STATUSES)).all())
    left = rests(db, [uid for uid, _, _ in rows])
    total: dict[int, Decimal] = {}
    unit_of: dict[int, str] = {}
    for uid, iid, unit in rows:
        total[iid] = total.get(iid, Decimal(0)) + left.get(uid, Decimal(0))
        unit_of[iid] = unit
    return {iid: content.show(v, unit_of[iid]) for iid, v in total.items()}


def article_rest(db: Session, article: Article) -> Optional[str]:
    """Der Rest über **alle** Stücke eines Artikels mit Inhalt, lesbar – ``None`` ohne Inhalt."""
    if not article.content:
        return None
    ids = [i for (i,) in db.query(Instance.id).filter(Instance.article_id == article.id).all()]
    left = rests(db, [u for (u,) in db.query(InstanceUnit.id).filter(
        InstanceUnit.instance_id.in_(ids),
        InstanceUnit.status.in_(st.IN_STOCK_UNIT_STATUSES)).all()]) if ids else {}
    return content.show(sum(left.values(), Decimal(0)), article.unit)
