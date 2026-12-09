"""Tests de l'interface : l'application réelle (serveur + fenêtre) pilotée en mode hors écran, sans écran ni Internet."""
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QBuffer, QByteArray, QIODevice  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QPushButton  # noqa: E402

from flotv.config import DeviceSettings  # noqa: E402
from flotv.db.models import Base  # noqa: E402
from flotv.db.session import engine  # noqa: E402
from flotv.network.client import ApiClient, ApiError  # noqa: E402
from flotv.server import media, security  # noqa: E402
from flotv.server.bootstrap import create_super_admin  # noqa: E402
from flotv.server.runner import EmbeddedServer  # noqa: E402
from flotv.ui import actions  # noqa: E402
from flotv.ui.dialogs import FormDialog  # noqa: E402
from flotv.ui.main_window import MainWindow  # noqa: E402
from flotv.ui.widgets import VehicleCard  # noqa: E402


def pump(ms: int = 150):
    t = time.time()
    while time.time() - t < ms / 1000:
        QApplication.processEvents()
        time.sleep(0.01)


def jpeg() -> bytes:
    img = QImage(60, 40, QImage.Format_RGB32)
    img.fill(QColor("#336699"))
    raw = QByteArray()
    buf = QBuffer(raw)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "JPEG")
    buf.close()
    return bytes(raw)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def win(app):
    def offline(*_a, **_k):  # aucun accès à Internet pendant les tests : les illustrations s'affichent
        raise media.MediaError("hors ligne")
    media.http_get = offline
    os.environ["FLOTV_MEDIA_DIR"] = tempfile.mkdtemp()
    os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    security.TOKENS.clear()
    create_super_admin("boss", "Le Chef", "secret")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = EmbeddedServer("127.0.0.1", port)
    srv.start()
    api = ApiClient("127.0.0.1", port)
    for _ in range(60):
        try:
            api.health()
            break
        except ApiError:
            time.sleep(0.2)
    user = api.login("boss", "secret")
    st = DeviceSettings.load("superuser")
    st.server_port = port
    w = MainWindow(api, user, st)
    w.resize(1300, 850)
    w.show()
    yield w
    w.close()
    srv.stop()


def page(win, key):
    return win.stack.widget(win.keys.index(key))


def accept_dialog(monkeypatch, values: dict):
    monkeypatch.setattr(FormDialog, "exec", lambda self: QDialog.Accepted)
    monkeypatch.setattr(FormDialog, "values", lambda self: dict(values))


V = {"plate": "LT 101 AA", "model": "Toyota Hilux", "vtype": "pickup", "year": 2022, "mileage": 5000}
NO_PHOTO = {"data": None, "reset": False}


def test_vehicle_crud_with_photo(win, monkeypatch):
    vp, api = page(win, "vehicles"), win.api
    win.go_to("vehicles")
    accept_dialog(monkeypatch, V | {"photo": {"data": jpeg(), "reset": False}})
    assert actions.add_vehicle(vp)
    v = api.get("/vehicles")[0]
    assert v["image_url"].startswith("upload:") and api.get_bytes(f"/vehicles/{v['id']}/image")[:3] == b"\xff\xd8\xff"

    accept_dialog(monkeypatch, V | {"mileage": 9000, "status": "EN_PANNE", "photo": {"data": None, "reset": True}})
    assert actions.edit_vehicle(vp, v)
    v = api.get("/vehicles")[0]
    assert (v["mileage"], v["status"], v["image_url"]) == (9000, "EN_PANNE", media.DEFAULT_IMAGE["pickup"])  # photo par défaut rétablie

    accept_dialog(monkeypatch, V | {"plate": "CE 202 BB", "photo": NO_PHOTO})
    assert actions.add_vehicle(vp)
    assert api.get("/vehicles")[1]["image_url"] == media.DEFAULT_IMAGE["pickup"]  # sans photo choisie : photo du type


def test_every_page_renders(win):
    for key in win.keys:
        win.go_to(key)
        pump()
    win.go_to("vehicles")
    pump()
    assert len(page(win, "vehicles").findChildren(VehicleCard)) == 2


def test_search_and_filter_chips(win):
    vp = page(win, "vehicles")
    win.go_to("vehicles")
    cards = lambda: len(vp.findChildren(VehicleCard))  # noqa: E731
    pump()
    vp.chips._pick("EN_PANNE")
    pump()
    assert cards() == 1
    vp.chips._pick("")
    vp.search.setText("ce 202")
    pump()
    assert cards() == 1
    vp.search.setText("")
    pump()
    assert cards() == 2


def test_detail_view_and_status_button(win):
    vp = page(win, "vehicles")
    broken = next(v for v in win.api.get("/vehicles") if v["status"] == "EN_PANNE")
    win.open_vehicle(broken["id"])
    pump()
    assert vp.detail_view.isVisible() and not vp.list_view.isVisible()
    next(b for b in vp.detail_view.findChildren(QPushButton) if b.text() == "Remettre en service").click()
    pump()
    assert next(v for v in win.api.get("/vehicles") if v["id"] == broken["id"])["status"] == "EN_SERVICE"
    next(b for b in vp.detail_view.findChildren(QPushButton) if b.text().strip() == "Retour aux véhicules").click()
    assert vp.list_view.isVisible()


def test_pending_accounts_badge(win):
    win.api.post("/auth/register", {"username": "ana", "full_name": "Ana Test", "password": "pw"})
    win.go_to("validation")
    pump()
    assert win.badge.isVisible() and win.badge.text() == "1"
    next(b for b in page(win, "validation").findChildren(QPushButton) if b.text().strip() == "Valider").click()
    pump()
    assert not win.badge.isVisible()


def test_primary_colors_are_global():
    """Changer FLOTV_PRIMARY une seule fois recolore tout : feuille de style, pastilles, fonds, bordures."""
    code = "import flotv.ui.theme as t; print(t.PRIMARY, t.TINT, t.LINE, t.GRADIENT in t.QSS, t.QSS.count(t.PRIMARY) > 5)"
    root = Path(__file__).resolve().parents[1]

    def run(**env):
        e = {k: v for k, v in os.environ.items() if not k.startswith("FLOTV_")} | {"QT_QPA_PLATFORM": "offscreen"} | env
        return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=root, env=e).stdout.split()

    default, green = run(), run(FLOTV_PRIMARY="#0E9F6E", FLOTV_PRIMARY_DARK="#047857")
    assert default[0] == "#6B3BE8" and green[0] == "#0E9F6E"
    assert default[1:3] != green[1:3]            # fonds et bordures dérivés changent aussi
    assert default[3:] == green[3:] == ["True", "True"]
