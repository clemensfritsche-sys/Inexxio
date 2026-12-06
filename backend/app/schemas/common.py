"""Kleine Formen, die mehrere Antworten teilen."""

from pydantic import BaseModel


class NamedRef(BaseModel):
    """Ein Datensatz – Objektnummer und Anzeigename (eine Person hinter dem Schloss, eine
    Gegenpartei, ein Treffer der Personensuche)."""

    object_id: int
    name: str = ""
