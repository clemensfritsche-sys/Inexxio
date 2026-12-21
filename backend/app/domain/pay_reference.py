"""►►► **Die Zahlungsreferenz – EINE Stelle für Form und Prüfziffer** (QR-Referenz und Creditor Reference). ◄◄◄

Fachschicht ohne Datenbank (Neubau E6-3, Bau-Soll ``docs/konzept/neubau/e5b-e6-ausland-ausgaben.md`` L16). Die
Referenz steht im Zahlteil einer Rechnung; wer bezahlt, gibt sie der Bank mit, und die Bank nennt sie wieder in der
Bankdatei (``RmtInf/Strd/CdtrRefInf/Ref``). Zwei Formen gibt es:

* **QR-Referenz** (QRR, SIX IG QR-Rechnung): 27 Ziffern, die letzte ist die Prüfziffer nach **Modulo 10 rekursiv**;
  gezeigt «21 00000 00003 13947 14300 09017» (zwei, dann Fünfergruppen).
* **Creditor Reference** (SCOR, ISO 11649): «RF», zwei Prüfziffern, 1–21 Buchstaben oder Ziffern; Prüfung wie bei
  der IBAN (``RF`` und Prüfziffern ans Ende, **modulo 97 = 1**); gezeigt in Vierergruppen.

Gespeichert und verglichen wird **kompakt** (``compact``: ohne Leerzeichen, gross) – so findet die Belastung der
Bankdatei ihre Lieferantenrechnung, gleich wie die Bank oder die KI die Gruppen setzt. **Die KI liest ab, der Code
prüft**: eine Referenz mit falscher Prüfziffer wird nicht vorbelegt und nicht gebucht.

Zwei Formen einer Regel: ``problem`` nennt den Grund (oder ``None``), ``of`` weist mit ihm ab (am Feld).
"""

from __future__ import annotations

from typing import Any, Optional

from .errors import Invalid

#: Höchstens so lang ist eine Referenz, kompakt (QRR 27, SCOR 25) – die Spalte hat Platz für 35.
MAX = 35
#: Die Länge einer QR-Referenz.
QRR_LENGTH = 27
#: Die Tabelle des Verfahrens «Modulo 10 rekursiv» (SIX).
_MOD10 = (0, 9, 4, 6, 8, 2, 7, 1, 3, 5)


def compact(value: Any) -> str:
    """Ohne Leerzeichen, gross – so wird gespeichert und verglichen."""
    return "".join(str(value or "").split()).upper()


def qrr_ok(digits: str) -> bool:
    """►► **Die Prüfziffer einer QR-Referenz** (Modulo 10 rekursiv) – ``digits`` nur Ziffern, die letzte ist die
    Prüfziffer. ◄◄"""
    if not (digits.isascii() and digits.isdigit()) or len(digits) < 2:
        return False
    carry = 0
    for c in digits[:-1]:
        carry = _MOD10[(carry + int(c)) % 10]
    return (10 - carry) % 10 == int(digits[-1])


def scor_ok(text: str) -> bool:
    """►► **Die Prüfziffern einer Creditor Reference** (ISO 11649) – «RF», zwei Ziffern, 1–21 Zeichen, modulo 97. ◄◄"""
    if not (text.isascii() and text.startswith("RF") and text[2:4].isdigit() and 5 <= len(text) <= 25
            and text.isalnum()):
        return False
    moved = text[4:] + text[:4]
    return int("".join(str(int(c, 36)) for c in moved)) % 97 == 1


def is_qrr(text: str) -> bool:
    """Eine QR-Referenz (kompakt)?"""
    return text.isascii() and text.isdigit() and len(text) == QRR_LENGTH


def grouped(value: Optional[str]) -> str:
    """►► **Wie eine Referenz gezeigt wird** – QRR «21 00000 00003 13947 14300 09017», SCOR in Vierergruppen
    («RF18 5390 0754 7034»), sonst kompakt. ◄◄"""
    text = compact(value)
    if is_qrr(text):
        return " ".join([text[:2]] + [text[i:i + 5] for i in range(2, QRR_LENGTH, 5)])
    if text.startswith("RF"):
        return " ".join(text[i:i + 4] for i in range(0, len(text), 4))
    return text


def problem(value: Any) -> Optional[str]:
    """►► **Warum das keine Zahlungsreferenz ist** – oder ``None``: eine QR-Referenz (27 Ziffern, Prüfziffer) oder
    eine Creditor Reference (RF…, Prüfziffern). ◄◄"""
    text = compact(value)
    shown = " ".join(str(value or "").split())
    if not text:
        return "Die Zahlungsreferenz fehlt."
    if not text.isascii():
        return (f"«{shown}» ist keine Zahlungsreferenz – sie hat nur Ziffern 0–9 und Buchstaben A–Z (ohne Umlaute).")
    if text.isdigit():
        if len(text) != QRR_LENGTH:
            return (f"«{shown}» hat {len(text)} Ziffern – eine QR-Referenz hat {QRR_LENGTH} (die letzte ist die "
                    f"Prüfziffer).")
        if not qrr_ok(text):
            return f"Die Prüfziffer der QR-Referenz «{shown}» stimmt nicht – bitte Ziffer für Ziffer prüfen."
        return None
    if text.startswith("RF"):
        if not (text[2:4].isdigit() and 5 <= len(text) <= 25 and text.isalnum()):  # ASCII oben geprüft
            return (f"«{shown}» ist keine Creditor Reference – sie beginnt mit RF und zwei Prüfziffern, danach "
                    f"1 bis 21 Buchstaben oder Ziffern.")
        if not scor_ok(text):
            return f"Die Prüfziffern der Referenz «{shown}» stimmen nicht – bitte Zeichen für Zeichen prüfen."
        return None
    return (f"«{shown}» ist keine Zahlungsreferenz – sie ist eine QR-Referenz (27 Ziffern) oder beginnt mit RF; "
            f"eine Mitteilung wie «Rechnung 4711» ist keine.")


def of(value: Any, *, field: str = "pay_reference") -> Optional[str]:
    """Die Referenz kompakt – leer bleibt ``None``; sonst abgewiesen mit dem Satz von ``problem``."""
    if not compact(value):
        return None
    why = problem(value)
    if why is not None:
        raise Invalid(why, field=field)
    return compact(value)
