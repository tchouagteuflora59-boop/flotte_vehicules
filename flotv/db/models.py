"""Tables de la base. db/init.sql doit rester identique à ce fichier (mêmes noms, colonnes et contraintes)."""
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, LargeBinary, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

ROLES = ("SUPER_ADMIN", "ADMIN")
USER_STATUS = ("EN_ATTENTE", "VALIDE", "REFUSE")
VEHICLE_TYPES = ("camion", "pickup", "jeep", "fourgon", "berline")
VEHICLE_STATUS = ("EN_SERVICE", "EN_MAINTENANCE", "EN_PANNE")
MAINT_STATUS = ("PLANIFIEE", "EN_COURS", "TERMINEE")
JOURNEY_STATUS = ("PLANIFIE", "EN_COURS", "TERMINE")


def _in(column: str, values: tuple) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(_in("role", ROLES), name="users_role_check"),
                      CheckConstraint(_in("status", USER_STATUS), name="users_status_check"))
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(60), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="ADMIN")           # SUPER_ADMIN | ADMIN
    status: Mapped[str] = mapped_column(String(20), default="EN_ATTENTE")    # EN_ATTENTE | VALIDE | REFUSE
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Device(Base):
    """Poste connu du serveur : en simulation, l'adresse est (127.0.0.1, port de l'appareil)."""
    __tablename__ = "devices"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)
    host: Mapped[str] = mapped_column(String(60))
    port: Mapped[int]
    last_seen: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


# Règle de cohérence de la photo : image_url vaut « upload:<jeton> » si et seulement si la photo est stockée dans image_data.
IMAGE_CHECK = "(substr(image_url, 1, 7) = 'upload:') = (image_data IS NOT NULL)"


class Vehicle(Base):
    __tablename__ = "vehicles"
    __table_args__ = (CheckConstraint(_in("vtype", VEHICLE_TYPES), name="vehicles_vtype_check"),
                      CheckConstraint(_in("status", VEHICLE_STATUS), name="vehicles_status_check"),
                      CheckConstraint(IMAGE_CHECK, name="vehicles_image_check"))
    id: Mapped[int] = mapped_column(primary_key=True)
    plate: Mapped[str] = mapped_column(String(20), unique=True)
    model: Mapped[str] = mapped_column(String(80))
    vtype: Mapped[str] = mapped_column(String(20), default="berline")  # camion | pickup | jeep | fourgon | berline
    year: Mapped[int]
    mileage: Mapped[int] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(String(20), default="EN_SERVICE")  # EN_SERVICE | EN_MAINTENANCE | EN_PANNE
    # Photo, obligatoire : « https://... » (adresse directe), « wikipedia:<Article> » (photo principale de l'article)
    # ou « upload:<jeton> » (photo envoyée depuis un poste, stockée dans image_data). Voir flotv/server/media.py.
    image_url: Mapped[str] = mapped_column(String(500))
    image_data: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)


class Maintenance(Base):
    __tablename__ = "maintenances"
    __table_args__ = (CheckConstraint(_in("status", MAINT_STATUS), name="maintenances_status_check"),
                      Index("ix_maintenances_vehicle_id", "vehicle_id"))
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"))
    kind: Mapped[str] = mapped_column(String(120))
    planned_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="PLANIFIEE")  # PLANIFIEE | EN_COURS | TERMINEE


class Journey(Base):
    """Trajet sans chauffeur pour l'instant (section chauffeurs volontairement laissée de côté)."""
    __tablename__ = "journeys"
    __table_args__ = (CheckConstraint(_in("status", JOURNEY_STATUS), name="journeys_status_check"),
                      Index("ix_journeys_vehicle_id", "vehicle_id"))
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"))
    origin: Mapped[str] = mapped_column(String(80))
    destination: Mapped[str] = mapped_column(String(80))
    depart_date: Mapped[date] = mapped_column(Date)
    distance_km: Mapped[int] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(String(20), default="PLANIFIE")  # PLANIFIE | EN_COURS | TERMINE
