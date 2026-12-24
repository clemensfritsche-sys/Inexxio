"""►►► **Die Sätze einer eigenen Gesellschaft** (Lohn-Bauplan §6.3, Soll D1 §B). ◄◄◄

Je Stichtag der **ganze** Satz (``domain/payroll.Rates``), append-only: eine Berichtigung ist eine
neue Zeile mit demselben Stichtag – die jüngste gilt. Lesen: ``at`` (EINE Stelle). Pflegen und
sehen: nur der Admin (``policy`` «pay.admin»).
"""

from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import ValidationError
from sqlalchemy.orm import Session

from ..core import reading
from ..domain import payroll as pr
from ..domain import policy
from ..domain.errors import Invalid
from ..models import PayRate, UserProfile
from . import sites


def rows_of(db: Session, company_object_id: int) -> list[PayRate]:
    """Alle Sätze der Gesellschaft, ältester zuerst – im Lesedurchgang (``core/reading``) einmal."""
    return reading.cached(("pay_rates", company_object_id), lambda: (
        db.query(PayRate).filter(PayRate.company_object_id == company_object_id)
        .order_by(PayRate.valid_from, PayRate.id).all()))


def at(db: Session, company_object_id: Optional[int], day: date) -> Optional[pr.Rates]:
    """►► **Die Sätze am Tag** – der jüngste Satz mit Stichtag ≤ ``day``; ``None``: keiner. ◄◄"""
    if company_object_id is None:
        return None
    row = next((r for r in reversed(rows_of(db, company_object_id)) if r.valid_from <= day), None)
    return of_row(row.rates) if row is not None else None


def of_row(stored: dict) -> pr.Rates:
    """Ein gespeicherter Satz – Felder, die es nicht mehr gibt (die Werte des Bundes stehen seit
    15.12.2026 im Code, ``domain/payroll_federal``), liest niemand mehr."""
    return pr.Rates.model_validate({k: v for k, v in stored.items() if k in pr.Rates.model_fields})


def add(db: Session, actor: UserProfile, company_object_id: int, valid_from: date,
        rates: pr.Rates) -> PayRate:
    """Ein neuer Satz ab Stichtag – nur der Admin, nur eine eigene Gesellschaft. Committet nicht."""
    policy.require(actor, "pay.admin")
    sites.require_own(db, company_object_id)
    why = pr.rates_valid_from_problem(valid_from)
    if why is not None:
        raise Invalid(why, field="valid_from")
    if rates.expense_rules_document_id is not None:
        from . import documents
        documents.readable(db, rates.expense_rules_document_id, actor)
    try:
        clean = pr.Rates.model_validate(rates.model_dump()).model_dump(mode="json")
    except ValidationError as e:            # pragma: no cover – das Schema hat schon geprüft
        raise Invalid(str(e), field="rates") from None
    row = PayRate(company_object_id=company_object_id, valid_from=valid_from, rates=clean,
                  created_by=actor.id)
    db.add(row)
    db.flush()
    return row
