# ruff: noqa: F811 – die Fixtures kommen aus den Tests der Etappen E12 und E14
"""►►► **Schild, Geräteseite, Eigentum anderer, Google-Liste** (Produkte, Stufe 3 bis 5). ◄◄◄

Offen ist die Geräteseite für jeden, der vor dem Gerät steht: was sie nie sagen darf, prüft dieser Test zuerst."""

from __future__ import annotations

from decimal import Decimal as D
from types import SimpleNamespace

import pytest
from starlette.datastructures import Headers

from app.domain import tag
from app.domain.errors import Conflict, Invalid, NotFound, TooMany
from app.models import Message, WebOrder
from app.services import (assets, conformity, device, documents, feed, fields, inquiry, piece_owner, pieces, plates, qrbill, sales, shop, sites, visitor, web_orders)
from app.services.inventory import Inventory
from tests.factories import document, fill_conformity, new_firm, party
from tests.test_e12_womit import PART, _article, _done, _order, bar, db, staff  # noqa: F401
from tests.test_jahresabschluss import book
from tests.test_konformitaet import CRANE
from tests.test_verkauf_ab_lager import _bought, _stock, _today, mails, open_shop, service  # noqa: F401


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.setattr(visitor, "_hits", {})


def _ask(ip="1.1.1.1"):
    return SimpleNamespace(headers=Headers({"x-forwarded-for": ip}), client=SimpleNamespace(host=ip), url=SimpleNamespace(path="/"))


def _piece(db, staff, name="Heukran", **kw):
    found = _article(db, staff, PART, name)
    return pieces.receive(db, staff, found, pieces.Incoming(origin="found", count=1, reason="Bestand", **kw))[0]


def _shown(db, found, monkeypatch, price="540"):
    """Der Artikel steht als Teil auf der Website."""
    monkeypatch.setattr(sales, "picture_of", lambda *a, **k: SimpleNamespace(file_id=1))
    sales.update(db, found, {"place": "teile-kran", "price_from": D(price)})


# ── Der Code ────────────────────────────────────────────────────────────────────────────────────────

def test_every_piece_has_its_own_code_and_typing_is_forgiving(db, staff):
    a, b = _piece(db, staff), _piece(db, staff)
    assert tag.clean(a.tag_code) == a.tag_code != b.tag_code
    assert device.match(db, f"{a.object_id}", f" {a.tag_code[:3].lower()}-{a.tag_code[3:]} ") is a
    assert device.match_ref(db, f"{a.object_id}-{a.tag_code}") is a
    for number, code in ((a.object_id, b.tag_code), (a.object_id, ""), ("abc", a.tag_code), (None, None), (9 * 10**30, a.tag_code)):
        assert device.match(db, number, code) is None


def test_a_wrong_code_and_an_unknown_number_sound_the_same(db, staff):
    """Bug-Form: «falscher Code» verrät, dass es die Nummer gibt."""
    a = _piece(db, staff)
    said = set()
    for number in (a.object_id, 999999998):
        with pytest.raises(NotFound) as e:
            device.find(db, _ask(), number, "ZZZZZZ")
        said.add(e.value.message if hasattr(e.value, "message") else str(e.value))
    assert len(said) == 1


def test_only_wrong_tries_count_and_a_stranger_locks_nobody_out(db, staff):
    """Bug-Form: 30 Aufrufe des Besitzers, oder 30 falsche eines Fremden, und die Seite ist zu."""
    a = _piece(db, staff)
    for _ in range(80):
        assert device.find(db, _ask(), a.object_id, a.tag_code) is a
    for _ in range(device.WRONG):
        with pytest.raises(NotFound):
            device.find(db, _ask("2.2.2.2"), a.object_id, "ZZZZZZ")
    with pytest.raises(TooMany):
        device.find(db, _ask("2.2.2.2"), a.object_id, a.tag_code)
    assert device.find(db, _ask("3.3.3.3"), a.object_id, a.tag_code) is a


# ── Was offen steht ─────────────────────────────────────────────────────────────────────────────────

def test_the_page_never_names_customer_place_or_designation(db, staff):
    p = _piece(db, staff, designation="Hof Geheim")
    seen = repr(device.view(db, p, "de"))
    assert "Heukran" in seen and "Geheim" not in seen and "Beispiel" not in seen
    assert device.view(db, p, "de")["year"] is None and device.view(db, p, "de")["papers"] == []


def test_year_and_capacity_only_from_the_confirmed_folder(db, staff):
    p = _piece(db, staff)
    fill_conformity(db, staff, p, **CRANE)
    assert device.facts_of(db, p) == (2027, "500")
    assert [x.key for x in device.papers_of(db, p)] == ["manual"]          # die Erklärung erst, wenn sie unterschrieben ist


def test_the_most_exact_manual_wins_and_a_closed_one_never_shows(db, staff):
    p = _piece(db, staff)
    general, own = (document(db, mime="application/pdf", name=n) for n in ("Allgemein", "Genau"))
    fields.apply(db, actor=staff, doc=general, object_id=p.article_object_id, part=None, field=device.MANUAL_FIELD)
    assert device.manual_of(db, p).id == general.id
    fields.apply(db, actor=staff, doc=own, object_id=p.object_id, part=None, field=device.MANUAL_FIELD)
    assert device.manual_of(db, p).id == own.id
    own.viewers = [staff.object_id]
    db.flush()
    assert device.manual_of(db, p).id == general.id
    with pytest.raises(Invalid):
        fields.apply(db, actor=staff, doc=own, object_id=p.object_id, part=None, field=device.MANUAL_FIELD)


def test_the_file_name_never_names_the_customer(db, staff):
    p = _piece(db, staff)
    doc, _ = documents.file(db, raw=b"%PDF-1.4 Anleitung", filename="Hof Geheim.pdf", mime="application/pdf", art="Betriebsanleitung",
                            name="Anleitung Hof Geheim", source="file", refs=[], actor=staff, viewers=None)
    fields.apply(db, actor=staff, doc=doc, object_id=p.object_id, part=None, field=device.MANUAL_FIELD)
    raw, mime, headers = device.paper(db, p, "manual")
    assert raw.startswith(b"%PDF") and mime == "application/pdf" and "Geheim" not in repr(headers)
    with pytest.raises(NotFound):
        device.paper(db, p, "conformity")


def test_a_scrapped_device_says_so(db, staff):
    p = _piece(db, staff)
    assert not device.view(db, p, "de")["scrapped"]
    pieces.scrap(db, staff, p, "Riss im Ausleger")
    assert device.view(db, p, "de")["scrapped"]


# ── Teile am Gerät ──────────────────────────────────────────────────────────────────────────────────

def test_parts_are_what_is_built_in_and_on_the_website(db, staff, bar, monkeypatch):
    article, stange = bar
    order, (unit, twin) = _order(db, staff, [{"article": article.object_id, "quantity": "1"}])
    _done(db, staff, order, unit, stange)
    assert device.parts_of(db, unit, "de") == []                           # nicht auf der Website: nicht hier
    _shown(db, article, monkeypatch)
    assert [p.number for p in device.parts_of(db, unit, "de")] == [article.object_id]
    assert [p.number for p in device.parts_of(db, twin, "de")] == [article.object_id]      # vom gleichen Gerät gelernt


def test_an_order_and_an_inquiry_carry_the_device(db, staff, open_shop):
    p = _piece(db, staff)
    found, row, _ = _stock(db, staff)
    total = row.price_from + shop.shipping(sites.operator(db), row, 1)
    ref = f"{p.object_id}-{p.tag_code}"
    note = web_orders.start(db, article=found.object_id, count=1, pickup=False, lang="fr", expected=total, device=ref)[0]
    assert note.device_object_id == p.object_id and "pour l’appareil 100" in web_orders._text(note, "Rinne")
    wrong = web_orders.start(db, article=found.object_id, count=1, pickup=False, lang="de", expected=total, device=f"{p.object_id}-ZZZZZZ")[0]
    assert db.get(WebOrder, wrong.id).device_object_id is None
    inq, errors = inquiry.read({"name": "A", "email": "a@example.org", "message": "", "device": ref}, [])
    assert not errors
    inquiry.with_price(db, inq)
    msg = inquiry.record(db, inq, "CH")
    assert f"Gerät: {p.object_id} Heukran" in msg.body and db.get(Message, msg.id).wish["device"] == p.object_id


def test_a_bought_part_belongs_to_the_device_from_then_on(db, staff, open_shop, monkeypatch):
    p = _piece(db, staff)
    monkeypatch.setattr(sales, "picture_of", lambda *a, **k: SimpleNamespace(file_id=1))
    found, _, _ = _stock(db, staff)
    note, order = _bought(db, open_shop, found)
    assert device.parts_of(db, p, "de") == []
    note.device_object_id = p.object_id
    db.flush()
    assert [x.number for x in device.parts_of(db, p, "de")] == [found.object_id]


# ── Schilder ────────────────────────────────────────────────────────────────────────────────────────

def test_a_type_plate_only_for_what_we_built_and_only_with_recorded_values(db, staff):
    """Bug-Form: ein fremdes Gerät mit unserem Typenschild macht uns zum Hersteller."""
    p = _piece(db, staff)
    fill_conformity(db, staff, p, **CRANE)
    for kind in ("machine", "gripper"):
        with pytest.raises(Conflict, match="gebaut"):
            plates.plate_html(db, p, kind)
    paper = plates.plate_html(db, p, "service")
    assert "Betreut durch" in paper and "Baujahr" not in paper and 'aria-label="CE"' not in paper
    own = SimpleNamespace(**{k: getattr(p, k) for k in ("id", "object_id", "tag_code", "article_object_id", "version_n",
                                                        "company_object_id")}, origin="made")
    paper = plates.plate_html(db, own, "machine")
    assert "2027" in paper and "500 kg" in paper and p.tag_code in paper and 'aria-label="CE"' not in paper
    assert "Eigengewicht" in plates.plate_problem(db, own, "gripper")
    conformity.set_data(db, staff, p, {**CRANE, "mass_kg": "85.5", "eu": True})
    assert "85.5 kg" in plates.plate_html(db, own, "gripper") and 'aria-label="CE"' in plates.plate_html(db, own, "machine")


def test_label_and_plate_carry_the_same_address(db, staff):
    p = _piece(db, staff)
    url = pieces.tag_url(p)
    assert url.endswith(f"/{p.object_id}/{p.tag_code}")
    assert all(f'aria-label="{url}"' in x for x in (plates.label_html(db, p), plates.plate_html(db, p, "component")))


def test_the_code_keeps_the_domain_lower_case_and_stays_small():
    """Android vergleicht die Domain buchstabengenau. Fehlerform: alles gross (öffnet nicht überall)."""
    svg = qrbill.plain_svg("https://id.inexxio.com/", "100000825", "/K7M2Q9", error="q")
    assert 'aria-label="https://id.inexxio.com/100000825/K7M2Q9"' in svg and 'viewBox="-4 -4 41 41"' in svg


def test_the_deploy_says_which_address_the_code_opens(db, staff, monkeypatch):
    p = _piece(db, staff)
    monkeypatch.setattr(pieces, "get_settings", lambda: SimpleNamespace(tag_base_url="https://id.inexxio.com/"))
    assert pieces.tag_url(p) == f"https://id.inexxio.com/{p.object_id}/{p.tag_code}"
    monkeypatch.setattr(pieces, "get_settings", lambda: SimpleNamespace(tag_base_url=""))
    assert pieces.tag_url(p) == f"{sites.website_url()}/{p.object_id}/{p.tag_code}"


# ── Eigentum anderer ────────────────────────────────────────────────────────────────────────────────

def test_what_belongs_to_another_is_sold_but_never_our_stock(db, staff):
    heiri = new_firm(db, "Heiri Muster AG")
    found = _article(db, staff, PART, "Hydraulikpumpe")
    theirs, = pieces.receive(db, staff, found, pieces.Incoming(origin="found", count=1, reason="Regal", owner=heiri.object_id))
    ours, = pieces.receive(db, staff, found, pieces.Incoming(origin="found", count=1, reason="Regal"))
    assert {p.id for p in shop.free(db, found.object_id)} >= {theirs.id, ours.id}
    inv = Inventory(book(db, sites.by_object_id(db, theirs.company_object_id)), pieces.clock.today().year)
    assert [i.object_id for i in inv.stock] == [ours.object_id]
    assert [(i.object_id, i.value) for i in inv.foreign] == [(theirs.object_id, None)] and "Heiri" in inv.foreign[0].owner
    piece_owner.change(db, staff, theirs, None)
    assert piece_owner.now(db, theirs)[0] is None


def test_who_may_own_a_piece(db, staff):
    p, firm = _piece(db, staff), new_firm(db, "Fremd AG")
    ours, second = sites.operator(db).object_id, new_firm(db, "Zweite", "GmbH", own=True)
    for wrong in (p.article_object_id, second.object_id):
        with pytest.raises(Invalid) as e:
            piece_owner.change(db, staff, p, wrong)
        assert e.value.field == "owner"
    piece_owner.change(db, staff, p, firm.object_id)
    assert piece_owner.at(db, [p.id]) == {p.id: firm.object_id}
    piece_owner.change(db, staff, p, ours)                                 # unsere Nummer heisst dasselbe wie leer
    assert piece_owner.at(db, [p.id]) == {} and piece_owner.now(db, p)[0] is None
    came, = pieces.receive(db, staff, _article(db, staff, PART, "Bolzen"), pieces.Incoming(origin="supplier", count=1, party=firm.object_id, owner=ours))
    assert piece_owner.at(db, [came.id]) == {}
    guest, = pieces.receive(db, staff, _article(db, staff, PART, "Motor"), pieces.Incoming(origin="customer", count=1, party=party(db, "K").object_id))
    with pytest.raises(Conflict):
        piece_owner.change(db, staff, guest, firm.object_id)


def test_a_split_keeps_the_owner(db, staff, bar):
    firm = new_firm(db, "Fremd AG")
    piece_owner.change(db, staff, bar[1], firm.object_id)
    child = pieces.split(db, staff, bar[1], "2")
    assert piece_owner.at(db, [child.id]) == {child.id: firm.object_id} and child.tag_code != bar[1].tag_code


# ── Kanäle ──────────────────────────────────────────────────────────────────────────────────────────

def test_the_google_list_is_empty_until_the_shop_is_open(db, staff, open_shop, monkeypatch):
    monkeypatch.setattr(sales, "picture_of", lambda *a, **k: SimpleNamespace(file_id=1))
    found, _, _ = _stock(db, staff, name="Rinne & Co")
    nr = str(found.object_id)
    xml = feed.google(db, "fr")
    assert f"<g:id>{nr}</g:id>" in xml and "Rinne &amp; Co" in xml and "540.00 CHF" in xml and f"/fr/produits/rinne-co-{nr}" in xml
    big, _, _ = _stock(db, staff, name="Trommel", kg="900")
    assert str(big.object_id) not in feed.google(db, "de")                 # nur abholen
    shop.update(db, staff, {"open": False})
    assert "<item>" not in feed.google(db, "de")


def test_the_euro_price_needs_a_franc_price_and_no_slip(db, staff, open_shop):
    found, _, _ = _stock(db, staff)
    sales.update(db, found, {"price_eur": D("510")})
    assert sales.of(db, found).price_eur == D("510")
    with pytest.raises(Invalid) as e:
        sales.update(db, found, {"price_eur": D("5.10")})
    assert e.value.field == "price_eur"
    assert sales.update(db, found, {"price_from": None}).price_eur is None


def test_the_model_for_the_website_is_small_and_a_glb(db, staff, open_shop):
    found, _, _ = _stock(db, staff)
    for raw in (b"ISO-10303-21;", b"glTF" + b"x" * sales.MODEL_MAX):
        with pytest.raises(Invalid):
            sales.set_model(db, found, raw)
    sales.set_model(db, found, b"glTF klein")
    assert sales.model(db, found.object_id) == b"glTF klein"
    sales.drop_model(db, found)
    with pytest.raises(NotFound):
        sales.model(db, found.object_id)


def test_a_foreign_machine_is_never_our_asset(db, staff):
    press = pieces.receive(db, staff, _article(db, staff, {**PART, "asset": True}, "Presse"),
                           pieces.Incoming(origin="found", count=1, reason="Bestand"))[0]
    piece_owner.change(db, staff, press, new_firm(db, "Fremd AG").object_id)
    assert assets.problem(db, press) == "Das Stück gehört nicht uns."
