"""►►► **Eine Mail spricht die Sprache ihrer Empfängerin** (``services/mail_link.language_of``). ◄◄◄

Briefkopf, Knopf, Gruss, Fuss, Link und Text einer automatischen Mail – und die Vorschau zeigt dasselbe wie der
Versand. Gegen echtes PostgreSQL, ohne Netz, je Regel gegen ihre Fehlerform."""

from datetime import date
from pathlib import Path

import pytest

from app.core import clock
from app.domain import communication as dc
from app.domain import money, tongue
from app.models import Message
from app.schemas.communication import MessageIn
from app.services import communication, mail_layout, mail_link, mailbox, payments
from app.services import newsletter as nl
from tests import test_karte_erstatten as erstatten
from tests import test_sending as senden
from tests.factories import new_person

db = senden.db
#: Je Sprache: ein Wort des Briefkopfs, der Knopf eines freien Dokuments, der Anfang des Grusses, die Anrede.
SAYS = {"de": ("ehemals HS Steiner", "Brief ansehen", "Beste Grüsse", "Guten Tag"), "fr": ("anciennement HS Steiner", "Voir le document", "Meilleures salutations", "Bonjour"),
        "en": ("formerly HS Steiner", "View document", "Best regards", "Hello"), "it": ("già HS Steiner", "Vedi il documento", "Cordiali saluti", "Buongiorno")}


def _speaking(db, lang):
    p = new_person(db, "user")
    p.language = lang
    db.flush()
    return p


def _mail(db, staff, to, **kw):
    return MessageIn(channel=senden._channel(db, staff), to=[p.object_id for p in to], subject="Unterlagen",
                     body="Text", **kw)


@pytest.mark.parametrize("lang", tongue.LANGUAGES)
def test_head_button_and_closing_follow_the_recipient(db, lang):
    """Bug-Form: der Knopf «Brief ansehen» und das deutsche «ehemals» in einer französischen Mail. Vorschau = Versand,
    und der Nur-Text-Teil trägt denselben Gruss."""
    staff = senden._staff(db)
    to = _speaking(db, lang)
    paper = senden._doc(db, staff)
    paper.language = lang                     # das Papier spricht wie die Person – weicht es ab: test_geld_sprachen
    db.flush()
    data = _mail(db, staff, [to], documents=[paper.object_id])
    shown = communication.preview(db, data, staff)
    msg = communication.create(db, data, staff)
    head, button, closing, _ = SAYS[lang]
    for html in (shown, msg.html):
        assert f'<html lang="{lang}"' in html and mail_layout.FORMER[lang] in html
        assert head in html and button in html and closing in html
        for other in set(SAYS) - {lang}:
            assert SAYS[other][1] not in html and SAYS[other][2] not in html
    box = mailbox.usable(db, msg.channel)
    plain = mailbox._mime(db, box, msg, None).get_body(("plain",)).get_content()
    assert closing in plain


def test_recipients_of_different_languages_get_german_and_copies_do_not_count(db):
    fr, it, en = (_speaking(db, x) for x in ("fr", "it", "en"))
    of = lambda *people: mail_link.language_of(db, [p.object_id for p in people])   # noqa: E731
    assert of(fr) == "fr" and of(fr, _speaking(db, "fr")) == "fr"
    assert of(fr, it) == "de" and of() == "de"
    staff = senden._staff(db)
    msg = communication.create(db, _mail(db, staff, [fr], cc=[en.object_id]), staff)
    assert '<html lang="fr"' in msg.html


@pytest.mark.parametrize("langs,says", [(("fr", "fr"), "fr"), (("fr", "it"), "de")])
def test_a_circular_has_one_text_and_one_language(db, langs, says):
    """Bug-Form: «Bonjour» über einem Text, den eine Italienerin auch bekommt."""
    staff = senden._staff(db)
    people = [_speaking(db, x) for x in langs]
    first = communication.create(db, _mail(db, staff, people, delivery="circular"), staff)
    for m in db.query(Message).filter(Message.group_id == first.id):
        assert m.body.startswith(SAYS[says][3] + " ") and f'<html lang="{says}"' in m.html


def test_the_newsletter_footer_speaks_too(db):
    assert nl.footer(5, "fr").label == nl.said("fr")["unsubscribe"] != nl.WORDS["unsubscribe"]
    assert nl.footer(5).label == nl.WORDS["unsubscribe"]


def test_the_draft_says_what_will_go_out(db):
    """Der Gruss, den der Entwurf zeigt, ist der, der hinausgeht."""
    staff = senden._staff(db)
    fr = _speaking(db, "fr")
    letter = communication.letter(db, senden._channel(db, staff), [fr.object_id], [], None, staff)
    msg = communication.create(db, _mail(db, staff, [fr]), staff)
    assert letter.language == "fr" and letter.hello == "Bonjour" and letter.closing in msg.html


@pytest.mark.parametrize("lang,subject,day", [("fr", "Paiement reçu – Facture", "1er mars 2027"),
                                              ("en", "Payment received – Invoice", "1 March 2027"),
                                              ("it", "Pagamento ricevuto – Fattura", "1° marzo 2027")])
def test_the_payment_confirmation_is_fully_translated(db, monkeypatch, lang, subject, day):
    staff = senden._staff(db)
    paper, voucher, _ = erstatten._sent_invoice(db, staff)
    from app.services import people
    people.by_object_id(db, voucher.party_object_id).language = lang
    db.flush()
    event = payments.record(db, staff, voucher, day=clock.today(), amount=erstatten.D("1037.76"), method="bank")
    payments.confirm(db, staff, event)
    [mail] = db.query(Message).filter(Message.subject == f"{subject} {paper.object_id:09d}").all()
    assert mail.body.startswith(SAYS[lang][3]) and clock.written(event.doc_date, lang) in mail.body
    for german in ("Zahlung", "Rechnung", "Auftrag", "ansehen", "Vielen Dank", "Grüsse"):
        assert german not in mail.body and german not in mail.html
    assert clock.written(date(2027, 3, 1), lang).replace("\u00a0", " ") == day


def test_every_sentence_of_the_confirmation_stands_in_every_language():
    about = {"order": "1", "invoice": None}
    for lang in tongue.LANGUAGES[1:]:
        for kind in payments.CONFIRMABLE:
            for invoice in (None, "2"):
                for card in (False, True):
                    kw = {**about, "invoice": invoice}
                    german = payments.confirm_lead(kind, amount="X", day="Y", card=card, **kw)
                    with tongue.speaking(lang):
                        assert payments.confirm_lead(kind, amount="X", day="Y", card=card, **kw) != german
                        assert payments.confirm_subject(kind, **kw) != german
    assert money.REFUND in payments.CONFIRMABLE


def test_every_language_has_its_own_logo_image():
    folder = Path(__file__).resolve().parents[2] / "frontend/public"
    assert set(mail_layout.FORMER) == set(tongue.LANGUAGES) and len(set(mail_layout.FORMER.values())) == 4
    assert all((folder / path.lstrip("/")).is_file() for path in mail_layout.FORMER.values())


@pytest.mark.parametrize("closing", ["Beste Grüsse", "Meilleures salutations de Rorbas", "Cordiali saluti", "Kind regards", "Salutations"])
def test_a_typed_closing_is_known_in_every_language(closing):
    assert dc.is_greeting(closing)


@pytest.mark.parametrize("line", ["Salut Pierre, la grue est prête", "Saluto", "Cordial"])
def test_a_sentence_is_no_closing(line):
    assert not dc.is_greeting(line)
