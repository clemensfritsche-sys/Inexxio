"""►►► **Die bleibenden Teile hängen nicht am Kern** (Bauplan E0, Befund 7). ◄◄◄

Lohn, Zeit, Dokumente, Kommunikation, Rechtstexte, Website und Personen bleiben, wenn der alte
Kern (Prozess, Artikel, Stück, Auftrag, Beleg) entfernt wird (E1). Das geht nur, wenn keiner
ihrer Dienste einen Dienst, ein Fachmodul oder ein Modell des Kerns importiert – **auch nicht
innerhalb einer Funktion** (dort verbarg sich der Zyklus über 69 Dienste). Der Kern meldet
sich stattdessen an (``services/kern``: Aufgaben, Pflichtfelder, Anforderungen …).

Geprüft auf dem Syntaxbaum der Dateien (Importe sind Struktur, kein Verhalten – es gibt
keinen anderen Weg, «importiert nicht» zu prüfen). Gegenprobe (von Hand, Dezember 2026):
``legal._uid`` wieder über ``voucher_head.uid_of`` → rot.
"""

import ast
import pathlib

APP = pathlib.Path(__file__).resolve().parents[1] / "app"

#: ►► **Der alte Kern** – was E1 entfernt (bestandsaufnahme-code §1.2/§1.3). ◄◄
KERN_SERVICES = frozenset("""
    process order_state order_view orders release consumption bom genealogy materialize places
    instances articles article_process article_names flow journey record workstep capture
    sampling loop onshape kern payment_list stripe_pay
    voucher voucher_head voucher_money voucher_rules voucher_input voucher_offer voucher_billing
    voucher_actions voucher_view voucher_docs
""".split())
KERN_DOMAIN = frozenset("""
    modules capture_types statuses loop order_date chain content sampling voucher
""".split())
KERN_MODELS = frozenset("""
    Article ArticleProcessStep Order OrderLine OrderUnit ProcessStep ProcessEvent Instance
    InstanceUnit Capture Voucher VoucherLine VoucherQuote VoucherEntry
""".split())

#: ►► **Was bleibt** – je Teil seine Dienste und Fachmodule. ◄◄ Dazu die drei Registries, über die
#: der Kern sich anmeldet (``tasks``, ``fields``, ``requirements``).
STAYS = {
    "Lohn": ("services", """payroll payroll_docs payroll_exit payroll_final payroll_qst
             payroll_time payroll_view payroll_year pay_slips pay_rates staff_facts employment
             leaving"""),
    "Lohn (Fachschicht)": ("domain", "payroll payroll_federal payroll_time payroll_year "
                                     "staff_facts leaving qst_tariff pain001 iban"),
    "Zeit": ("services", "time_book time_ledger time_entries time_view holidays"),
    "Zeit (Fachschicht)": ("domain", "timekeeping"),
    "Dokumente": ("services", """documents access pages attachments composing signing viewers
                  reading fields requirements"""),
    "Dokumente (Fachschicht)": ("domain", "documents document_states step"),
    "Kommunikation": ("services", """communication mailbox mail_parse sending outbox mail_link
                      mail_layout inquiry newsletter spam login_link"""),
    "Kommunikation (Fachschicht)": ("domain", "communication newsletter"),
    "Rechtstexte": ("services", "legal"),
    "Website": ("services", "site_stats site_stats_view geoip visitor"),
    "Website (Fachschicht)": ("domain", "site_sources"),
    "Personen": ("services", "people address address_book sites geography phone"),
    "Aufgaben": ("services", "tasks"),
}


def _kern_names(pkg: str, node: ast.ImportFrom) -> list[str]:
    """Was dieser Import aus dem Kern holt – relativ (``from . import x``, ``from ..models
    import X``) wie absolut (``from app.services.x import …``)."""
    mod, names = node.module or "", [a.name for a in node.names]
    if node.level == 0:
        if not mod.startswith("app."):
            return []
        parts = mod.split(".")[1:]
    elif node.level == 1:
        parts = [pkg, *([mod] if mod else [])]
    elif node.level == 2:
        parts = mod.split(".") if mod else []
    else:
        return []
    parts = [p for part in parts for p in part.split(".")]
    if not parts:
        return []
    kern = {"services": KERN_SERVICES, "domain": KERN_DOMAIN}.get(parts[0])
    if parts[0] == "models":
        return [n for n in names if n in KERN_MODELS]
    if kern is None:
        return []
    if len(parts) == 1:
        return [n for n in names if n in kern]
    return [".".join(parts[1:])] if parts[1] in kern else []


def _imports(pkg: str, tree: ast.AST) -> list[tuple[int, str]]:
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            found += [(node.lineno, n) for n in _kern_names(pkg, node)]
        elif isinstance(node, ast.Import):
            for a in node.names:
                parts = a.name.split(".")
                if parts[:1] == ["app"] and len(parts) > 2 and (
                        (parts[1] == "services" and parts[2] in KERN_SERVICES)
                        or (parts[1] == "domain" and parts[2] in KERN_DOMAIN)):
                    found.append((node.lineno, a.name))
    return found


def kern_imports() -> list[str]:
    """Jeder Import des Kerns in einem bleibenden Teil – «Teil · Datei:Zeile → was»."""
    out = []
    for part, (pkg, names) in STAYS.items():
        for name in names.split():
            path = APP / pkg / f"{name}.py"
            assert path.exists(), f"{part}: «{pkg}/{name}.py» gibt es nicht – Liste nachziehen."
            for line, what in _imports(pkg, ast.parse(path.read_text())):
                out.append(f"{part} · {pkg}/{name}.py:{line} → {what}")
    return out


def test_what_stays_imports_nothing_of_the_old_core():
    """Kein bleibender Dienst importiert den Kern – oben in der Datei wie in einer Funktion."""
    found = kern_imports()
    assert not found, ("Ein bleibender Teil hängt am Kern (der Kern meldet sich an, "
                       "``services/kern``):\n  " + "\n  ".join(found))


def test_the_guard_sees_every_form_of_import():
    """Der Wächter gegen seine Bug-Formen: relativ, absolut, aus einem Paket, in einer Funktion."""
    src = """
def f():
    from . import voucher_head
    from .places import holds_any
    from ..domain import statuses as st
    from ..models import Document, Order
    from app.services import orders
    import app.services.flow
"""
    found = [w for _, w in _imports("services", ast.parse(src))]
    assert found == ["voucher_head", "places", "statuses", "Order", "orders",
                     "app.services.flow"], found
    assert _imports("services", ast.parse("from . import documents, sites")) == []
