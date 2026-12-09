import threading

import uvicorn

from ..db.session import init_db


class EmbeddedServer:
    """Serveur API lancé dans le poste Super Administrateur (fil séparé de l'interface)."""

    def __init__(self, host: str, port: int):
        cfg = uvicorn.Config("flotv.server.app:app", host=host, port=port, log_level="warning")
        self.server = uvicorn.Server(cfg)

    def start(self) -> None:
        init_db()
        threading.Thread(target=self.server.run, daemon=True).start()

    def stop(self) -> None:
        self.server.should_exit = True
