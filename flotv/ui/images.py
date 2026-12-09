"""Chargement des photos de véhicules : en arrière-plan, avec cache mémoire et cache disque du poste.

L'interface ne se fige jamais : en attendant la photo (ou si elle est introuvable), c'est l'illustration du type de
véhicule qui s'affiche. Une photo est rechargée automatiquement quand le serveur indique une nouvelle image_url."""
import hashlib
import time
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal
from PySide6.QtGui import QPixmap

from ..network.client import ApiClient, ApiError

RETRY_AFTER = 120  # secondes avant de réessayer une photo introuvable


class _Done(QObject):
    done = Signal(object, object)  # clé, octets ou None


class _Job(QRunnable):
    def __init__(self, api: ApiClient, vid: int, key: tuple, sig: _Done):
        super().__init__()
        self.api, self.vid, self.key, self.sig = api, vid, key, sig

    def run(self):
        try:
            data = self.api.get_bytes(f"/vehicles/{self.vid}/image")
        except ApiError:
            data = None
        self.sig.done.emit(self.key, data)


class ImageStore(QObject):
    ready = Signal()  # une photo vient d'arriver : les widgets se redessinent

    def __init__(self, api: ApiClient, cache_dir: Path):
        super().__init__()
        self.api, self.dir = api, cache_dir
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(4)
        self.sig = _Done()
        self.sig.done.connect(self._arrived)
        self.mem: dict[tuple, QPixmap] = {}
        self.pending: set[tuple] = set()
        self.failed: dict[tuple, float] = {}

    @staticmethod
    def key(v: dict) -> tuple:
        return v["id"], v.get("image_url", "")

    def _file(self, key: tuple) -> Path:
        return self.dir / f"{key[0]}-{hashlib.sha1(key[1].encode()).hexdigest()[:12]}.img"

    def get(self, v: dict) -> QPixmap | None:
        """Photo du véhicule si on l'a déjà ; sinon None, et son chargement démarre en arrière-plan."""
        key = self.key(v)
        if key in self.mem:
            return self.mem[key]
        f = self._file(key)
        if f.exists():
            pm = QPixmap(str(f))
            if not pm.isNull():
                self.mem[key] = pm
                return pm
        if key not in self.pending and time.time() - self.failed.get(key, 0) > RETRY_AFTER:
            self.pending.add(key)
            self.pool.start(_Job(self.api, v["id"], key, self.sig))
        return None

    def _arrived(self, key: tuple, data: bytes | None):
        self.pending.discard(key)
        pm = QPixmap()
        if data and pm.loadFromData(data):
            try:
                self.dir.mkdir(parents=True, exist_ok=True)
                self._file(key).write_bytes(data)
            except OSError:
                pass  # pas de cache disque : la photo reste en mémoire
            self.mem[key] = pm
        else:
            self.failed[key] = time.time()
        self.ready.emit()
