"""Was die öffentliche Website aus dem ERP liest – **nur lesend, ohne Anmeldung**.

►►► Das ERP ist die eine Quelle für Telefon, E-Mail, Anschrift und Öffnungszeiten (Testnotiz #1094). ◄◄◄
Die Website trägt dieselben Angaben beim Bauen als Vorgabe ins HTML (für Suchmaschinen und
ohne JavaScript) und tauscht sie beim Anzeigen gegen diese Antwort aus – ändert sich im ERP
eine Nummer, steht sie sofort überall auf der Website.

**Welches Unternehmen?** Das zum Land des Besuchers: Land aus der IP-Adresse
(``services/visitor``), Gesellschaft aus den Gebieten des ERP (``sites.company_for_country``:
Land ≻ Region ≻ Betreiber). ``?country=XX`` übersteuert das Land, ``?country=`` (leer)
fragt nach dem Betreiber – so liest der Website-Build die Vorgabe.

Herausgegeben wird nur, was ohnehin auf jeder Rechnung und im Impressum steht. Die
IP-Adresse wird nicht gespeichert.
"""

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..core.actor import public
from ..core.database import DB
from ..domain import opening
from ..services import phone as tel, sites, visitor
from ..services import address as addr

router = APIRouter(prefix="/api/v1/public", tags=["website"])


class PublicAddress(BaseModel):
    """Die Anschrift in Teilen – für die Angaben der Website an Suchmaschinen."""
    street: str = Field(description="Strasse und Hausnummer.")
    zip: str = Field(description="Postleitzahl.")
    city: str = Field(description="Ort.")
    country: str = Field(description="Land als ISO-Code mit 2 Buchstaben.")


class OpeningSpan(BaseModel):
    """Offen an diesen Tagen von … bis."""
    days: list[int] = Field(description="Wochentage, 1 = Montag bis 7 = Sonntag.")
    opens: str = Field(description="Beginn, z. B. «07:30».")
    closes: str = Field(description="Ende, z. B. «17:00».")


class PublicContact(BaseModel):
    country: str | None          # erkanntes Land des Besuchers (ISO-2) oder None
    company_object_id: int | None
    name: str
    phone: str | None            # zur Anzeige gruppiert (CH/LI), sonst wie im ERP erfasst
    phone_e164: str | None       # für `tel:`
    email: str | None
    address_lines: list[str]     # Strasse, PLZ Ort, Land
    address: PublicAddress | None = None      # dieselbe Anschrift in Teilen; None, wenn keine hinterlegt ist
    opening_hours: list[OpeningSpan] = []     # leer = keine hinterlegt
    maps_url: str | None = None  # das Profil auf Google Maps


@router.get("/contact", response_model=PublicContact, dependencies=[public("web")])
def public_contact(request: Request, response: Response, country: str | None = None,
                   db: Session = DB):
    """Telefon, E-Mail, Anschrift, Öffnungszeiten und Google-Maps-Profil der Gesellschaft zum Land des Besuchers (sonst des Betreibers)."""
    if country is None:
        country = visitor.country(request)
    company = sites.company_for_country(db, country or None)
    # Je Besucher verschieden (Land) → nur im Browser zwischenspeichern, kurz.
    response.headers["Cache-Control"] = "private, max-age=300"
    if company is None:
        return PublicContact(country=country or None, company_object_id=None, name="",
                             phone=None, phone_e164=None, email=None, address_lines=[])
    a = addr.of_company(company)
    phone = (company.phone or "").strip() or None
    e164 = tel.e164(phone, company.country)
    return PublicContact(
        country=country or None,
        company_object_id=company.object_id,
        name=sites.legal_name(company),
        phone=tel.display(phone, e164),
        phone_e164=e164,
        email=(company.email or "").strip() or None,
        address_lines=addr.lines(a),
        address=PublicAddress(street="" if a["street1"] == addr.DASH else a["street1"], zip=a["zip"], city=a["city"],
                              country=a["country"]) if addr.has_content(a) else None,
        opening_hours=[OpeningSpan(days=list(s.days), opens=s.opens, closes=s.closes)
                       for s in opening.spans(company.opening_hours)],
        maps_url=company.maps_url,
    )
