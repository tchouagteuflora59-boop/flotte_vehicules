"""Mise à niveau d'une base créée avant l'ajout des photos (appelée au démarrage par init_db).

Pour une base neuve, db/init.sql ou create_all créent déjà le schéma final : rien à faire ici."""
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from ..server.media import DEFAULT_IMAGE
from .models import IMAGE_CHECK


def upgrade(engine: Engine) -> None:
    insp = inspect(engine)
    if "vehicles" not in insp.get_table_names():
        return
    if "image_url" in {c["name"] for c in insp.get_columns("vehicles")}:
        return
    pg = engine.dialect.name == "postgresql"
    with engine.begin() as c:
        c.execute(text("ALTER TABLE vehicles ADD COLUMN image_url VARCHAR(500)"))
        c.execute(text(f"ALTER TABLE vehicles ADD COLUMN image_data {'BYTEA' if pg else 'BLOB'}"))
        for vtype, ref in DEFAULT_IMAGE.items():  # les véhicules existants reçoivent la photo par défaut de leur type
            c.execute(text("UPDATE vehicles SET image_url = :ref WHERE vtype = :t"), {"ref": ref, "t": vtype})
        if pg:  # SQLite ne sait pas ajouter ces contraintes après coup (il ne sert qu'aux tests)
            c.execute(text("ALTER TABLE vehicles ALTER COLUMN image_url SET NOT NULL"))
            c.execute(text(f"ALTER TABLE vehicles ADD CONSTRAINT vehicles_image_check CHECK ({IMAGE_CHECK})"))
