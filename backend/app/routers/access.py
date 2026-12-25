"""►►► **Der Zugang einer Person am ERP-Datensatz** – Passkeys, Verbindungen mit Claude, überall abmelden. ◄◄◄

**ERP ist Master:** was die Person im Konto unter «Sicherheit» sieht und trennt, sieht und trennt
hier sie selbst oder der Admin (``policy`` «person.access») – mit **denselben Diensten**
(``passkey.list_passkeys`` · ``delete_passkey``, ``mcp.grants`` · ``revoke``, ``sessions.end_all``), die auch das Konto
ruft (``routers/passkey``, ``routers/mcp``). Einen Passkey **einrichten** kann nur die Person auf
ihrem Gerät (``policy.SELF_SERVICE``).

Dazu die **E-Mail eines Kontakts**, der sich noch nie angemeldet hat – die erste trägt das Personal ein, eine
vorhandene ändert oder leert nur der Admin (``people.email_rule`` · ``people.change_contact_email``).

Kein Handgriff: Anmeldewege fasst die KI nicht an (``handgriff._routes`` lässt diesen Router aus).
"""

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..core.auth import require_employee
from ..core.database import DB
from ..domain import policy
from ..models import UserProfile
from ..schemas.mcp import GrantOut
from ..schemas.passkey import PasskeyResponse
from ..services import mcp, passkey, people, sessions


class ContactEmailIn(BaseModel):
    """Die E-Mail einer Person ohne Anmeldekonto."""
    email: str = Field(max_length=160, description="Die E-Mail-Adresse («name@firma.ch») – frei, bei keiner "
                       "anderen Person. Leer = keine mehr (nur der Admin, nie bei Personal).")


router = APIRouter(prefix="/api/v1/erp/records/{object_id}", tags=["erp"])


def _person(db: Session, object_id: int, viewer: UserProfile) -> UserProfile:
    """Die Person – und das Tor: ihren Zugang sieht und ändert nur sie selbst oder der Admin."""
    person = people.get(db, object_id)
    policy.require(viewer, "person.access", person.object_id)
    return person


@router.get("/passkeys", response_model=list[PasskeyResponse])
def record_passkeys(object_id: int, db: Session = DB,
                    viewer: UserProfile = Depends(require_employee)):
    """Die Passkeys einer Person (nur sie selbst oder der Admin)."""
    return passkey.list_passkeys(db, _person(db, object_id, viewer))


@router.delete("/passkeys/{passkey_id}", status_code=204)
def remove_record_passkey(object_id: int, passkey_id: int, db: Session = DB,
                          viewer: UserProfile = Depends(require_employee)):
    """Einen Passkey einer Person entfernen – sie meldet sich danach anders an."""
    passkey.delete_passkey(db, _person(db, object_id, viewer), passkey_id)
    return Response(status_code=204)


@router.get("/mcp", response_model=list[GrantOut])
def record_grants(object_id: int, db: Session = DB,
                  viewer: UserProfile = Depends(require_employee)):
    """Die offenen Verbindungen einer Person mit Claude (nur sie selbst oder der Admin)."""
    return mcp.grants(db, _person(db, object_id, viewer))


@router.post("/mcp/{grant_id}/revoke", response_model=list[GrantOut])
def revoke_record_grant(object_id: int, grant_id: int, db: Session = DB,
                        viewer: UserProfile = Depends(require_employee)):
    """Eine Verbindung einer Person mit Claude trennen – ab sofort kommt dieser Client nicht mehr hinein."""
    person = _person(db, object_id, viewer)
    mcp.revoke(db, person, grant_id)
    db.flush()
    return mcp.grants(db, person)


@router.post("/sign-out", status_code=204)
def sign_out_everywhere(object_id: int, db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Eine Person überall abmelden: jede Anmeldung endet, jede Verbindung mit Claude ist getrennt; Passkeys bleiben."""
    sessions.end_all(db, _person(db, object_id, viewer))
    return Response(status_code=204)


@router.post("/email", status_code=204)
def change_contact_email(object_id: int, data: ContactEmailIn, db: Session = DB,
                         viewer: UserProfile = Depends(require_employee)):
    """Die E-Mail einer Person eintragen, berichtigen oder leeren, die sich noch nie angemeldet hat. Die erste trägt
    das Personal ein; eine vorhandene ändert oder leert nur der Admin."""
    person = people.get(db, object_id)
    policy.require(viewer, people.email_rule(person))
    people.change_contact_email(db, person, data.email)
    return Response(status_code=204)
