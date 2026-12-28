"""►►► **Eine Mail von Gmail lesen – ohne Netz, ohne Datenbank.** ◄◄◄

Was ``mailbox`` aus einer Gmail-Nachricht macht: Text und Zitat (``text_and_quote``, HTML zu
Text mit den Adressen seiner Links, das Zitat abgetrennt – ``split_quote``), die Anhänge (``_attachments``), ob sie in
den Verlauf gehört (``belongs``), worauf sie antwortet (``answered_ids``), was nie gelesen wird (``NEVER``). Reine Funktionen – darum auch einzeln prüfbar.
"""

import base64
import re
from collections import Counter
from dataclasses import dataclass
from email.utils import parseaddr
from html.parser import HTMLParser
from typing import Any, Optional

from ..domain import communication as dc


MAX_BODY = 20_000


#: ►► **Gesucht wird in einer kurzen Fassung** (``_short``): so viele Zeichen insgesamt und je Zeile. Das Muster
#: kostet mit der Länge einer Zeile ein Vielfaches – der Text selbst wird nie gekürzt. ◄◄
SEARCH_MAX, SEARCH_LINE = 100_000, 300


#: Nie abgleichen: Entwürfe, Spam, Papierkorb.
NEVER = {"DRAFT", "SPAM", "TRASH"}


#: Was Gmail selbst als Massenpost einordnet. «Benachrichtigungen» (``CATEGORY_UPDATES``) gehört nicht dazu: dort
#: landen auch Rechnungen, Bestellungen und gewöhnliche Antworten.
BULK_LABELS = {"CATEGORY_PROMOTIONS", "CATEGORY_SOCIAL", "CATEGORY_FORUMS"}


_ROBOT = re.compile(r"(no-?reply|do-?not-?reply|mailer-daemon|postmaster|bounce)", re.I)


def _bulk(labels: set[str], head: dict[str, str], addr: str) -> bool:
    """Massenpost: Gmails eigene Einordnung, die üblichen Köpfe automatischer Mails, und Absender,
    die niemand liest."""
    auto = head.get("auto-submitted", "no").lower()
    return bool(labels & BULK_LABELS or "list-unsubscribe" in head
                or head.get("precedence", "").lower() in {"bulk", "list", "junk"}
                or auto != "no" or _ROBOT.search(addr.split("@")[0]))


def auto_reply(head: dict[str, str]) -> bool:
    """Eine Abwesenheitsnotiz oder eine andere selbsttätige Antwort – sie sagt nichts und erledigt nichts."""
    return (head.get("auto-submitted", "").lower().startswith("auto-replied")
            or "x-autoreply" in head or "x-autorespond" in head
            or head.get("precedence", "").lower() == "auto_reply")


def proven(headers: list[dict[str, str]], addr: str) -> bool:
    """►►► **Kommt die Mail wirklich von dieser Domain?** ◄◄◄ Gelesen wird nur Googles eigener Befund: der oberste Kopf
    ``Authentication-Results`` von ``mx.google.com`` – einen gleichnamigen darunter kann der Absender mitschicken. Was in
    Anführungszeichen oder Klammern steht, schrieb ebenfalls er."""
    said = next((h["value"] for h in headers if h["name"].lower() == "authentication-results"), "")
    domain = addr.rpartition("@")[2].lower()
    if not domain or not said.strip().lower().startswith("mx.google.com;"):
        return False
    parts = re.sub(r'"[^"]*"|\([^()]*\)', "", said.lower()).split(";")[1:]
    for part in (" ".join(p.split()) for p in parts):
        if part.startswith("dmarc=pass") and f"header.from={domain}" in part.split():
            return True
        signed = re.match(r"dkim=pass .*?header\.[di]=\S*?@?([a-z0-9.-]+\.[a-z]{2,})(?: |$)", part)
        if signed and (domain == signed[1] or domain.endswith(f".{signed[1]}")):
            return True
    return False


def _has_pdf(payload: dict[str, Any]) -> bool:
    return any(p.get("filename") and (p.get("mimeType") == "application/pdf"
                                      or p["filename"].lower().endswith(".pdf")) for p in _parts(payload))


def belongs(labels: set[str], head: dict[str, str], addr: str, payload: dict[str, Any], *,
            answer: bool, known: bool) -> bool:
    """►►► **Gehört eine Mail von aussen in den Verlauf?** – die EINE Regel, die erste, die passt, gilt. ◄◄◄

    Selbsttätige Antwort: nein · Antwort auf eine Mail von uns (``answer``): ja · Absender schon im ERP (``known``):
    ja, ausser es ist Werbung einer Adresse, die niemand liest (eine Quittung macht «noreply» nicht zum Bekannten) ·
    automatische Mail mit PDF (eine Rechnung): ja · Massenpost: nein · alles andere: ja."""
    if auto_reply(head):
        return False
    advert = bool(labels & BULK_LABELS or "list-unsubscribe" in head) and _ROBOT.search(addr.split("@")[0]) is not None
    return answer or known and not advert or not _bulk(labels, head, addr) or _has_pdf(payload)


#: ►►► **Wo ein Mailprogramm das Zitat markiert** – im HTML-Teil, dasselbe Zeichen, nach dem
#: Gmail die «…» einklappt. ◄◄◄ Ein Element mit diesem Zeichen fällt samt Inhalt weg
#: (Gmail ``gmail_quote``, Apple ``blockquote type=cite``, Thunderbird ``moz-cite-prefix``,
#: Yahoo ``yahoo_quoted``); bei Outlook beginnt mit dem Kopf das Zitat, und alles danach fällt
#: weg (``divRplyFwdMsg``, ``appendonsend``, ``OutlookMessageHeader``).
QUOTE_CLASSES = ("gmail_quote", "moz-cite-prefix", "yahoo_quoted")
QUOTE_STOPS = ("divrplyfwdmsg", "appendonsend", "outlookmessageheader")
_VOID = {"br", "img", "hr", "meta", "input", "link", "col", "area", "base", "wbr", "source"}


class _Html(HTMLParser):
    """HTML zu Text – ohne Stil und Skript, und **ohne das Zitat**, wo das Mailprogramm es
    markiert hat (``quoted`` sagt, ob es eines fand). **Ein Link behält seine Adresse**: «Jetzt ansehen <https://…>»,
    wie Gmail es im Klartext schreibt; steht sie schon als Text da, nur einmal."""

    def __init__(self) -> None:
        super().__init__()
        self.out: list[str] = []
        self.skip = 0
        self.open: list[str] = []
        self.count: Counter[str] = Counter()     # wie oft ein Element in ``open`` steht – ohne es zu durchsuchen
        self.hide_from: Optional[int] = None     # Tiefe des Zitat-Elements, das gerade wegfällt
        self.stopped = False                     # ab hier ist alles Zitat (Outlook)
        self.quoted = False
        self.quote: list[str] = []               # was wegfiel – das Zitat, als Text
        self.link: Optional[tuple[str, list[str], int]] = None   # offener Link: Adresse, wohin, ab wo sein Text steht

    @staticmethod
    def _marks(tag: str, attrs: Any) -> tuple[bool, bool]:
        a = {k.lower(): (v or "") for k, v in attrs}
        names = (a.get("class", "") + " " + a.get("id", "")).lower()
        stop = any(m in names for m in QUOTE_STOPS)
        hide = (any(c in names.split() for c in QUOTE_CLASSES)
                or (tag == "blockquote" and a.get("type", "").lower() == "cite"))
        return hide, stop

    def _into(self) -> list[str]:
        return self.quote if (self.stopped or self.hide_from is not None) else self.out

    def _open_link(self, attrs: Any) -> None:
        self._close_link()
        href = next((v.strip() for k, v in attrs if k.lower() == "href" and v), "")
        if href.lower().startswith(("https://", "http://")) and not re.search(r"[\s<>]", href):
            into = self._into()
            self.link = (href, into, len(into))

    def _close_link(self) -> None:
        if self.link is None:
            return
        href, into, start = self.link
        self.link = None
        shown = "".join(into[start:]).strip()
        if shown and _bare(shown) != _bare(href):
            into.append(f"<{href}>" if into[-1][-1:].isspace() else f" <{href}>")

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag == "a":
            self._open_link(attrs)
        if self.stopped:
            if tag in ("br", "p", "div", "tr", "li"):
                self.quote.append("\n")
            return
        hide, stop = self._marks(tag, attrs)
        if stop:
            self.stopped = self.quoted = True
            return
        if tag not in _VOID:
            self.open.append(tag)
            self.count[tag] += 1
            if hide and self.hide_from is None:
                self.hide_from, self.quoted = len(self.open), True
        if self.hide_from is not None:
            if tag in ("br", "p", "div", "tr", "li"):
                self.quote.append("\n")
            return
        if tag in ("style", "script"):
            self.skip += 1
        if tag in ("br", "p", "div", "tr", "li"):
            self.out.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "a":
            self._close_link()
        if self.stopped or tag in _VOID:
            return
        if self.count[tag]:         # schliesst auch, was das HTML offen liess
            while self.open:
                gone = self.open.pop()
                self.count[gone] -= 1
                if gone == tag:
                    break
        if self.hide_from is not None and len(self.open) < self.hide_from:
            self.hide_from = None
            return
        if self.hide_from is None and tag in ("style", "script") and self.skip:
            self.skip -= 1

    def handle_data(self, data: str) -> None:
        if self.skip:
            return
        self._into().append(data)


def _bare(url: str) -> str:
    """Eine Adresse, wie man sie liest – ohne «https://», «www.» und Schrägstrich am Ende."""
    return re.sub(r"^(https?://)?(www\.)?", "", url.strip(), flags=re.I).rstrip("/").lower()


def _html_text(html: str) -> tuple[str, bool, str]:
    """Text eines HTML-Teils, ob ein markiertes Zitat wegfiel, und das Zitat als Text."""
    h = _Html()
    h.feed(html)
    h.close()
    return "".join(h.out), h.quoted, "".join(h.quote)


def _decode(part: dict[str, Any]) -> str:
    data = (part.get("body") or {}).get("data")
    if not data:
        return ""
    raw = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))
    return raw.decode("utf-8", errors="replace")


def _parts(payload: dict[str, Any]) -> list[dict[str, Any]]:
    out = [payload]
    for p in payload.get("parts") or []:
        out += _parts(p)
    return out


@dataclass
class Bounce:
    """Eine Unzustellbar-Meldung: welche unserer Mails, an wen, warum."""
    ids: tuple[str, ...]    # jede ``Message-ID``, die er nennt – eine davon ist die Mail
    recipients: str         # an wen sie nicht ging
    reason: str             # der Satz des empfangenden Servers (gekürzt)


_ID = re.compile(r"<[^<>\s@]+@[^<>\s]+>")
_DIAG = re.compile(r"^Diagnostic-Code:\s*(?:smtp;\s*)?(.+)$", re.I | re.M)
_STATUS = re.compile(r"^Status:\s*(.+)$", re.I | re.M)


def answered_ids(head: dict[str, str]) -> list[str]:
    """Die Kennungen der Mails, auf die diese antwortet (``In-Reply-To``, ``References``) – der wirkliche Faden."""
    return list(dict.fromkeys(_ID.findall(f"{head.get('in-reply-to', '')} {head.get('references', '')}")))


def bounce(payload: dict[str, Any], head: dict[str, str]) -> Optional[Bounce]:
    """►►► **Ein Rückläufer – erkannt an seiner Form.** ◄◄◄

    Eine Unzustellbar-Meldung (RFC 3464: ``multipart/report`` mit ``delivery-status``, oder
    ``X-Failed-Recipients``, oder ein Absender wie ``mailer-daemon``) trägt die Kopfzeilen der
    Mail, die nicht ankam. Gesammelt werden alle Kennungen darin; welche Mail es war, weiss
    erst die Datenbank (``mailbox._bounced``). Ohne Kennung ``None``."""
    ctype = head.get("content-type", "").lower()
    sender = parseaddr(head.get("from", ""))[1].split("@")[0]
    if not ("delivery-status" in ctype or "x-failed-recipients" in head
            or re.search(r"mailer-daemon|postmaster", sender, re.I)):
        return None
    texts, ids = [], [head.get("references", ""), head.get("in-reply-to", "")]
    for part in _parts(payload):
        ids += [h.get("value", "") for h in part.get("headers") or []
                if h.get("name", "").lower() in {"message-id", "references", "in-reply-to"}]
        if part.get("mimeType", "").startswith(("text/", "message/")):
            texts.append(_decode(part))
    ids += [m for t in texts for m in re.findall(r"^Message-ID:\s*(<[^<>\s]+>)", t, re.I | re.M)]
    found_ids = tuple(dict.fromkeys(m for raw in ids for m in _ID.findall(raw)))
    if not found_ids:
        return None
    found = re.findall(r"^Final-Recipient:\s*(?:rfc822;\s*)?(\S+)", "\n".join(texts), re.I | re.M)
    recipients = head.get("x-failed-recipients", "") or ", ".join(dict.fromkeys(found))
    diag = _DIAG.search("\n".join(texts)) or _STATUS.search("\n".join(texts))
    reason = " ".join((diag.group(1) if diag else "").split())[:300]
    return Bounce(ids=found_ids, recipients=recipients.strip()[:300], reason=reason)


def text_and_quote(payload: dict[str, Any]) -> tuple[str, str]:
    """►►► **Der Text und das Zitat – getrennt, nichts geht verloren.** ◄◄◄ Der Text ist, was
    der Verlauf zeigt (ohne Zitat); das Zitat ist, was darunter stand – bei einer Weiterleitung
    die eigentliche Sache («Anfrage von Helvetia»). Es steht zugeklappt an der Mail
    (``messages.quote``), und die KI liest es mit."""
    parts = [p for p in _parts(payload) if not p.get("filename")]
    html = next((t for p in parts if p.get("mimeType") == "text/html" and (t := _decode(p))), "")
    plain = next((t for p in parts if p.get("mimeType") == "text/plain" and (t := _decode(p))), "")
    if html:
        cleaned, quoted, quote = _html_text(html)
        if quoted:
            return split_quote(dc.tidy(cleaned))[0], dc.tidy(quote)
        if not plain:
            plain = cleaned
    head, quote = split_quote(dc.tidy(plain))
    return head, quote


#: Wo das Zitat beginnt: «Am … schrieb …:» (Gmail, Apple – auch umbrochen, wenn Name und
#: Adresse lang sind), «-----Ursprüngliche Nachricht-----»,
#: und der Kopf, den Outlook über das Zitat setzt («Von: … / Gesendet: …», auch englisch,
#: oft nach einer Linie aus Unterstrichen).
_QUOTE = re.compile(
    r"\n[ \t]*(?:(?:Am|On)\b[^\n]*(?:\n[^\n]*){0,2}?(?:schrieb|wrote)[^\n]*(?:\n[^\n]*){0,2}?:[ \t]*\n"
    r"|-{2,}[ \t]*(?:Original Message|Ursprüngliche Nachricht)[ \t]*-{2,}"
    r"|_{10,}[ \t]*\n"
    r"|\*?(?:Von|From):\*?[ \t][^\n]*\n(?:[^\n]*\n){0,2}?[ \t]*\*?(?:Gesendet|Sent|Datum|Date):)",
    re.I)


def _short(lines: list[str]) -> str:
    """Dieselben Zeilen für die Suche: von einer langen Anfang und Ende (dort steht der Doppelpunkt), insgesamt
    höchstens ``SEARCH_MAX`` Zeichen."""
    half = SEARCH_LINE // 2
    return "\n".join(ln if len(ln) <= SEARCH_LINE else ln[:half] + ln[-half:]
                     for ln in lines[:SEARCH_MAX])[:SEARCH_MAX]


def split_quote(text: str) -> tuple[str, str]:
    """Der Text ohne den zitierten Verlauf – und das Zitat (an seinen Mustern, ``_QUOTE``,
    oder an den Zeilen mit «>» am Schluss). Gesucht wird in der kurzen Fassung, geteilt der ganze
    Text an derselben Zeile."""
    quote = ""
    lines = text.split("\n")
    short = "\n" + _short(lines) + "\n"
    m = _QUOTE.search(short)
    if m and m.start() > 0:         # der Treffer beginnt am Umbruch vor der ersten Zeile des Zitats
        first = short.count("\n", 0, m.start())
        quote = "\n" + "\n".join(lines[first:])
        lines = lines[:first]
    lines = "\n".join(lines).rstrip().split("\n")
    end = len(lines)
    while end and lines[end - 1].lstrip().startswith(">"):
        end -= 1
    if end < len(lines):
        quote = "\n".join([*lines[end:], quote]).strip()
    return "\n".join(lines[:end]).strip(), quote.strip()


def _attachments(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Name, Grösse, Sorte und wo der Teil in Gmail steht – die Datei selbst bleibt dort und
    wird erst geholt, wenn ein Mensch sie öffnet (``attachment``)."""
    return [{"name": p["filename"], "size": (p.get("body") or {}).get("size", 0),
             "mime": p.get("mimeType") or "", "part": p.get("partId")}
            for p in _parts(payload) if p.get("filename")]
