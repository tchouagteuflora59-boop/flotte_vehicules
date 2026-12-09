"""Configuration globale et réglages propres à chaque appareil (simulé ou réel)."""
import json
import os
from pathlib import Path
from dataclasses import asdict, dataclass, field, fields
from dotenv import load_dotenv
from sqlalchemy.engine import URL

load_dotenv()


def _db_url() -> str:
    """DATABASE_URL si elle est définie, sinon construite à partir des variables POSTGRES_* et DB_PORT.

    DB_PORT est aussi lu par docker-compose.yml : le port publié par Docker et celui de l'application
    viennent de la même variable. Le port par défaut est 5433 (le 5432 est souvent déjà pris).
    """
    if url := os.getenv("DATABASE_URL"):
        return url
    return URL.create(
        "postgresql+psycopg",
        username=os.getenv("POSTGRES_USER", "flotv"),
        password=os.getenv("POSTGRES_PASSWORD", "flotv_dev"),
        host="127.0.0.1",
        port=int(os.getenv("DB_PORT", "5433")),
        database=os.getenv("POSTGRES_DB", "flotv"),
    ).render_as_string(hide_password=False)


DB_URL = _db_url()
DEFAULT_SERVER_PORT = int(os.getenv("SERVER_PORT", "8765"))


@dataclass
class DeviceSettings:
    """Un dossier ~/.flot_v/<device>/ par appareil : plusieurs instances ne se marchent pas dessus."""
    device: str
    mode: str = ""                 # "super_admin" | "client" (vide = premier lancement)
    server_host: str = "127.0.0.1"
    server_port: int = DEFAULT_SERVER_PORT
    device_host: str = "127.0.0.1"
    device_port: int = 0           # "adresse" de l'appareil en simulation (0 = pas d'écoute)
    network_granted: bool = False
    path: Path = field(default=None, repr=False)

    @classmethod
    def load(cls, device: str, device_port: int = 0) -> "DeviceSettings":
        folder = Path.home() / ".flot_v" / device
        folder.mkdir(parents=True, exist_ok=True)
        f = folder / "settings.json"
        data = json.loads(f.read_text()) if f.exists() else {}
        known = {f.name for f in fields(cls)} - {"device", "path"}
        data = {k: v for k, v in data.items() if k in known}  # "device" est déjà donné en argument
        if data.get("mode") == "super_user":  # ancien nom du rôle, avant le renommage
            data["mode"] = "super_admin"
        s = cls(device=device, **data)
        s.path = f
        if device_port:
            s.device_port = device_port
        return s

    def save(self) -> None:
        d = asdict(self)
        d.pop("path")
        self.path.write_text(json.dumps(d, indent=2))
