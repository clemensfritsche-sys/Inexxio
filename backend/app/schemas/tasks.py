"""Aufgaben – was die Oberfläche bekommt (``services/tasks.view``)."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from .step import NowOut, SeenBy


class TaskMark(BaseModel):
    """►► **Eine Aufgabe, wie man sie sieht** – was zu tun ist, in einem Wort; das Übrige zeigt die Stelle. ◄◄"""
    key: str
    #: Der Datensatz, an dem sie steht.
    object_id: int
    #: Die Stelle darin (``data-todo``): ein Abschnitt oder ``step:<id>``.
    part: str
    #: Was zu tun ist («Rechnung stellen», «Schweissen») – und dasselbe zu mehreren, hinter der Zahl (``domain/task_words``).
    what: str
    what_many: str
    #: Ihr Datum (Arztpraxis-Modell): seit wann zu tun, am Auftrag sein Datum.
    since: datetime
    #: Warum sie an diesem Platz steht – ein Satz für den Hover («Fertig bis morgen»; ``domain/task_order``).
    why: str = ""
    #: Die Art des Datensatzes (``objects.TYPES``) – für das Symbol in der Liste.
    type: Optional[str] = None
    #: Der Name des Datensatzes (``record_labels``; den Typ sagt das Symbol).
    name: Optional[str] = None
    #: Persönlich (nur diese Personen) und vertraulich (das Schloss) – das Zeichen vor der Zeile; ``None``: für alle.
    personal: Optional[list[SeenBy]] = None
    viewers: Optional[list[SeenBy]] = None
    #: Meine Aufgabe (die eine, die ich genommen habe).
    mine: bool = False
    #: Frei, und ich darf und kann sie – «Nehmen».
    offered: bool = False
    #: Niemand im Personal kann sie (Recht und Kompetenz) – das «!» für alle.
    orphan: bool = False
    #: Wer sie hat (Objektnummern; an einem Schritt auch mehrere) – nur für den Admin.
    holders: list[int] = []
    #: Ihre Namen – nur für den Admin.
    holder_names: list[str] = []


class TasksOut(BaseModel):
    """►►► **Was eine Person sieht** – ihre Aufgabe und jede, die sie nehmen kann, was heute
    nötig ist zuerst; beim Admin alle (mit wem sie hat), bei allen die, die niemand kann. ◄◄◄"""
    mine: Optional[TaskMark] = None
    visible: list[TaskMark]
    #: «Jetzt» (E10a) – aus derselben Rechnung, darum in derselben Antwort (nie eine zweite Anfrage).
    now: Optional[NowOut] = None
