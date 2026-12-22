"""►►► **Der alte Kern ist weg** (Bauplan E1: Code weg; E2: Tabellen weg, Migration 216). ◄◄◄

Bis E0 hielt ``test_kern_grenze`` die bleibenden Teile vom Kern fern (der Kern meldete sich über
``services/kern`` an). Mit E1 ist der Kern entfernt – dieser Wächter hält fest, dass er nicht
still zurückkommt: keine Datei des alten Kerns, kein Modell auf seine Tabellen, keine Anmeldung
in den Registries (Aufgaben, Pflichtfelder, Anforderungen, Referenzen, Ort). Der Neubau trägt
neue Namen bzw. meldet sich neu an; was er wieder unter einem alten Namen baut (E2: ``orders``,
``vouchers``, ``voucher_lines`` – neue Tabellen aus Migration 217; die Dateien ``services/orders``,
``routers/orders``, ``schemas/process``; E8: ``articles`` – neue Tabelle aus Migration 233, die Dateien
``services/articles``, ``routers/articles``, ``schemas/article``), nimmt er hier heraus.

Gegenprobe (von Hand, Dezember 2026): ``services/kern.py`` mit einer Aufgabenquelle wieder
angelegt und importiert → rot.
"""

import pathlib

APP = pathlib.Path(__file__).resolve().parents[1] / "app"

#: ►► **Der alte Kern** – was E1 entfernt hat (bestandsaufnahme-code §1.2/§1.3). ◄◄
GONE_FILES = [f"services/{n}.py" for n in """
    process order_state order_view release consumption bom genealogy materialize places
    instances article_process article_names flow journey record workstep capture
    sampling loop kern payment_list voucher voucher_head voucher_money voucher_rules
    voucher_input voucher_offer voucher_billing voucher_actions voucher_view voucher_docs
""".split()] + [f"domain/{n}.py" for n in """
    modules statuses order_date chain content sampling
""".split()] + ["domain/capture_types"] + [f"routers/{n}.py" for n in """
    instances places payments_list
""".split()] + [f"schemas/{n}.py" for n in "instance order place voucher".split()]

#: Die Modelle des alten Kerns, die der Neubau nicht unter demselben Namen wieder baut.
GONE_MODELS = """
    ArticleProcessStep OrderLine OrderUnit ProcessStep ProcessEvent Instance
    InstanceUnit Capture VoucherQuote VoucherEntry
""".split()

#: Die Tabellen des alten Kerns, die Migration 216 entfernte und kein Neubau wieder anlegt.
GONE_TABLES = """
    article_process_steps captures instance_units instances order_lines order_units
    process_steps voucher_entries voucher_quotes
""".split()


def back_in(root: pathlib.Path) -> list[str]:
    """Die Dateien des alten Kerns, die unter ``root`` (wieder) stehen."""
    return [f for f in GONE_FILES if (root / f).exists()]


def test_no_file_of_the_old_core_is_back():
    assert not back_in(APP), f"Der alte Kern ist zurück: {back_in(APP)}"


def test_no_model_maps_an_old_table():
    import app.models as models
    from app.core.database import Base

    assert not [m for m in GONE_MODELS if hasattr(models, m)]
    assert not set(GONE_TABLES) & set(Base.metadata.tables)


def test_the_old_tables_are_gone(db):
    """Migration 216 hat die Tabellen entfernt – das Log und der Schema-Wächter kennen sie nicht."""
    from sqlalchemy import inspect

    from app.domain import log
    from tests.test_schema_is_built_by_the_migrations import PENDING_DROP_TABLES

    assert not set(GONE_TABLES) & (set(log.OBJECT) | set(log.TABLE_WORDS) | PENDING_DROP_TABLES)
    assert not set(GONE_TABLES) & set(inspect(db.connection()).get_table_names())


def test_nothing_of_the_old_core_is_registered():
    """Die Registries sind ohne Kern: keine Pflichtfelder des Belegs, der Erfassung oder des
    Schritts; keine Referenz-, Papier- oder Ort-Quelle. Die Wiederholung ist seit E15 neu gebaut
    (``domain/loop``, ``services/loops``): der Takt kennt nur sie, die alte Datei ``services/loop`` bleibt weg."""
    import app.main  # noqa: F401 – alles, was sich anmeldet, hat sich angemeldet
    from app.domain import documents as dd
    from app.services import fields, payroll_exit, reading, tick

    old = {"voucher.original", "voucher.export", "voucher.doc", "capture.photo", "step.document"}
    assert not old & (set(fields.HANDLERS) | set(dd.FIELDS))
    assert not reading.REFERENCES
    # E9: der Ort der Stücke meldet sich wieder an – nur der neue (``services/pieces``), kein alter
    assert all(fn.__module__ == "app.services.pieces" for fn in payroll_exit.HOLDS)
    assert {t.name for t in tick.TASKS} == {"seal", "site", "loop", "mail", "voice", "ai", "files"}
    assert not (APP / "services" / "loop.py").exists()


def test_the_guard_sees_a_file_that_comes_back(tmp_path):
    """Gegen die Bug-Form: eine Datei des Kerns an ihrem Ort wird gesehen."""
    (tmp_path / "services").mkdir()
    (tmp_path / "services" / "kern.py").write_text("")
    assert back_in(tmp_path) == ["services/kern.py"]


def test_an_old_number_does_not_open_but_says_what_it_was(db):
    """Eine Nummer des alten Kerns bleibt vergeben (Etikett, Mail, Log) – geöffnet wird sie nicht:
    die Auflösung sagt «gibt es nicht mehr» (410) statt einen Typ, den keine Ansicht kennt."""
    import pytest
    from sqlalchemy import text

    from app.domain.errors import Gone, NotFound
    from app.models import ObjectRef
    from app.routers.erp import resolve_object

    nr = db.execute(text("SELECT nextval('object_id_seq')")).scalar()
    db.add(ObjectRef(object_id=nr, object_type="article_alt"))
    db.flush()
    with pytest.raises(Gone, match="Artikel"):
        resolve_object(nr, db=db, _=None)
    # Gegenprobe: eine unbekannte Nummer bleibt «nicht gefunden».
    with pytest.raises(NotFound):
        resolve_object(nr + 1, db=db, _=None)
