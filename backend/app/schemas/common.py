"""Kleine Formen, die mehrere Antworten teilen."""

from pydantic import BaseModel


#: ►► **Diesen Wert nennt ein Mensch** ◄◄ – die KI sieht das Feld nicht und kann es nicht vorschlagen (``handgriff``).
BY_HUMAN = {"x-by-human": True}


class NamedRef(BaseModel):
    """Ein Datensatz – Objektnummer und Anzeigename (eine Person hinter dem Schloss, eine
    Gegenpartei, ein Treffer der Personensuche)."""

    object_id: int
    name: str = ""
