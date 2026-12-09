from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from ..network.client import ApiError
from . import icons, theme
from .images import ImageStore
from .pages.accounts import ServerPage, ValidationPage
from .pages.dashboard import DashboardPage
from .pages.journeys import JourneysPage
from .pages.maintenance import MaintenancePage
from .pages.vehicles import VehiclesPage
from .widgets import Tag, bold, button, icon_label, label


class MainWindow(QMainWindow):
    def __init__(self, api, user: dict, settings):
        super().__init__()
        self.api, self.user = api, user
        self.setWindowTitle(f"flot_v ({settings.device})")
        self.resize(1320, 840)
        self.setMinimumSize(1000, 640)
        su = user["role"] == "SUPER_ADMIN"
        # ctx : ce que toutes les pages partagent (API, photos, navigation)
        images = ImageStore(api, Path.home() / ".flot_v" / settings.device / "images")
        self.ctx = SimpleNamespace(api=api, images=images, window=self)

        pages = [("dashboard", "Tableau de bord", "grid", DashboardPage(self.ctx)), ("vehicles", "Véhicules", "car", VehiclesPage(self.ctx)),
                 ("maintenance", "Maintenance", "wrench", MaintenancePage(self.ctx)), ("journeys", "Trajets", "route", JourneysPage(self.ctx))]
        address = f"{settings.server_host}:{settings.server_port}"
        if su:
            pages += [("validation", "Validation des comptes", "shield", ValidationPage(self.ctx)),
                      ("server", "Serveur et postes", "server", ServerPage(self.ctx, address))]
        self.keys = [k for k, *_ in pages]

        root = QWidget()
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(272)
        v = QVBoxLayout(side)
        v.setContentsMargins(16, 24, 16, 16)
        v.setSpacing(6)
        v.addWidget(label(f"flot<span style='color:{theme.PRIMARY}'>_v</span>", "logo"))
        v.addSpacing(6)
        v.addWidget(self._role_badge(su, user["full_name"]))
        v.addSpacing(10)

        self.stack, self.group, self.badge = QStackedWidget(), QButtonGroup(self), None
        for i, (key, text, ic, page) in enumerate(pages):
            b = QPushButton("  " + text)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setIcon(icons.icon(ic, theme.INK, 20, "#FFFFFF"))
            b.setIconSize(QSize(20, 20))
            if key == "validation":  # pastille rouge : nombre de comptes à valider
                lay = QHBoxLayout(b)
                lay.setContentsMargins(0, 0, 12, 0)
                lay.addStretch()
                self.badge = QLabel("0")
                self.badge.setObjectName("navbadge")
                self.badge.hide()
                lay.addWidget(self.badge)
            self.group.addButton(b, i)
            v.addWidget(b)
            self.stack.addWidget(page)
        self.group.idClicked.connect(self.go)
        v.addStretch()

        me = QFrame()
        me.setObjectName("mebox")
        m = QVBoxLayout(me)
        m.setContentsMargins(14, 12, 14, 12)
        m.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(icon_label("net", theme.PRIMARY, 18))
        top.addWidget(bold("Serveur"), 1)
        top.addWidget(Tag("server", "UP"))
        m.addLayout(top)
        m.addWidget(label(address, "muted"))
        m.addWidget(label(f"Appareil : {settings.device}", "muted"))
        v.addWidget(me)
        out = button("Se déconnecter", "ghost", "logout")
        out.clicked.connect(self.close)
        v.addWidget(out)

        h.addWidget(side)
        h.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self.group.button(0).setChecked(True)
        self.go(0)
        self.timer = QTimer(self)  # la pastille de validation se met à jour toute seule
        self.timer.timeout.connect(self.update_pending)
        self.timer.start(30_000)

    @staticmethod
    def _role_badge(su: bool, name: str) -> QFrame:
        f = QFrame()
        f.setObjectName("rolebadge")
        r = QHBoxLayout(f)
        r.setContentsMargins(12, 10, 12, 10)
        r.setSpacing(10)
        r.addWidget(icon_label("shield" if su else "userc", theme.PRIMARY_DARK, 22))
        col = QVBoxLayout()
        col.setSpacing(0)
        role = label("Super Administrateur" if su else "Administrateur", "rolename")
        col.addWidget(role)
        who = label(name, "muted")
        who.setWordWrap(True)
        col.addWidget(who)
        r.addLayout(col, 1)
        return f

    # --- navigation
    def go(self, i: int):
        self.stack.setCurrentIndex(i)
        self.group.button(i).setChecked(True)
        self.stack.widget(i).refresh()
        self.update_pending()

    def go_to(self, key: str):
        if key in self.keys:
            if key == "vehicles":
                self.stack.widget(self.keys.index("vehicles")).current = None
            self.go(self.keys.index(key))

    def open_vehicle(self, vid: int):
        page = self.stack.widget(self.keys.index("vehicles"))
        page.current = vid
        self.go(self.keys.index("vehicles"))

    def update_pending(self):
        if self.badge is None:
            return
        try:
            n = sum(u["status"] == "EN_ATTENTE" for u in self.api.get("/users"))
        except ApiError:
            return
        self.badge.setText(str(n))
        self.badge.setVisible(n > 0)

    def notify(self, msg: str):
        self.statusBar().showMessage(msg, 8000)
        self.update_pending()
