"""Konten bei Anbietern (``services/logins``)."""

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from ..domain import logins as _l

_VIA = ", ".join(f"'{k}' ({w})" for k, w in _l.VIA.items())
_SECOND = ", ".join(f"'{k}' ({w})" for k, w in _l.SECOND.items())


class LoginIn(BaseModel):
    """Womit wir bei einem Anbieter angemeldet sind – nie ein Passwort oder ein Code."""
    model_config = ConfigDict(extra="forbid")
    email: Optional[str] = Field(None, max_length=160, description="Angemeldet mit: die E-Mail-Adresse des Kontos; leer, wenn "
                                                                   "der Anbieter keine kennt (Bank). Nie ein Passwort.")
    via: Literal[tuple(_l.VIA)] = Field(description=f"Anmeldung über: {_VIA}.")
    second: Optional[Literal[tuple(_l.SECOND)]] = Field(
        None, description=f"Zweite Bestätigung: {_SECOND}; leer = noch offen. Bei Google, Apple, SwissID und Passkey immer leer.")
    phone: Optional[str] = Field(None, max_length=40, description="Hinterlegte Telefonnummer: so, wie sie beim Anbieter steht. "
                                                                  "Bei Google, Apple und SwissID leer.")


class LoginOut(BaseModel):
    id: int
    company_object_id: int
    company: str = Field(description="Der Name des Anbieters.")
    email: Optional[str] = None
    via: str
    second: Optional[str] = None
    phone: Optional[str] = None
