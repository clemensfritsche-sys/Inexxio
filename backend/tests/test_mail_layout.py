"""►►► **Ein Brief – jeder Absender** (``services/mail_layout``) und «erledigt = gelesen». ◄◄◄

Jede Mail des ERP trägt dieselbe Vorlage: Überschrift = Betreff, unterschrieben vom
Menschen im Namen der Gesellschaft (deren Telefon und E-Mail, keine Funktion, mit Bild),
eine automatische Mail vom Unternehmen. **Und was im Verlauf steht, ist was hinausging –
Wort für Wort.** Was im ERP erledigt ist, wird in Gmail gelesen – genau einmal. Jede
Prüfung nennt die Regel und ist gegen ihre Bug-Form gegengeprüft.
"""

import html as h
import io
import random
import re
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.models import Mailbox, Message
from app.schemas.communication import MessageIn
from app.services import communication as comm
from app.services import mail_layout as layout
from app.services import mailbox as mb
from app.services import outbox
from tests.runner import session
from tests.test_mailbox import CH, COMPANY, _gmail, _person

FIRM = layout.Firm(name="INEXXIO GmbH", address=["Waldweg 1", "9546 Tuttwil"],
                   phone="+41 52 378 22 47", tel="+41523782247", email="info@inexxio.com",
                   city="Tuttwil")
LEA = layout.Signer(name="Lea Beispiel")
PUBLIC = Path(__file__).resolve().parents[2] / "frontend" / "public"


def words(text: str) -> list[str]:
    return re.findall(r"\w+", h.unescape(re.sub(r"<[^>]+>", " ", text)))


def inner(html: str) -> str:
    return html.split("<!--inhalt-->")[1].split("<!--/inhalt-->")[0]


def signets(html: str) -> list[str]:
    """Die Bilder der Unterschrift einer Mail – ihre Adressen."""
    return re.findall(r'<img src="([^"]*' + re.escape(layout.SIGNET) + ')"', html)


def test_the_preview_line_says_what_it_is_about():
    """►► Im Posteingang steht der erste richtige Satz, nie «Guten Tag …» (Inhaber 28.12.2026). ◄◄"""
    def seen(lead: str) -> str:
        return re.search(r'opacity:0">([^<]*)<', layout.compose("x", lead, FIRM, LEA).html).group(1)
    assert seen("Guten Tag Herr Muster\n\nIhre Rechnung ist da.") == "Ihre Rechnung ist da."
    assert seen("Sehr geehrte Frau Muster,\nIhre Rechnung ist da.") == "Ihre Rechnung ist da."
    assert seen("Der Kran läuft.\n\nGerne mehr dazu.").startswith("Der Kran läuft."), "ein Satz ist keine Anrede"
    assert seen("Guten Tag") == "Guten Tag" and seen("") == ""


def test_a_link_ends_before_the_punctuation():
    """Bug-Form: «… inexxio.com/agb).» verlinkte Klammer und Punkt mit – der Link ging ins Leere."""
    def href(par: str) -> str:
        return re.search(r'href="([^"]+)"', layout._rich(par)).group(1)
    assert href("Unsere AGB (https://inexxio.com/agb).") == "https://inexxio.com/agb"
    assert href('Siehe "https://inexxio.com/kranbau".') == "https://inexxio.com/kranbau"
    assert href("https://x.ch/a_(b)?c=1&d=2") == "https://x.ch/a_(b)?c=1&amp;d=2"
    assert words(layout._rich("Unsere AGB (https://inexxio.com/agb).")) == words("Unsere AGB (https://inexxio.com/agb).")


def test_the_greeting_of_a_built_mail_is_read_back():
    """Der Textteil grüsst wie das HTML (``mailbox._mime``) – auch, wenn der Mensch den Gruss änderte oder strich."""
    for hello in ("Bis Freitag & danke", ""):
        mail = layout.compose("x", "Guten Tag", FIRM, LEA, extra=layout.Extra(closing=hello))
        assert layout.closing_of(mail.html) == hello
    assert layout.closing_of(layout.compose("x", "y", FIRM, LEA).html) == layout.closing(FIRM)
    assert layout.closing_of(None) is None


def test_the_headline_is_the_subject_without_re():
    mail = layout.compose("Re: Traglast Hallenkran", "Guten Tag", FIRM, LEA)
    assert ">Traglast Hallenkran</h1>" in mail.html
    assert layout.text("AW: Traglast", "x", FIRM, None).startswith("Traglast\n")


def test_the_history_is_the_mail_word_for_word():
    """►►► Verlauf und Mail aus EINER Angabe – auch mit den Bausteinen der Bestätigung.
    Bug-Form: «Danke für Ihre Nachricht» galt als Grussformel und fiel aus der Mail."""
    extra = layout.Extra(call="Eilt es? Dann rufen Sie uns an:")
    lead = "Guten Tag Anna\n\nDanke für Ihre Nachricht.\n\nFällt Ihnen noch etwas ein?"
    mail = layout.compose("Ihre Anfrage", lead, FIRM, None, extra=extra)
    assert words(inner(mail.html)) == words(mail.body)
    assert "Danke für Ihre Nachricht" in mail.body and "Danke für Ihre Nachricht" in mail.html
    assert mail.body in mail.text          # die Textfassung trägt denselben Inhalt
    assert "+41 52 378 22 47" in mail.body and 'href="tel:+41523782247"' in mail.html


def test_a_reply_goes_out_as_it_stands_in_the_history(monkeypatch):
    """Was hinausgeht, ist die Vorlage – als Text UND als HTML, und ``body`` ist ihr Inhalt."""
    db = session()
    try:
        monkeypatch.setattr(mb, "company", lambda _db, _ch: None)
        staff = _person(db, "employee")
        lea = _person(db)
        box = Mailbox(channel=CH, address=COMPANY, owner_object_id=staff.object_id, token="x")
        db.add(box)
        msg = comm.write(db, Message(sender_object_id=staff.object_id, channel=CH,
                                     subject="Re: Seilwinde",
                                     body="Danke, das passt.\n\n\n\nBis bald", created_by=staff.id),
                         {"to": [lea.object_id], "cc": [], "bcc": [], "about": []})
        mime = mb._mime(db, box, msg, None)
        assert mime["From"].startswith(f"{staff.display_name} | INEXXIO")
        html = mime.get_body(("html",)).get_content()
        assert ">Seilwinde</h1>" in html and staff.display_name in html
        assert words(inner(html)) == words(msg.body)
        assert msg.body in mime.get_body(("plain",)).get_content()
    finally:
        db.rollback()
        db.close()


PHOTO = next(iter(layout.PICTURES))


def test_a_picture_stands_where_the_text_names_it():
    """Der Satz allein auf einem Absatz wird das Bild; im Verlauf und im Textteil bleibt er stehen. Mitten in einem Satz
    und bei einem unbekannten Bild bleibt er Text."""
    mail = layout.compose("Übergabe", f"Guten Tag\n\n{PHOTO}\n\nDanach geht es weiter.", FIRM, LEA)
    file = layout.PICTURES[PHOTO].file
    content = inner(mail.html)
    assert content.count("<img ") == 1 and f"/api/v1/mail/picture/{file}" in content and "[Bild" not in content
    assert content.index("Guten Tag") < content.index("<img ") < content.index("Danach")
    assert PHOTO in mail.body and PHOTO in mail.text
    for other in (f"Siehe {PHOTO} oben.", "[Bild: Etwas anderes]"):
        assert "<img " not in inner(layout.compose("x", other, FIRM, LEA).html)
    assert layout.preheader(f"{PHOTO}\n\nHeiri übergibt.") == "Heiri übergibt."


def test_a_picture_travels_in_the_mail(monkeypatch):
    """Hinaus geht das Bild selbst, nicht seine Adresse; ohne Bild bleibt die Mail, wie sie war."""
    db = session()
    try:
        monkeypatch.setattr(mb, "company", lambda _db, _ch: None)
        staff, lea = _person(db, "employee"), _person(db)
        box = Mailbox(channel=CH, address=COMPANY, owner_object_id=staff.object_id, token="x")
        db.add(box)

        def sent(body: str):
            msg = comm.write(db, Message(sender_object_id=staff.object_id, channel=CH, subject="Übergabe", body=body,
                                         created_by=staff.id), {"to": [lea.object_id], "cc": [], "bcc": [], "about": []})
            return mb._mime(db, box, msg, None)
        mime, file = sent(f"Guten Tag\n\n{PHOTO}"), layout.PICTURES[PHOTO].file
        html = mime.get_body(("html",)).get_content()
        assert f'src="cid:{file}"' in html and "/mail/picture/" not in html
        part = next(p for p in mime.walk() if p.get("Content-ID") == f"<{file}>")
        assert part.get_content() == layout.picture_file(file) and part.get_content_disposition() == "inline"
        assert PHOTO in mime.get_body(("plain",)).get_content()
        assert not [p for p in sent("Guten Tag").walk() if p.get_content_maintype() == "image"]
    finally:
        db.rollback()
        db.close()


@pytest.mark.parametrize("mark", list(layout.TILES))
def test_a_tile_shows_picture_words_and_a_button(mark):
    """Der Satz allein auf einem Absatz wird Bild, Satz und Knopf auf die Startseite; das Bild reist mit, die Textfassung
    sagt Satz und Adresse, der Verlauf behält den Satz. Mitten in einem Satz bleibt er Text."""
    tile, home = layout.TILES[mark], layout._home()
    mail = layout.compose("Übergabe", f"Guten Tag\n\n{mark}\n\nDanke.", FIRM, LEA)
    content = inner(mail.html)
    assert content.count("<img ") == 1 and content.count(f'href="{home}"') == 2 and "[Kachel" not in content
    assert tile.title in content and tile.label in content
    html, files = layout.carried(mail.html)
    assert f'src="cid:{tile.picture.file}"' in html and list(files) == [tile.picture.file]
    assert layout.picture_file(tile.picture.file)[:2] == b"\xff\xd8"
    assert mark in mail.body and f"{tile.title}\n{tile.label}: {home}" in mail.text and mark not in mail.text
    assert "<img " not in inner(layout.compose("x", f"Siehe {mark} oben.", FIRM, LEA).html)
    assert layout.preheader(f"{mark}\n\nHeiri übergibt.") == "Heiri übergibt."


def test_only_known_pictures_are_served():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    r = c.get(f"/api/v1/mail/picture/{layout.PICTURES[PHOTO].file}")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and r.content[:2] == b"\xff\xd8"
    assert c.get("/api/v1/mail/picture/geheim.jpg").status_code == 404


def test_a_person_signs_in_the_name_of_the_company_with_a_picture():
    """Wie ein Brief: der Name, darunter die E-Mail des Postfachs und die Nummer der
    Gesellschaft – ohne Funktion – und das Bild daneben (``SIGNET``)."""
    text = layout.text("Offerte", "Hallo", FIRM, layout.Signer("Rita Beispiel"))
    sign = text.split("Beste Grüsse aus Tuttwil\n\n", 1)[1].split("\n")[:3]
    assert sign == ["Rita Beispiel", "+41 52 378 22 47", "info@inexxio.com"]
    assert layout.sender_name(layout.Signer("Rita Beispiel")) == "Rita Beispiel | INEXXIO"
    assert layout.sender_name(None) == "INEXXIO"
    plain = layout.compose("x", "y", FIRM, layout.Signer("Rita Beispiel")).html
    assert len(signets(plain)) == 1


def test_every_mail_signs_through_one_signer():
    """►►► EIN Unterzeichner für jede Mail (``as_signer``) – auch in Beleg- und Dokument-Mails."""
    clemens = SimpleNamespace(display_name="Rita Beispiel", photo_url="https://p/c.jpg")
    assert layout.as_signer(clemens) == layout.Signer("Rita Beispiel")
    assert layout.as_signer(SimpleNamespace(display_name=None, photo_url=None)) == layout.Signer("")
    app = Path(__file__).resolve().parents[1] / "app"
    built = [f.relative_to(app).as_posix() for f in app.rglob("*.py")
             if f.name != "mail_layout.py" and re.search(r"\bSigner\(", f.read_text())]
    assert built == [], f"Unterzeichner an zweiter Stelle gebaut: {built}"


def test_the_picture_is_the_photo_or_the_signet():
    """►►► Genau ein Bild je Mail (U98): das Foto der Person, wenn eines da ist, sonst das Zeichen – beim Menschen ohne
    Foto, beim Unternehmen, ohne Postfach. Bug-Form: eine automatische Mail ohne Bild, oder zwei Bilder."""
    photo = "https://erp.example/api/v1/mail/portrait/p1.png"
    mine = layout.compose("x", "y", FIRM, layout.Signer("Lea Beispiel", photo)).html
    assert mine.count(f'src="{photo}"') == 1 and signets(mine) == []
    mails = [layout.compose("x", "y", FIRM, LEA).html, layout.compose("x", "y", FIRM, None).html,
             layout.compose("x", "y", layout.Firm(name="INEXXIO GmbH"), None).html]
    assert [len(signets(m)) for m in mails] == [1, 1, 1]
    assert len({s for m in mails for s in signets(m)}) == 1


def _signet_problems(raw: bytes) -> list[str]:
    """Was am bewegten Zeichen nicht stimmt – leer: gut."""
    from PIL import Image
    im = Image.open(io.BytesIO(raw))
    frames, times = [], []
    for i in range(getattr(im, "n_frames", 1)):
        im.seek(i)
        frames.append(im.convert("RGBA"))
        times.append(im.info.get("duration", 0))
    first, bad = frames[0], []
    if first.size != (layout.SIGNET_SIZE * 3,) * 2 or len(raw) > 30_000:
        bad.append("Grösse")
    if first.tobytes() != frames[-1].tobytes():
        bad.append("das erste Bild ist nicht das fertige")       # mehr zeigt das klassische Outlook nicht
    if len(frames) < 2 or sum(times[1:-1]) > 1500 or b"NETSCAPE" in raw:
        bad.append("nicht genau einmal kurz bewegt")
    if first.getpixel((0, 0))[3] != 0:
        bad.append("Grund nicht durchsichtig")
    edge = [min((x for x in range(first.width) if first.getpixel((x, y))[3]), default=0) for y in range(20, 130, 5)]
    if any(first.getpixel((x, y))[0] < 200 or first.getpixel((x, y))[1] > 60 for x, y in zip(edge, range(20, 130, 5))):
        bad.append("Saum am Rand")
    return bad


def test_the_signet_moves_once_and_rests():
    """Einmal, kurz, ohne Schleife; das erste Bild ist das fertige; kein Saum auf dunklem Grund."""
    from PIL import Image
    raw = (Path(__file__).resolve().parents[2] / "frontend/public" / layout.SIGNET.lstrip("/")).read_bytes()
    assert _signet_problems(raw) == []
    red, white = (Image.new("RGBA", (150, 150), c) for c in ((229, 26, 20, 255), (255, 255, 255, 255)))
    buf = io.BytesIO()
    white.save(buf, "GIF", save_all=True, append_images=[red], duration=900, loop=0)
    assert _signet_problems(buf.getvalue()) == ["das erste Bild ist nicht das fertige", "nicht genau einmal kurz bewegt",
                                                "Grund nicht durchsichtig", "Saum am Rand"]


def test_a_picture_that_is_gone_becomes_the_signet():
    """Mails von früher fragen ihr Bild unter ``/api/v1/mail/portrait/…`` (``.jpg``, ältere ``.gif``), und das Foto einer
    Person, die nicht mehr hier arbeitet, ist gelöscht – beide bekommen das Zeichen. Bug-Form: ein leeres Bild. Nie für
    immer umgeleitet (301): dieselbe Adresse kann morgen ein Foto sein."""
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        for name in ("abc.jpg", "abc.gif", "abc.png", f"p{'0' * 16}-{'0' * 32}.png"):
            r = c.get(f"/api/v1/mail/portrait/{name}", follow_redirects=False)
            assert r.status_code == 302 and r.headers["location"].endswith(layout.SIGNET), name
        assert c.get("/api/v1/mail/portrait/abc.svg", follow_redirects=False).status_code == 404


def test_an_automatic_mail_is_signed_by_the_company(db):
    """Geschrieben hat sie niemand (``created_by`` leer) – also unterschreibt das
    Unternehmen (``outbox.signer``)."""
    staff, kunde = _person(db, "employee"), _person(db)
    assert outbox.signer(db, Message(sender_object_id=staff.object_id, created_by=None)) is None
    assert outbox.signer(db, Message(sender_object_id=staff.object_id, created_by=7)).name \
        == staff.display_name
    assert outbox.signer(db, Message(sender_object_id=kunde.object_id, created_by=7)) is None
    html = layout.compose("x", "y", FIRM, None).html
    assert "Lea" not in html and ">INEXXIO GmbH</div>" in html


def test_a_typed_closing_is_not_doubled_and_nothing_is_cut():
    body = "Ja, 5 t reichen.\n\nFreundliche Grüsse\nLea"
    mail = layout.compose("x", body, FIRM, LEA)
    assert mail.html.count("Freundliche Grüsse") == 1 and "Lea</p>" in inner(mail.html)
    assert not layout.greeted("Danke für Ihre Nachricht.")


def test_a_light_card_with_logos_that_read_in_every_mode():
    """►► **Leicht** (Richtung E, Inhaber 07.12.2026): eine weisse Karte mit 4 px Radius auf hellem Grau und **einer
    Haarlinie** – im Testmail ohne Linie war die Karte nicht zu sehen. **Die Logos sind ein mittleres Grau auf
    durchsichtigem Grund** (Inhaber 28.12.2026): Gmail kehrt im dunklen Modus Farben um, Bilder nicht (Bug-Form: schwarze
    Logos auf dunkel, oder ein weisses Schild). ◄◄"""
    from PIL import Image
    html = layout.compose("x", "y", FIRM, None).html
    assert f"background:{layout.GROUND}" in html and f"border-radius:{layout.CARD_R}px" in html
    assert layout.CARD_R == layout.BTN_R == 4, "Ecken wie der Kopf der Website"
    card = html.split('class="ix-card', 1)[1].split(">", 1)[0]
    assert f"border:1px solid {layout.LINE}" in card and "ix-line" in card, "Haarlinie um die Karte"

    def light(rgb):
        lin = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in (c / 255 for c in rgb)]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    dark = re.search(r"\.ix-bg\{background:#([0-9A-Fa-f]{6})", layout._DARK)[1]
    grounds = [light(bytes.fromhex(x)) for x in (layout.GROUND.lstrip("#"), dark)]
    logos = [(layout.MARK, layout.MARK_W, layout.MARK_H),
             *((p, layout.FORMER_W, layout.FORMER_H) for p in layout.FORMER.values())]
    for path, wide, high in logos:
        im = Image.open(PUBLIC / path.lstrip("/")).convert("RGBA")
        assert im.size == (3 * wide, 3 * high), f"{path}: dreifach, scharf am Handy"
        px = list(im.getdata())
        assert sum(p[3] == 0 for p in px) > len(px) / 4, f"{path}: durchsichtiger Grund"
        ink = {p[:3] for p in px if p[3] == 255}
        assert ink and all(max(c) - min(c) <= 12 for c in ink), f"{path}: grau"
        for c in ink:
            for g in grounds:
                hi, lo = max(light(c), g), min(light(c), g)
                assert (hi + 0.05) / (lo + 0.05) >= 3, f"{path}: lesbar auf hell und dunkel"


def test_the_greeting_belongs_to_the_text_then_the_signature():
    """►►► **Wie ein Brief** (Inhaber 28.11.2026): der Gruss steht in der Schrift des Textes,
    gleich darunter die Unterschrift – **ohne Strich** (Inhaber 07.12.2026); daneben
    **das Bild der Übergabe** in der Sprache der Mail, der Titel im Bild und im ``alt`` (Inhaber 28.12.2026),
    ganz unten unter der Karte die Fusszeile mit der Anschrift, einmal. Bug-Form: ein
    blasser, abgetrennter Gruss wirkte automatisch; ein Bild, das nur deutsch spricht. ◄◄◄"""
    html = layout.compose("x", "y", FIRM, layout.Signer("Rita Beispiel")).html
    after = html.split("<!--/inhalt-->", 1)[1]
    greet, rest = after.split("Beste Grüsse aus Tuttwil", 1)
    assert 'class="ix-ink"' in greet[-300:] and f"font-size:{layout.TEXT_SIZE}px" in greet[-300:]
    assert "border-top" not in rest.split("Rita Beispiel", 1)[0], "kein Strich vor der Unterschrift"
    sign = rest
    assert sign.index("+41 52 378 22 47") < sign.index("info@inexxio.com") < sign.index("/mail/uebergabe-5-de.png")
    assert "/ueber-uns#uebergabe" in sign and 'alt="Aus HS Steiner wird INEXXIO"' in sign
    foot = sign.split("/mail/uebergabe-5-de.png", 1)[1]
    assert html.count("Waldweg 1") == foot.count("Waldweg 1, 9546 Tuttwil") > 0, "Anschrift nur unten"
    assert "info@inexxio.com" not in foot, "die E-Mail steht nur in der Unterschrift"
    fr = layout.compose("x", "y", FIRM, None, lang="fr")
    assert "/mail/uebergabe-5-fr.png" in fr.html and "/fr/" in fr.html and "Tuttwil" in fr.html
    assert "Succession assurée" in fr.text and "Nachfolge" not in fr.html
    from PIL import Image
    for lang in layout.FORMER:
        im = Image.open(PUBLIC / "mail" / f"uebergabe-5-{lang}.png")
        assert im.size == (3 * layout.PROMO_W, 3 * layout.PROMO_H), f"Bild für {lang}"
        assert im.convert("RGBA").getpixel((0, 0))[3] == 0, "die Schräge steckt im Bild, der Grund ist durchsichtig"
    assert layout.PROMO_H == layout.SIGNET_SIZE, "so hoch wie das Zeichen"
    nowhere = layout.Firm(name="INEXXIO GmbH")
    assert "Beste Grüsse\n" in layout.text("x", "y", nowhere, None), "ohne Ort ohne «aus»"
    assert "betrifft Ihr Konto" not in html

def test_the_head_is_the_subject_alone():
    """►► **Oben steht nur der Betreff** (Inhaber 28.12.2026): die Logos daneben drängten sich vor. ◄◄"""
    html = layout.compose("Danke für Ihre Anfrage", "y", FIRM, None).html
    top = html.split('class="ix-card', 1)[1].split("<!--inhalt-->", 1)[0]
    assert ">Danke für Ihre Anfrage</h1>" in top and "border-top" not in top
    assert "<img" not in top and "<a " not in top
    assert '<!--[if mso]><table role="presentation" width="600"' in html


def test_the_footer_is_one_quiet_line():
    """►► **Eine ruhige Zeile unter der Karte** (Inhaber 28.12.2026): links INEXXIO, rechts «ehemals HS Steiner», ein Klick
    führt zur Website; dazwischen Tätigkeiten und Anschrift. ◄◄ Am Handy steht derselbe Text unter den Logos – sichtbar
    ist er immer genau einmal, auch in Outlook am Computer (Bug-Form: die Anschrift zweimal oder nie)."""
    off = layout.Unsubscribe("https://inexxio.com/x", "Weil Sie angemeldet sind.", "Abmelden")
    foot = layout.compose("x", "y", FIRM, LEA, unsubscribe=off).html.split("/mail/uebergabe-5-de.png", 1)[1]
    logos = re.findall(r'<a [^>]*href="(http[^"]+)"[^>]*><img [^>]*src="([^"]+)"[^>]*alt="([^"]+)"', foot)
    assert [alt for *_, alt in logos] == ["INEXXIO", "ehemals HS Steiner"]
    assert logos[0][1].endswith(layout.MARK) and logos[1][1].endswith(layout.FORMER["de"])
    wide = re.search(r'<td class="ix-wide ix-t3"[^>]*>(.*?)</td>', foot)[1]
    low, words = re.search(r'<div class="ix-low ix-t3" style="([^"]*)">(.*?)</div>', foot).groups()
    assert wide == words and "Waldweg 1, 9546 Tuttwil" in words and "Abmelden" in words
    assert re.sub(r"<[^>]+>|&nbsp;", " ", words).split()[:5] == ["Kranbau", "|", "Fahrzeugbau", "|", "Service"]
    assert "display:none" in low and "mso-hide:all" in low
    assert ".ix-wide{display:none!important}" in foot + layout._DARK and ".ix-low{display:block!important}" in layout._DARK


def test_two_beside_each_other_stack_on_a_phone():
    """►► **Unterschrift und Bild** stehen nebeneinander und rutschen am Handy von selbst
    untereinander: Höchstbreite statt fester Breite, ohne Media Query. Zusammen füllen sie den Inhalt genau (Bug-Form:
    1 px zu breit – am Computer untereinander). Outlook bekommt eine Tabelle, die aufgeht. ◄◄"""
    html = layout.compose("x", "y", FIRM, LEA).html
    widths = [int(w) for w in re.findall(r"display:inline-block;width:100%;max-width:(\d+)px", html)]
    assert widths == [layout.INNER - layout.PROMO_W, layout.PROMO_W]
    # Am schmalsten Handy (320 px: 12 px aussen, Haarlinie, Rand) ragt kein Bild über die Karte.
    narrow = int(re.search(r"max-width:350px\)\{\.ix-pad\{padding-left:(\d+)px", html)[1])
    inside = 320 - 24 - 2
    assert layout.PROMO_W <= inside - 2 * narrow and layout.MARK_W + 28 + layout.FORMER_W <= inside
    outlook = re.sub(r"<!--\[if mso\]>(.*?)<!\[endif\]-->", r"\1", html)
    for tag in ("table", "tr", "td"):
        assert len(re.findall(rf"<{tag}[ >]", outlook)) == outlook.count(f"</{tag}>"), tag


def test_every_link_opens_a_new_window():
    """Ein Link der Mail öffnet ein neues Fenster – im Text, in der Unterschrift, im Streifen."""
    html = layout.compose("x", "Siehe https://inexxio.com/krantechnik", FIRM, None).html
    links = re.findall(r'<a [^>]*href="https?://[^"]*"[^>]*>', html)
    assert links and all('target="_blank"' in a for a in links), links


def test_what_is_done_in_the_erp_is_read_in_gmail_once(monkeypatch):
    """Beantwortet → «UNREAD» weg, genau einmal; Offenes bleibt ungelesen."""
    db = session()
    calls: list[list[str]] = []
    try:
        monkeypatch.setattr(mb, "company_address", lambda _db, _key: COMPANY)
        monkeypatch.setattr(mb, "_company_addresses", lambda _db: {COMPANY: 999999990})
        monkeypatch.setattr(mb, "_access", lambda _mb: "token")
        monkeypatch.setattr(mb.httpx, "post", lambda url, **kw: calls.append(kw["json"]["ids"])
                            or SimpleNamespace(status_code=204))
        staff = _person(db, "employee")
        box = Mailbox(channel=CH, address=COMPANY, owner_object_id=staff.object_id, token="x")
        db.add(box)
        db.flush()
        tag = random.randint(1, 10**9)
        done = _gmail("x@kunde.ch", to=COMPANY, subject=f"Seil {tag}", rfc=f"<a{tag}@k>")
        still = _gmail("y@kunde.ch", to=COMPANY, subject=f"Kran {tag}", rfc=f"<c{tag}@k>")
        answer = _gmail(COMPANY, to="x@kunde.ch", subject=f"Re: Seil {tag}",
                        labels=("SENT",), rfc=f"<b{tag}@i>")
        now = int(time.time() * 1000)
        for i, raw in enumerate((done, still, answer)):
            raw["internalDate"] = str(now - 60_000 + i * 1000)     # heute, nicht 2025
        for raw in (done, still, answer):
            mb.ingest(db, box, raw)
        mb._mark_read(db, box)
        assert calls == [[done["id"]]]
        mb._mark_read(db, box)
        assert len(calls) == 1          # genau einmal
    finally:
        db.rollback()
        db.close()


def test_the_mailbox_may_mark_mails_read():
    """Ohne ``gmail.modify`` liesse sich «UNREAD» nicht entfernen."""
    assert "gmail.modify" in mb.SCOPES and "gmail.readonly" not in mb.SCOPES


def test_an_internal_message_still_needs_no_mailbox():
    """Die Vorlage gilt für Mails – eine interne Nachricht geht nirgends hinaus."""
    db = session()
    try:
        staff = _person(db, "employee")
        other = _person(db, "employee")
        m = comm.create(db, MessageIn(channel="intern", to=[other.object_id], subject="Frage",
                                      body="Kannst du?"), staff)
        assert not m.outgoing and m.html is None
    finally:
        db.rollback()
        db.close()


def test_the_mail_is_one_centered_column():
    """600 px, mittig – und dieselben Elemente tragen im dunklen Modus die dunkle Palette."""
    html = layout.compose("x", "y", FIRM, LEA).html
    assert 'align="center"' in html and "max-width:600px" in html
    dark = html.split("prefers-color-scheme:dark", 1)[1]
    for cls in (".ix-bg", ".ix-card", ".ix-ink", ".ix-line", ".ix-btn"):
        assert cls in dark
    assert 'class="ix-ink' in html and 'class="ix-bg' in html

def test_the_inquiry_subject_is_always_the_same_word():
    """Was jemand schreibt, steht nie im Betreff (Bug-Form: Spam schrieb ihn mit –
    «Anfrage: Hi, kam dashur të di çmimin tuaj»)."""
    from app.services import inquiry
    assert inquiry.SUBJECT == "Anfrage"
    assert not hasattr(inquiry, "subject_of")
