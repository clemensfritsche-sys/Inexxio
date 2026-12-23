"""**Ton, der sich abschreiben lässt** – Sorten und Grösse, EINE Liste für Server und Oberfläche (``lib/vocab.ts``)."""

from typing import Optional

#: Tonarten → wie Google sie nennt. Der Browser sagt «audio/x-m4a» oder «audio/webm;codecs=opus».
KINDS = {"audio/webm": "audio/webm", "video/webm": "audio/webm", "audio/ogg": "audio/ogg", "audio/opus": "audio/ogg",
         "audio/mp4": "audio/mp4", "audio/x-m4a": "audio/mp4", "audio/m4a": "audio/mp4", "audio/aac": "audio/aac",
         "audio/mpeg": "audio/mpeg", "audio/mp3": "audio/mpeg", "audio/wav": "audio/wav", "audio/x-wav": "audio/wav",
         "audio/wave": "audio/wav", "audio/flac": "audio/flac", "audio/x-flac": "audio/flac"}
#: Endungen einer Tondatei (Windows kennt die Sorte oft nicht).
ENDINGS = {"m4a": "audio/mp4", "mp3": "audio/mpeg", "wav": "audio/wav", "ogg": "audio/ogg", "opus": "audio/ogg",
           "aac": "audio/aac", "flac": "audio/flac"}
#: So gross darf sie sein (in der Anfrage an Google wächst sie um ein Drittel, dort sind 20 MB Schluss).
MAX_MB = 14


def kind_of(mime: str, name: str) -> Optional[str]:
    """Die Tonart – nach der Sorte, sonst nach der Endung; ``None`` = kein Ton."""
    return KINDS.get(mime.split(";")[0].strip().lower()) or ENDINGS.get(name.rsplit(".", 1)[-1].lower())
