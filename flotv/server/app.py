"""API du poste Super Administrateur : seul programme qui parle à PostgreSQL."""
import secrets
from datetime import date, datetime
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db.models import Device, Journey, Maintenance, User, Vehicle
from ..db.session import SessionLocal
from . import media
from . import security as sec
from .push import notify

app = FastAPI(title="flot_v")


@app.exception_handler(IntegrityError)
def _conflict(_, __):
    return JSONResponse({"detail": "Cet élément existe déjà."}, status_code=409)


def db():
    with SessionLocal() as s:
        yield s


def current(authorization: str = Header(""), s: Session = Depends(db)) -> User:
    uid = sec.TOKENS.get(authorization.removeprefix("Bearer "))
    u = s.get(User, uid) if uid else None
    if not u or u.status != "VALIDE":
        raise HTTPException(401, "Non authentifié")
    return u


def super_admin(u: User = Depends(current)) -> User:
    if u.role != "SUPER_ADMIN":
        raise HTTPException(403, "Réservé au Super Administrateur")
    return u


BINARY_COLUMNS = {"image_data"}  # jamais dans le JSON : la photo se télécharge à part (GET /vehicles/{id}/image)


def row(o) -> dict:
    return {c.name: (v.isoformat(sep=" ", timespec="minutes") if isinstance(v := getattr(o, c.name), datetime)
                     else v.isoformat() if isinstance(v, date) else v)
            for c in o.__table__.columns if c.name not in BINARY_COLUMNS}


def pub(u: User) -> dict:
    d = row(u)
    d.pop("password_hash")
    return d


def get_or_404(s: Session, model, oid: int):
    o = s.get(model, oid)
    if not o:
        raise HTTPException(404, "Introuvable")
    return o


def with_plate(o, s: Session) -> dict:
    return row(o) | {"plate": s.get(Vehicle, o.vehicle_id).plate}


def release_vehicle(s: Session, vehicle_id: int) -> None:
    """Règle de gestion : terminer une maintenance remet un véhicule EN_MAINTENANCE en EN_SERVICE."""
    v = s.get(Vehicle, vehicle_id)
    if v and v.status == "EN_MAINTENANCE":
        v.status = "EN_SERVICE"


def apply(o, body: BaseModel) -> None:
    for k, val in body.model_dump().items():
        setattr(o, k, val)


def delete(s: Session, o) -> dict:
    s.delete(o)
    s.commit()
    return {"ok": True}


class In(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class Register(In): username: str = Field(min_length=1, max_length=60); full_name: str = Field(min_length=1, max_length=120); password: str = Field(min_length=1)
class Login(BaseModel): username: str; password: str
class DeviceIn(BaseModel): name: str; host: str; port: int
class Decision(BaseModel): approve: bool


class VehicleIn(In):
    plate: str = Field(min_length=1, max_length=20)
    model: str = Field(min_length=1, max_length=80)
    vtype: Literal["camion", "pickup", "jeep", "fourgon", "berline"] = "berline"
    year: int = Field(ge=1900, le=2100)
    mileage: int = Field(default=0, ge=0)
    status: Literal["EN_SERVICE", "EN_MAINTENANCE", "EN_PANNE"] = "EN_SERVICE"

    @field_validator("plate")
    @classmethod
    def _upper(cls, v: str) -> str:  # « lt 101 aa » et « LT 101 AA » sont la même immatriculation
        return v.upper()


class MaintIn(In):
    vehicle_id: int
    kind: str = Field(min_length=1, max_length=120)
    planned_date: date
    status: Literal["PLANIFIEE", "EN_COURS", "TERMINEE"] = "PLANIFIEE"


class JourneyIn(In):
    vehicle_id: int
    origin: str = Field(min_length=1, max_length=80)
    destination: str = Field(min_length=1, max_length=80)
    depart_date: date
    distance_km: int = Field(default=0, ge=0)
    status: Literal["PLANIFIE", "EN_COURS", "TERMINE"] = "PLANIFIE"


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/auth/register", status_code=201)
def register(b: Register, s: Session = Depends(db)):
    s.add(User(username=b.username, full_name=b.full_name, password_hash=sec.hash_pw(b.password)))
    s.commit()  # rôle ADMIN, statut EN_ATTENTE : le Super Administrateur doit valider
    return {"status": "EN_ATTENTE"}


@app.post("/auth/login")
def login(b: Login, s: Session = Depends(db)):
    u = s.scalar(select(User).where(User.username == b.username))
    if not u or not sec.check_pw(u.password_hash, b.password):
        raise HTTPException(401, "Identifiant ou mot de passe incorrect")
    if u.status != "VALIDE":
        raise HTTPException(403, "Compte en attente de validation" if u.status == "EN_ATTENTE" else "Compte refusé")
    return {"token": sec.new_token(u.id), "user": pub(u)}


@app.post("/devices/register")
def register_device(b: DeviceIn, s: Session = Depends(db)):
    d = s.scalar(select(Device).where(Device.name == b.name)) or Device(name=b.name)
    d.host, d.port, d.last_seen = b.host, b.port, datetime.now()
    s.add(d)
    s.commit()
    return {"ok": True}


@app.get("/devices")
def devices(_: User = Depends(super_admin), s: Session = Depends(db)):
    return [row(d) for d in s.scalars(select(Device).order_by(Device.id))]


@app.get("/users")
def users(_: User = Depends(super_admin), s: Session = Depends(db)):
    return [pub(u) for u in s.scalars(select(User).order_by(User.id))]


@app.post("/users/{uid}/decision")
def decide(uid: int, b: Decision, _: User = Depends(super_admin), s: Session = Depends(db)):
    u = get_or_404(s, User, uid)
    if u.role == "SUPER_ADMIN":  # sinon le seul Super Administrateur pourrait se refuser lui-même et verrouiller le système
        raise HTTPException(400, "Le compte Super Administrateur ne peut pas être refusé.")
    u.status = "VALIDE" if b.approve else "REFUSE"
    s.commit()
    for d in s.scalars(select(Device)):  # diffusion à tous les appareils enregistrés
        notify(d.host, d.port, f"Compte {u.username} : {u.status.lower()}")
    return pub(u)


def vehicle_out(v: Vehicle, s: Session) -> dict:
    """Le véhicule + la date de sa prochaine intervention (planifiée ou en cours), utile aux fiches."""
    nxt = s.scalar(select(func.min(Maintenance.planned_date)).where(Maintenance.vehicle_id == v.id, Maintenance.status != "TERMINEE"))
    return row(v) | {"next_maintenance": nxt.isoformat() if nxt else None}


@app.get("/vehicles")
def vehicles(_: User = Depends(current), s: Session = Depends(db)):
    nxt = dict(s.execute(select(Maintenance.vehicle_id, func.min(Maintenance.planned_date))
                         .where(Maintenance.status != "TERMINEE").group_by(Maintenance.vehicle_id)).all())
    return [row(v) | {"next_maintenance": nxt[v.id].isoformat() if v.id in nxt else None}
            for v in s.scalars(select(Vehicle).order_by(Vehicle.id))]


@app.post("/vehicles", status_code=201)
def add_vehicle(b: VehicleIn, _: User = Depends(current), s: Session = Depends(db)):
    v = Vehicle(**b.model_dump(), image_url=media.DEFAULT_IMAGE[b.vtype])  # tout véhicule a une photo dès sa création
    s.add(v)
    s.commit()
    return vehicle_out(v, s)


@app.put("/vehicles/{vid}")
def update_vehicle(vid: int, b: VehicleIn, _: User = Depends(current), s: Session = Depends(db)):
    v = get_or_404(s, Vehicle, vid)
    if v.image_url == media.DEFAULT_IMAGE[v.vtype]:  # photo par défaut : elle suit le changement de type
        v.image_url = media.DEFAULT_IMAGE[b.vtype]
    apply(v, b)
    s.commit()
    return vehicle_out(v, s)


@app.get("/vehicles/{vid}/image")
def vehicle_image(vid: int, _: User = Depends(current), s: Session = Depends(db)):
    """Octets de la photo : lue dans la base (photo envoyée) ou téléchargée puis mise en cache sur le serveur."""
    v = get_or_404(s, Vehicle, vid)
    if v.image_url.startswith(media.UPLOAD_PREFIX):
        data, mime = v.image_data, media.sniff(v.image_data or b"")
    else:
        try:
            data, mime = media.load(v.image_url)
        except media.MediaError as e:
            raise HTTPException(404, str(e))
    if not data or not mime:
        raise HTTPException(404, "Photo introuvable")
    return Response(data, media_type=mime, headers={"Cache-Control": "private, max-age=3600"})


@app.put("/vehicles/{vid}/image")
async def set_vehicle_image(vid: int, request: Request, _: User = Depends(current), s: Session = Depends(db)):
    """Remplace la photo : le corps de la requête est le fichier image (JPEG, PNG, WebP ou GIF)."""
    data = await request.body()
    if len(data) > media.MAX_BYTES:
        raise HTTPException(413, "Image trop volumineuse (8 Mo maximum)")
    if not media.sniff(data):
        raise HTTPException(415, "Format d'image non pris en charge (JPEG, PNG, WebP ou GIF)")
    v = get_or_404(s, Vehicle, vid)
    v.image_url, v.image_data = media.UPLOAD_PREFIX + secrets.token_hex(6), data  # nouveau jeton : les postes rechargent la photo
    s.commit()
    return vehicle_out(v, s)


@app.delete("/vehicles/{vid}/image")
def reset_vehicle_image(vid: int, _: User = Depends(current), s: Session = Depends(db)):
    """Revient à la photo par défaut du type de véhicule."""
    v = get_or_404(s, Vehicle, vid)
    v.image_url, v.image_data = media.DEFAULT_IMAGE[v.vtype], None
    s.commit()
    return vehicle_out(v, s)


@app.delete("/vehicles/{vid}")
def delete_vehicle(vid: int, _: User = Depends(current), s: Session = Depends(db)):
    v = get_or_404(s, Vehicle, vid)
    n_m = s.scalar(select(func.count()).select_from(Maintenance).where(Maintenance.vehicle_id == vid))
    n_j = s.scalar(select(func.count()).select_from(Journey).where(Journey.vehicle_id == vid))
    if n_m or n_j:  # on ne perd pas l'historique en silence
        raise HTTPException(409, f"Suppression impossible : ce véhicule a {n_m} maintenance(s) et {n_j} trajet(s). "
                                 "Supprimez-les d'abord.")
    return delete(s, v)


@app.get("/maintenance")
def maintenance(_: User = Depends(current), s: Session = Depends(db)):
    return [with_plate(m, s) for m in s.scalars(select(Maintenance).order_by(Maintenance.planned_date))]


@app.post("/maintenance", status_code=201)
def add_maintenance(b: MaintIn, _: User = Depends(current), s: Session = Depends(db)):
    get_or_404(s, Vehicle, b.vehicle_id)
    m = Maintenance(**b.model_dump())
    s.add(m)
    if m.status == "TERMINEE":
        release_vehicle(s, m.vehicle_id)
    s.commit()
    return with_plate(m, s)


@app.put("/maintenance/{mid}")
def update_maintenance(mid: int, b: MaintIn, _: User = Depends(current), s: Session = Depends(db)):
    m = get_or_404(s, Maintenance, mid)
    get_or_404(s, Vehicle, b.vehicle_id)
    apply(m, b)
    if m.status == "TERMINEE":
        release_vehicle(s, m.vehicle_id)
    s.commit()
    return with_plate(m, s)


@app.patch("/maintenance/{mid}/done")
def finish_maintenance(mid: int, _: User = Depends(current), s: Session = Depends(db)):
    m = get_or_404(s, Maintenance, mid)
    m.status = "TERMINEE"
    release_vehicle(s, m.vehicle_id)
    s.commit()
    return with_plate(m, s)


@app.delete("/maintenance/{mid}")
def delete_maintenance(mid: int, _: User = Depends(current), s: Session = Depends(db)):
    return delete(s, get_or_404(s, Maintenance, mid))


@app.get("/journeys")
def journeys(_: User = Depends(current), s: Session = Depends(db)):
    return [with_plate(j, s) for j in s.scalars(select(Journey).order_by(Journey.depart_date.desc()))]


@app.post("/journeys", status_code=201)
def add_journey(b: JourneyIn, _: User = Depends(current), s: Session = Depends(db)):
    get_or_404(s, Vehicle, b.vehicle_id)
    j = Journey(**b.model_dump())
    s.add(j)
    s.commit()
    return with_plate(j, s)


@app.put("/journeys/{jid}")
def update_journey(jid: int, b: JourneyIn, _: User = Depends(current), s: Session = Depends(db)):
    j = get_or_404(s, Journey, jid)
    get_or_404(s, Vehicle, b.vehicle_id)
    apply(j, b)
    s.commit()
    return with_plate(j, s)


@app.delete("/journeys/{jid}")
def delete_journey(jid: int, _: User = Depends(current), s: Session = Depends(db)):
    return delete(s, get_or_404(s, Journey, jid))


@app.get("/stats")
def stats(_: User = Depends(current), s: Session = Depends(db)):
    count = lambda model, *w: s.scalar(select(func.count()).select_from(model).where(*w)) or 0  # noqa: E731
    return {
        "vehicles": count(Vehicle),
        "en_service": count(Vehicle, Vehicle.status == "EN_SERVICE"),
        "en_maintenance": count(Vehicle, Vehicle.status == "EN_MAINTENANCE"),
        "en_panne": count(Vehicle, Vehicle.status == "EN_PANNE"),
        "maintenance_open": count(Maintenance, Maintenance.status != "TERMINEE"),
        "journeys": count(Journey),
        "devices": count(Device),
    }
