from sqlalchemy import select

from ..db.models import User
from ..db.session import SessionLocal, init_db
from .security import hash_pw


def create_super_admin(username: str, full_name: str, password: str) -> None:
    """Un seul Super Administrateur par base : la règle est appliquée ici, pas seulement à l'écran."""
    init_db()
    with SessionLocal() as s:
        if s.scalar(select(User).where(User.role == "SUPER_ADMIN")):
            raise ValueError("Un Super Administrateur existe déjà pour cette base.")
        s.add(User(username=username, full_name=full_name, password_hash=hash_pw(password),
                   role="SUPER_ADMIN", status="VALIDE"))
        s.commit()
