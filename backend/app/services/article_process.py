"""Der **Erzeugungsprozess** eines Artikels – Vorlage pflegen und kopieren.

Die Vorlage führt nichts aus (PROCESS_CORE.md §8.2). **Kopie, nicht Verweis** (§6):
``mirror`` liefert die Schritte als Werte samt Versionsstempel; der Auftrag schreibt sie als
eigene Zeilen.
"""

from typing import Any

from sqlalchemy.orm import Session

from ..domain import chain, modules
from ..models import Article, ArticleProcessStep
from ..domain.errors import Invalid


def steps_of(db: Session, article: Article) -> list[ArticleProcessStep]:
    """Die Vorlage des Artikels, in Reihenfolge."""
    return (
        db.query(ArticleProcessStep)
        .filter(
            ArticleProcessStep.article_id == article.id,
        )
        .order_by(ArticleProcessStep.position)
        .all()
    )


def step_counts(db: Session, article_ids: list[int]) -> dict[int, int]:
    """Wie viele Schritte hat die Vorlage je Artikel? **Eine** Abfrage, kein N+1 – ohne
    Vorlage ist «Neu» nicht wählbar."""
    from sqlalchemy import func

    if not article_ids:
        return {}
    rows = (
        db.query(ArticleProcessStep.article_id, func.count(ArticleProcessStep.id))
        .filter(
            ArticleProcessStep.article_id.in_(article_ids),
        )
        .group_by(ArticleProcessStep.article_id)
        .all()
    )
    counts = {int(a): int(n) for a, n in rows}
    return {int(a): counts.get(int(a), 0) for a in article_ids}


def step_problems(db: Session, steps: list[dict[str, Any]]) -> list[str]:
    """►► **Was an den Schritten die Datenbank prüfen muss** – je Fehler ein Satz: der Partner
    einer Zahlung, die Zeilen eines Verbrauchs, Unterlagen und Hilfsmittel. EINE Stelle für
    Artikel-Vorlage und Auftrag, im Entwurf und bei der Freigabe. ◄◄"""
    from .voucher_input import step_party_problems
    from .consumption import line_problems
    from . import workstep
    return (step_party_problems(db, steps) + line_problems(db, steps)
            + workstep.problems(db, steps))


def create_steps(db: Session, article: Article, raw: list[dict[str, Any]]) -> list[ArticleProcessStep]:
    """Den Erzeugungsprozess eines Artikels anlegen — **in einem Zug mit dem Artikel**;
    danach ist er eingefroren (§6.5).

    Der Übergang wird vom Modultyp abgeleitet (``domain/modules``); einen Namen hat ein
    Modul nicht – den sagt sein Typ.
    """
    if not raw:
        raise Invalid("Ohne Prozessschrittmodul kann dieser Artikel nichts erzeugen. "
                    "Mindestens eines ist Pflicht.")
    wrong = step_problems(db, list(raw))
    if wrong:
        raise Invalid(wrong[0])
    out: list[ArticleProcessStep] = []
    for position, data in enumerate(raw, start=1):
        module = modules.get(data.get("module_type"))
        config = module.clean_step(data.get("config"))
        step = ArticleProcessStep(
            article_id=article.id,
            position=position,
            module_type=module.key,
            config=config,
        )
        db.add(step)
        out.append(step)
    # **Dieselbe Kettenregel wie beim Auftrag** (``domain/chain``) – jetzt, weil die Vorlage
    # danach eingefroren ist.
    chain.assert_closes([{"module_type": s.module_type} for s in out])
    # **Die Unterlagen hängen am Artikel** (``services/workstep``) – dafür braucht es die ids.
    from . import workstep
    db.flush()
    workstep.link(db, article.object_id, out)
    return out


def mirror(db: Session, article: Article) -> list[dict[str, Any]]:
    """Die Vorlage als **Kopie** – Werte, kein Verweis, mit ihrer Herkunft; unverändert für
    ``process_steps`` des Auftrags. Leer ist ein Fehler beim Aufrufer."""
    return [
        {
            "module_type": s.module_type,
            # Die Konfiguration muss mit (z. B. die Erfassungspunkte).
            "config": _this(dict(s.config), article.object_id) if s.config else None,
        }
        for s in steps_of(db, article)
    ]


def _this(config: dict[str, Any], number: int) -> dict[str, Any]:
    """**«Dieser Artikel» bekommt seine Nummer** – ein vorgegebener Preis der Vorlage
    (``Beleg.THIS``) gilt in der Kopie für den Artikel, den sie erzeugt."""
    this = modules.Beleg.THIS
    rows = config.get(modules.Beleg.PRICES)
    if isinstance(rows, list) and any(isinstance(r, dict) and r.get("article") == this for r in rows):
        config[modules.Beleg.PRICES] = [{**r, "article": number} if isinstance(r, dict)
                                        and r.get("article") == this else r for r in rows]
    return config
