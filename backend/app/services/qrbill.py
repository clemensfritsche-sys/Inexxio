"""►►► **Die QR-Rechnung — damit eine Überweisung nicht abgetippt wird.** ◄◄◄

Gebaut ist die **Swiss QR-Rechnung** (Empfänger mit CH/LI-IBAN, Währung CHF oder EUR); der
EPC-QR für EUR an ausländische IBANs wäre später eine Datei mehr. **Wo sie nicht gilt, gibt
es keinen QR** – dann steht die Bankverbindung im Klartext mit dem Grund daneben.

**Die Referenz ist die Creditor Reference** (`RF…`, ISO 11649) aus unserer Rechnungsnummer –
gültig nur mit einer gewöhnlichen IBAN (eine QR-IBAN verlangt die QR-Referenz – dann kein QR, ``problem``);
in CHF und EUR auf dasselbe Konto (SIX: die Währung des Zahlteils ist frei, die Bank rechnet um; per SEPA
erreicht eine Zahlung aus dem Ausland die gewöhnliche IBAN). Die Zahlung kommt mit unserer Belegnummer zurück. Die Nutzlast entsteht
nur hier, nicht im Browser.
"""

from __future__ import annotations

import unicodedata
from decimal import Decimal
from typing import Any, Optional

import segno

from ..domain import iban as iban_rules
from ..domain.pain001 import text_problem

#: Die Währungen, die die Swiss QR-Rechnung kennt.
CURRENCIES: tuple[str, ...] = ("CHF", "EUR")

#: Wo die Anschrift des Empfängers stehen muss (ohne IBAN und Ort keine gültige Nutzlast).
COUNTRIES: tuple[str, ...] = ("CH", "LI")

#: Der Kopf jeder Swiss-QR-Nutzlast (Version 2.0 der Implementation Guidelines).
_HEADER = ("SPC", "0200", "1")
_TRAILER = "EPD"

#: Höchstbetrag der Spezifikation.
MAX_AMOUNT = Decimal("999999999.99")


#: So lang darf jede Zeile einer Anschrift höchstens sein (SIX IG QR-Rechnung 2.4, Tabelle der Datenelemente).
LIMITS: dict[str, int] = {"name": 70, "street": 70, "street_nr": 16, "zip": 16, "city": 35}

#: Was Word und das Handy von selbst setzen und der Code nicht tragen darf (IG 2.4, 4.1.1) → das Zeichen der Tastatur.
_TYPED = str.maketrans({**dict.fromkeys("’‘‚‛′", "'"), **dict.fromkeys("“”„‟″", '"'), **dict.fromkeys("–—‐‑‒―−", "-"),
                        "…": "...", "•": "-", **dict.fromkeys("\u200b\u200c\u200d\u2060\ufeff", None)})


def typed(value: Optional[str]) -> str:
    """►► **Ein Text, wie er im Code stehen darf** ◄◄ – eine Zeile, die Zeichen der Textverarbeitung als die der Tastatur («Müller’s
    Hof – Süd» → «Müller's Hof - Süd»). Dieselbe Schreibweise steht im Zahlteil daneben."""
    return " ".join(unicodedata.normalize("NFC", (value or "").translate(_TYPED)).split())


def _part_problem(party: dict[str, Any]) -> Optional[str]:
    """Was an einer Anschrift nicht in den Code passt (fremdes Zeichen, zu lang) – der Satz, oder ``None``."""
    for key, limit in LIMITS.items():
        value = typed(party.get(key))
        if len(value) > limit:
            return f"«{value}» ist für den Einzahlungsschein zu lang (höchstens {limit} Zeichen)."
        bad = text_problem("", value)
        if bad:
            return bad.strip()
    return None


def reference(number: str) -> str:
    """**Creditor Reference** (`RF…`, ISO 11649) aus unserer Rechnungsnummer.

    Nur Buchstaben und Ziffern (`100000886-1` → `RF…1000008861`; die Objektnummer hat immer
    neun Stellen). Die Prüfziffern wie bei einer IBAN: `RF00` ans Ende, modulo 97.
    """
    body = "".join(c for c in number.upper() if c.isalnum())[:21]
    digits = "".join(str(int(c, 36)) if c.isalpha() else c for c in f"{body}RF00")
    return f"RF{98 - int(digits) % 97:02d}{body}"


def payload(*, iban: str, creditor: dict[str, Any], amount: Decimal, currency: str,
            debtor: Optional[dict[str, Any]], number: str, message: str = "") -> str:
    """Die Nutzlast – **einunddreissig Zeilen in fester Reihenfolge**, leere Zeilen
    eingeschlossen (der Endempfänger ist bei uns immer leer)."""
    lines = [
        *_HEADER,
        _plain(iban),
        # Empfänger
        *_address(creditor),
        # Endempfänger: sieben leere Zeilen.
        "", "", "", "", "", "", "",
        f"{amount:.2f}", currency,
    ]
    if debtor and payer(debtor):
        lines += _address(debtor)
    else:
        # Ohne **vollständige** Anschrift, die der Code tragen kann, steht der Zahlende nicht da –
        # leer heisst «trägt sich selbst ein».
        lines += ["", "", "", "", "", "", ""]
    # Die Mitteilung steht im Code, wie sie im Zahlteil unter «Zusätzliche Informationen» steht.
    lines += ["SCOR", reference(number), typed(message)[:140], _TRAILER]
    return "\n".join(lines)


def _address(party: dict[str, Any]) -> list[str]:
    """Die sieben Zeilen einer strukturierten Adresse (``S``): Strasse und Nummer getrennt."""
    return ["S", *(typed(party.get(k)) for k in LIMITS), party.get("country") or ""]


def svg(text: str) -> str:
    """Der Code als **SVG** – mit dem Schweizerkreuz in der Mitte (Fehlerkorrektur `M`,
    beides von der Spezifikation verlangt). Die Grösse bestimmt der Kasten (46 × 46 mm im
    Zahlteil, ``a4._slip``): die ``viewBox`` ist genau der Code, **die Ruhezone ist der Rand
    von 5 mm um ihn** (Implementation Guidelines, Kapitel «Gestaltung»)."""
    matrix = [list(row) for row in segno.make(text, error="m", boost_error=False).matrix]
    n = len(matrix)
    dots = " ".join(f"M{x} {y}h1v1h-1z"
                    for y, row in enumerate(matrix)
                    for x, on in enumerate(row) if on)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" '
        f'shape-rendering="crispEdges" '
        f'style="display:block;width:100%;height:auto" '
        f'role="img" aria-label="QR-Rechnung">'
        f'<rect width="{n}" height="{n}" fill="#fff"/>'
        f'<path d="{dots}" fill="#000"/>{_cross(n)}</svg>'
    )


def plain_svg(*parts: str, error: str = "m") -> str:
    """Ein gewöhnlicher QR-Code als SVG (ohne Schweizerkreuz) – für Etiketten (E8), mit der Ruhezone von 4 Feldern, die der Standard
    verlangt. ``error``: die Fehlerkorrektur, «q» für Schilder, die verkratzen. Mehrere Teile ergeben denselben Text, jeder in der
    kürzesten Schreibweise (Ziffern, Grossbuchstaben): weniger und damit grössere Felder."""
    text = "".join(parts)
    matrix = [list(row) for row in segno.make(list(parts), error=error, boost_error=False).matrix]
    n = len(matrix)
    dots = " ".join(f"M{x} {y}h1v1h-1z" for y, row in enumerate(matrix) for x, on in enumerate(row) if on)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-4 -4 {n + 8} {n + 8}" shape-rendering="crispEdges" '
            f'style="display:block;width:100%;height:100%" role="img" aria-label="{text}">'
            f'<rect x="-4" y="-4" width="{n + 8}" height="{n + 8}" fill="#fff"/><path d="{dots}" fill="#000"/></svg>')


#: Das Schweizerkreuz misst 7 × 7 mm auf einem Code von 46 × 46 mm – ein weisser Rand, darin
#: das schwarze Quadrat mit dem weissen Kreuz (wie die Fahne: 20 von 32 lang, 6 von 32 breit).
CROSS_MM, CODE_MM = 7, 46


def _cross(n: int) -> str:
    box = n * CROSS_MM / CODE_MM
    off = (n - box) / 2
    rim = box * 0.04                       # der weisse Rand um das schwarze Quadrat
    black = box - 2 * rim
    arm, thick = black * 0.625, black * 0.1875
    mid = off + box / 2
    return (f'<rect x="{off:.3f}" y="{off:.3f}" width="{box:.3f}" height="{box:.3f}" fill="#fff"/>'
            f'<rect x="{off + rim:.3f}" y="{off + rim:.3f}" width="{black:.3f}" '
            f'height="{black:.3f}" fill="#000"/>'
            f'<rect x="{mid - thick / 2:.3f}" y="{mid - arm / 2:.3f}" width="{thick:.3f}" '
            f'height="{arm:.3f}" fill="#fff"/>'
            f'<rect x="{mid - arm / 2:.3f}" y="{mid - thick / 2:.3f}" width="{arm:.3f}" '
            f'height="{thick:.3f}" fill="#fff"/>')


def complete(party: Optional[dict[str, Any]]) -> bool:
    """**Ist diese Anschrift vollständig genug für die Nutzlast?** – Name, PLZ, Ort, Land."""
    return bool(party) and all(party.get(k) for k in ("name", "zip", "city", "country"))


def payer(party: Optional[dict[str, Any]]) -> bool:
    """►► **Steht der Zahlende im Code?** ◄◄ – vollständige Anschrift, und jede Zeile passt hinein. Er ist freiwillig: sonst bleibt das
    Feld leer, statt dass die Bank den ganzen Code ablehnt."""
    return complete(party) and _part_problem(party or {}) is None


def problem(*, iban: Optional[str], currency: str, amount: Decimal,
            creditor: dict[str, Any]) -> Optional[str]:
    """**Warum es hier keinen QR gibt** – oder ``None``.

    Zwei Formen einer Regel: dieselbe Prüfung nennt den Grund und verhindert den Code. Der
    Satz nennt den **Aussteller** (``creditor``) – an ihm fehlt, was fehlt.
    """
    issuer = f"«{creditor['name']}»" if creditor.get("name") else "der ausstellenden Gesellschaft"
    if not iban or not _plain(iban):
        return f"Ohne IBAN gibt es keinen Einzahlungsschein – sie fehlt bei {issuer}."
    if not complete(creditor):
        return (f"Ohne vollständige Anschrift (PLZ, Ort, Land) von {issuer} gibt es keinen "
                f"Einzahlungsschein.")
    why = _part_problem(creditor)
    if why:
        return f"Anschrift von {issuer}: {why}"
    if _plain(iban)[:2] not in COUNTRIES:
        return ("Die QR-Rechnung gilt für Konten in der Schweiz und in Liechtenstein; "
                "für andere Länder steht die Bankverbindung im Klartext daneben.")
    if iban_rules.is_qr(_plain(iban)):
        # SIX IG QR-Rechnung: eine QR-IBAN verlangt die QR-Referenz (QRR), diese Nutzlast trägt die Creditor
        # Reference (SCOR) – der Code wäre ungültig; aus dem Ausland (SEPA, EUR) nimmt eine QR-IBAN nichts an.
        return (f"«{iban_rules.grouped(iban)}» von {issuer} ist eine QR-IBAN – sie nimmt nur Zahlungen mit "
                "QR-Referenz an; der Einzahlungsschein trägt die Creditor Reference (RF…). Bitte die gewöhnliche "
                "IBAN des Kontos hinterlegen.")
    if currency not in CURRENCIES:
        return (f"Die QR-Rechnung kennt nur {' und '.join(CURRENCIES)} – "
                f"dieser Beleg lautet auf {currency}.")
    if not Decimal("0") < amount <= MAX_AMOUNT:
        return "Ein Einzahlungsschein trägt einen positiven Betrag."
    return None


def _plain(iban: str) -> str:
    """Eine IBAN ohne Zwischenräume – so steht sie in der Nutzlast."""
    return "".join(iban.split()).upper()
