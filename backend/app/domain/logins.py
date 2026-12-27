"""►►► **Ein Konto bei einem Anbieter – die Wörter und was zusammenpasst** (U117). ◄◄◄

Festgehalten wird, **womit** wir angemeldet sind, nie ein Geheimnis: kein Passwort, kein Notfallcode und nicht, wo er
liegt. Wer über ein anderes Konto hineinkommt (``ELSEWHERE``), hat hier weder zweite Bestätigung noch Telefonnummer –
beides steht am dortigen Konto. Ein Passkey ist schon beides in einem.
"""

from typing import Optional

#: Womit man hineinkommt.
VIA = {"password": "Passwort", "passkey": "Passkey", "google": "Google", "apple": "Apple", "swissid": "SwissID",
       "mail_link": "Link per E-Mail", "other": "Eigenes Verfahren"}
#: Wie der Anbieter danach noch fragt. Leer heisst «noch offen», nicht «keine».
SECOND = {"sms": "SMS oder Anruf", "app": "Code aus App", "device": "Bestätigung am Handy", "key": "Sicherheitsschlüssel",
          "mail": "Code per E-Mail", "none": "Keine"}
#: Die Anmeldung gehört einem anderen Konto.
ELSEWHERE = ("google", "apple", "swissid")
#: Hier gibt es keine zweite Bestätigung.
WITHOUT_SECOND = (*ELSEWHERE, "passkey")
#: Ohne das Handy kommt man nicht hinein.
ON_PHONE = ("sms", "app", "device")


def problem(via: str, second: Optional[str], phone: Optional[str]) -> Optional[tuple[str, str]]:
    """Was nicht zusammenpasst: das Feld und der Satz – oder ``None``."""
    if second and via in WITHOUT_SECOND:
        return "second", (f"Die zweite Bestätigung gilt am {VIA[via]}-Konto, nicht hier – das Feld bleibt leer."
                          if via in ELSEWHERE else "Ein Passkey braucht keine zweite Bestätigung – das Feld bleibt leer.")
    if phone and via in ELSEWHERE:
        return "phone", f"Die Telefonnummer steht am {VIA[via]}-Konto, nicht hier – das Feld bleibt leer."
    return None
