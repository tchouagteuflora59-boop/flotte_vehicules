"""Composants visuels réutilisables : cartes, pastilles d'état, photo de véhicule, graphique en anneau, tableaux, grille."""
from datetime import date, datetime

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QButtonGroup, QFrame, QGraphicsDropShadowEffect, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from . import art, icons, theme

TYPE_LABEL = {"camion": "Camion", "pickup": "Pick-up", "jeep": "Jeep 4x4", "fourgon": "Fourgon", "berline": "Berline"}
ROLE_LABEL = {"SUPER_ADMIN": "Super Administrateur", "ADMIN": "Administrateur"}
# domaine -> état -> (couleur de la pastille, icône, texte)
TAGS = {
    "vehicle": {"EN_SERVICE": ("ok", "check", "En service"), "EN_MAINTENANCE": ("mt", "wrench", "En maintenance"),
                "EN_PANNE": ("pn", "alert", "En panne")},
    "maintenance": {"PLANIFIEE": ("gy", "cal", "Planifiée"), "EN_COURS": ("mt", "wrench", "En cours"), "TERMINEE": ("ok", "check", "Terminée")},
    "journey": {"PLANIFIE": ("gy", "cal", "Planifié"), "EN_COURS": ("bl", "route", "En cours"), "TERMINE": ("ok", "check", "Terminé")},
    "server": {"UP": ("ok", "check", "En ligne")},
    "user": {"EN_ATTENTE": ("gy", "cal", "En attente"), "VALIDE": ("ok", "check", "Validé"), "REFUSE": ("pn", "x", "Refusé")},
}
_DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
_MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


# --- formats -------------------------------------------------------------------------------------------------------

def fr_date(d: date) -> str:
    return f"{_DAYS[d.weekday()]} {d.day} {_MONTHS[d.month - 1]} {d.year}"


def fmt_date(iso: str | None) -> str:
    return datetime.fromisoformat(iso[:10]).strftime("%d/%m/%Y") if iso else "—"


def fmt_datetime(iso: str | None) -> str:
    return datetime.fromisoformat(iso).strftime("%d/%m/%Y %H:%M") if iso else "—"


def km(n: int) -> str:
    return f"{n:,}".replace(",", "\u202f")  # espace fine insécable : 84 120


def initials(name: str) -> str:
    return "".join(w[0] for w in name.replace(".", " ").split()[:2]).upper() or "?"


# --- briques simples -----------------------------------------------------------------------------------------------

def button(text: str, kind: str = "primary", ic: str | None = None, compact: bool = False) -> QPushButton:
    b = QPushButton(text)
    b.setObjectName(kind)
    b.setCursor(Qt.PointingHandCursor)
    if compact:
        b.setProperty("compact", True)
    if ic:
        color = "#FFFFFF" if kind == "primary" else theme.DANGER if kind == "danger" else theme.PRIMARY
        b.setIcon(icons.icon(ic, color, 18 if compact else 20))
        b.setIconSize(QSize(18, 18) if compact else QSize(20, 20))
    return b


def icon_button(ic: str, tooltip: str, tone: str = "") -> QPushButton:
    b = QPushButton()
    b.setObjectName("iconbtn")
    b.setCursor(Qt.PointingHandCursor)
    b.setToolTip(tooltip)
    b.setIcon(icons.icon(ic, theme.DANGER if tone == "danger" else theme.PRIMARY, 18))
    b.setIconSize(QSize(18, 18))
    b.setFixedSize(36, 34)
    if tone:
        b.setProperty("tone", tone)
    return b


def link_button(text: str, ic: str | None = None) -> QPushButton:
    b = QPushButton(text)
    b.setObjectName("link")
    b.setCursor(Qt.PointingHandCursor)
    if ic:
        b.setIcon(icons.icon(ic, theme.PRIMARY, 18))
    return b


def label(text: str, kind: str = "") -> QLabel:
    lb = QLabel(text)
    if kind:
        lb.setObjectName(kind)
    return lb


def bold(text: str, size: int = 0) -> QLabel:
    lb = QLabel(text)
    lb.setStyleSheet(f"font-weight: 700;{f' font-size: {size}px;' if size else ''}")
    return lb


def icon_label(name: str, color: str = theme.PRIMARY, size: int = 18) -> QLabel:
    lb = QLabel()
    lb.setPixmap(icons.pixmap(name, color, size))
    lb.setFixedSize(size, size)
    return lb


def icon_text(name: str, text: str, muted: bool = True, color: str = theme.MUTED) -> QWidget:
    """Petite ligne : icône + texte (kilométrage, date, chauffeur...)."""
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(8)
    h.addWidget(icon_label(name, color, 16))
    lb = label(text, "muted" if muted else "")
    h.addWidget(lb, 1)
    return w


def section_title(ic: str, text: str) -> QWidget:
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(10)
    h.addWidget(icon_label(ic, theme.PRIMARY, 22))
    h.addWidget(label(text, "h2"))
    h.addStretch()
    return w


def header(title: str, subtitle: str, *actions: QWidget) -> QHBoxLayout:
    """En-tête de page : titre et sous-titre à gauche, boutons d'action à droite."""
    head = QHBoxLayout()
    t = QVBoxLayout()
    t.setSpacing(2)
    t.addWidget(label(title, "h1"))
    sub = label(subtitle, "muted")
    t.addWidget(sub)
    head.addLayout(t)
    head.addStretch()
    for a in actions:
        head.addWidget(a, 0, Qt.AlignTop)
    head.subtitle = sub  # pour la mettre à jour après chargement
    return head


def search_box(placeholder: str) -> QLineEdit:
    le = QLineEdit()
    le.setObjectName("search")
    le.setPlaceholderText(placeholder)
    le.addAction(icons.icon("search", theme.MUTED, 18), QLineEdit.LeadingPosition)
    le.setClearButtonEnabled(True)
    le.setMinimumWidth(320)
    le.setMaximumWidth(400)
    return le


class Card(QFrame):
    """Carte blanche arrondie avec ombre douce ; clickable=True : survol et signal clicked."""
    clicked = Signal()

    def __init__(self, clickable: bool = False, shadow: bool = True):
        super().__init__()
        self.setObjectName("card")
        self.setProperty("clickable", clickable)
        self._clickable = clickable
        if clickable:
            self.setCursor(Qt.PointingHandCursor)
        if shadow:
            fx = QGraphicsDropShadowEffect(self)
            fx.setBlurRadius(26)
            fx.setOffset(0, 5)
            fx.setColor(theme.SHADOW)
            self.setGraphicsEffect(fx)

    def mouseReleaseEvent(self, e):
        if self._clickable and e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)


class Tag(QFrame):
    """Pastille d'état colorée avec icône : En service, En panne, Planifiée, Validé..."""

    def __init__(self, domain: str, status: str):
        super().__init__()
        tone, ic, text = TAGS[domain].get(status, ("gy", "cal", status))
        self.setObjectName("tag")
        self.setProperty("tone", tone)
        h = QHBoxLayout(self)
        h.setContentsMargins(9, 3, 11, 3)
        h.setSpacing(5)
        h.addWidget(icon_label(ic, theme.TONES[tone][0], 14))
        h.addWidget(QLabel(text))
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)


class ElidedLabel(QLabel):
    """Texte tronqué par « … » au lieu de déborder sur la colonne voisine."""

    def __init__(self, text: str = "", kind: str = "", weight: int = 0):
        super().__init__(text)
        if kind:
            self.setObjectName(kind)
        if weight:
            self.setStyleSheet(f"font-weight: {weight};")
        self.setToolTip(text)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def minimumSizeHint(self):
        return QSize(10, super().minimumSizeHint().height())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setFont(self.font())
        p.setPen(self.palette().color(self.foregroundRole()))
        p.drawText(self.rect(), int(self.alignment() | Qt.AlignVCenter), QFontMetrics(self.font()).elidedText(self.text(), Qt.ElideRight, self.width()))


class Avatar(QLabel):
    def __init__(self, name: str, size: int = 38):
        super().__init__(initials(name))
        self.setObjectName("avatar")
        self.setAlignment(Qt.AlignCenter)
        self.setFixedSize(size, size)
        self.setStyleSheet(f"border-radius: {size // 2}px; font-size: {max(11, size // 3)}px;")


# --- photo de véhicule ---------------------------------------------------------------------------------------------

class PhotoLabel(QWidget):
    """Photo du véhicule (cadrée sans déformation). Illustration du type tant que la photo n'est pas arrivée."""

    def __init__(self, store, height: int = 150, radius: int = 15, rounded: str = "top"):
        super().__init__()
        self.store, self.v, self.radius, self.rounded, self.custom = store, None, radius, rounded, None
        if height:
            self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        if store:
            store.ready.connect(self.update)

    def set_vehicle(self, v: dict) -> None:
        self.v = v
        self.update()

    def set_pixmap(self, pm) -> None:
        """Image choisie par l'utilisateur (aperçu avant enregistrement) ; None pour revenir au véhicule."""
        self.custom = pm
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        w, h, r = self.width(), self.height(), self.radius
        path = QPainterPath()
        if self.rounded == "top":
            path.addRoundedRect(QRectF(0, 0, w, h + r), r, r)  # les coins du bas sortent du widget : seuls ceux du haut sont arrondis
        else:
            path.addRoundedRect(QRectF(0, 0, w, h), r, r)
        p.setClipPath(path)
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0, QColor(theme.TINT))
        grad.setColorAt(1, QColor(theme.mix(theme.PRIMARY, theme.WHITE, 0.80)))
        p.fillRect(self.rect(), grad)
        pm = self.custom if self.custom is not None else (self.store.get(self.v) if self.store and self.v and "id" in self.v else None)
        if not self.v and pm is None:
            return
        if pm is not None and not pm.isNull():
            s = max(w / pm.width(), h / pm.height())  # remplit le cadre, quitte à rogner les bords
            dw, dh = pm.width() * s, pm.height() * s
            p.drawPixmap(QRectF((w - dw) / 2, (h - dh) / 2, dw, dh), pm, QRectF(pm.rect()))
        else:
            ill = art.vehicle_pixmap((self.v or {}).get("vtype", "berline"), max(40, int(min(w * 0.72, h * 2.1))))
            iw, ih = ill.width() / 2, ill.height() / 2
            p.drawPixmap(QRectF((w - iw) / 2, (h - ih) / 2 + h * 0.04, iw, ih), ill, QRectF(ill.rect()))


class VehicleCard(Card):
    """Fiche d'un véhicule : photo, état, immatriculation, type et modèle, kilométrage, prochain entretien."""

    def __init__(self, v: dict, store):
        super().__init__(clickable=True)
        self.v = v
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        photo = PhotoLabel(store, 150)
        photo.set_vehicle(v)
        tag = Tag("vehicle", v["status"])
        tag.setParent(photo)
        tag.move(12, 12)
        lay.addWidget(photo)
        body = QWidget()
        b = QVBoxLayout(body)
        b.setContentsMargins(18, 14, 18, 16)
        b.setSpacing(7)
        b.addWidget(bold(v["plate"], 18))
        b.addWidget(label(f"{TYPE_LABEL.get(v['vtype'], v['vtype'])}, {v['model']}, {v['year']}"))
        b.addWidget(icon_text("gauge", f"{km(v['mileage'])} km"))
        nxt = v.get("next_maintenance")
        b.addWidget(icon_text("wrench", f"Prochain entretien : {fmt_date(nxt)}" if nxt else "Aucun entretien planifié"))
        lay.addWidget(body)


class KpiCard(Card):
    def __init__(self, ic: str, title: str, value):
        super().__init__(clickable=True)
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 18, 20, 18)
        top = QHBoxLayout()
        top.addWidget(label(title, "muted"), 1, Qt.AlignTop)
        box = QLabel()
        box.setObjectName("kpiicon")
        box.setFixedSize(44, 44)
        box.setAlignment(Qt.AlignCenter)
        box.setPixmap(icons.pixmap(ic, theme.PRIMARY, 24))
        top.addWidget(box)
        v.addLayout(top)
        v.addWidget(label(str(value), "kpi"))


class Stat(QWidget):
    """Une information de fiche : petite icône + libellé, valeur en gras en dessous."""

    def __init__(self, ic: str, title: str, value: str):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        v.addWidget(icon_text(ic, title))
        v.addWidget(bold(value, 17))


class Donut(QWidget):
    """Graphique en anneau : parts = [(couleur, valeur)], total au centre."""

    def __init__(self, parts: list[tuple[str, int]], caption: str):
        super().__init__()
        self.parts, self.caption = parts, caption
        self.setFixedSize(170, 170)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(14, 14, self.width() - 28, self.height() - 28)
        total = sum(v for _, v in self.parts)
        p.setPen(QPen(QColor(theme.LINE), 16, Qt.SolidLine, Qt.FlatCap))
        p.drawArc(rect, 0, 360 * 16)
        angle = 90 * 16
        for color, value in self.parts:
            if value and total:
                span = round(value / total * 360 * 16)
                p.setPen(QPen(QColor(color), 16, Qt.SolidLine, Qt.FlatCap))
                p.drawArc(rect, angle, -span)
                angle -= span
        f = p.font()
        f.setPixelSize(32)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(theme.INK))
        p.drawText(QRectF(0, 52, self.width(), 40), Qt.AlignCenter, str(total))
        f.setPixelSize(12)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(theme.MUTED))
        p.drawText(QRectF(0, 90, self.width(), 20), Qt.AlignCenter, self.caption)


# --- filtres, tableau, grille --------------------------------------------------------------------------------------

class ChipBar(QWidget):
    """Filtres en pastilles : Tous / En service / En panne..."""
    changed = Signal(str)

    def __init__(self, items: list[tuple[str, str]]):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        self.group = QButtonGroup(self)
        self.key = items[0][0]
        for i, (key, text) in enumerate(items):
            b = QPushButton(text)
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(i == 0)
            b.clicked.connect(lambda _=False, k=key: self._pick(k))
            self.group.addButton(b, i)
            h.addWidget(b)
        h.addStretch()

    def _pick(self, key: str):
        self.key = key
        self.changed.emit(key)


def _clear(layout) -> None:
    """Vide un layout : les widgets sont détachés tout de suite (puis détruits par Qt à son rythme)."""
    while layout.count():
        it = layout.takeAt(0)
        if (w := it.widget()) is not None:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        elif it.layout():
            _clear(it.layout())


def hline(strong: bool = False) -> QFrame:
    f = QFrame()
    f.setObjectName("hline")
    f.setProperty("strong", strong)
    f.setFixedHeight(2 if strong else 1)
    return f


class DataTable(Card):
    """Tableau dans une carte : colonnes = [(titre, largeur relative)], lignes = listes de widgets-cellules."""

    def __init__(self, columns: list[tuple[str, int]]):
        super().__init__()
        self.columns = columns
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 10, 14, 12)
        v.setSpacing(0)
        head = QHBoxLayout()
        head.setContentsMargins(6, 4, 6, 8)
        head.setSpacing(8)
        self.heads = []
        for title, stretch in columns:
            lb = label(title, "th")
            lb.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            head.addWidget(lb, stretch)
            self.heads.append(lb)
        v.addLayout(head)
        v.addWidget(hline(True))
        self.body = QVBoxLayout()
        self.body.setSpacing(0)
        v.addLayout(self.body)

    def set_rows(self, rows: list[list[QWidget]], empty: str = "Aucun résultat") -> None:
        _clear(self.body)
        if not rows:
            lb = label(empty, "muted")
            lb.setAlignment(Qt.AlignCenter)
            lb.setContentsMargins(0, 28, 0, 28)
            self.body.addWidget(lb)
            return
        # largeur minimale commune à chaque colonne (en-tête compris) : les colonnes restent alignées d'une ligne à l'autre
        for c, head in enumerate(self.heads):
            mw = max(cells[c].minimumWidth() for cells in rows)
            head.setMinimumWidth(mw)
            for cells in rows:
                cells[c].setMinimumWidth(mw)
        for cells in rows:
            f = QFrame()
            f.setObjectName("row")
            f.setMinimumHeight(60)
            h = QHBoxLayout(f)
            h.setContentsMargins(6, 6, 6, 6)
            h.setSpacing(8)
            for (_, stretch), w in zip(self.columns, cells):
                w.setSizePolicy(QSizePolicy.Ignored, w.sizePolicy().verticalPolicy())
                h.addWidget(w, stretch, Qt.AlignVCenter)
            self.body.addWidget(f)
            self.body.addWidget(hline())


def text_cell(text: str, muted: bool = False, weight: int = 0) -> QLabel:
    return ElidedLabel(text, "muted" if muted else "", weight)


def tag_cell(domain: str, status: str) -> QWidget:
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.addWidget(Tag(domain, status))
    h.addStretch()
    return w


def actions_cell(*buttons: QWidget) -> QWidget:
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(6)
    h.addStretch()
    for b in buttons:
        b.ensurePolished()  # la feuille de style doit s'appliquer pour que sizeHint compte les marges des boutons
        h.addWidget(b)
    w.setMinimumWidth(sum(b.sizeHint().width() for b in buttons) + 6 * max(0, len(buttons) - 1))  # jamais de bouton rogné
    return w


def vehicle_cell(store, v: dict | None, fallback: str = "") -> QWidget:
    """Miniature de la photo + immatriculation en gras + modèle."""
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(12)
    if v:
        ph = PhotoLabel(store, 42, 9, "all")
        ph.setFixedWidth(62)
        ph.set_vehicle(v)
        h.addWidget(ph)
    t = QVBoxLayout()
    t.setSpacing(0)
    t.addWidget(ElidedLabel(v["plate"] if v else fallback, "", 700))
    if v:
        t.addWidget(ElidedLabel(v["model"], "muted"))
    h.addLayout(t, 1)
    return w


def person_cell(name: str) -> QWidget:
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(12)
    h.addWidget(Avatar(name))
    h.addWidget(ElidedLabel(name, "", 700), 1)
    return w


class ResponsiveGrid(QWidget):
    """Grille de cartes : le nombre de colonnes s'adapte à la largeur de la fenêtre."""

    def __init__(self, min_width: int = 290, gap: int = 16):
        super().__init__()
        self.min_width, self.gap, self.cols, self.items = min_width, gap, 0, []
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(gap)

    def set_widgets(self, widgets: list[QWidget]) -> None:
        _clear(self.grid)
        self.items, self.cols = widgets, 0
        self._layout()

    def _layout(self) -> None:
        cols = max(1, (self.width() + self.gap) // (self.min_width + self.gap))
        if cols == self.cols:
            return
        self.cols = cols
        while self.grid.count():
            self.grid.takeAt(0)  # on retire les cases sans détruire les widgets
        for i in range(self.grid.columnCount()):
            self.grid.setColumnStretch(i, 0)
        for i, w in enumerate(self.items):
            self.grid.addWidget(w, i // cols, i % cols, Qt.AlignTop)
        for c in range(cols):
            self.grid.setColumnStretch(c, 1)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._layout()
