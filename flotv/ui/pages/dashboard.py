from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ...network.client import ApiError
from .. import theme
from ..widgets import (Card, Donut, KpiCard, PhotoLabel, ResponsiveGrid, Tag, bold, fmt_date, fr_date, header, icon_label, icon_text,
                       km, label, section_title, _clear)
from .base import Page


class JourneyCard(Card):
    """Trajet en cours : photo du véhicule, itinéraire, immatriculation, date et distance."""

    def __init__(self, j: dict, v: dict | None, store):
        super().__init__(clickable=True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        photo = PhotoLabel(store, 120)
        if v:
            photo.set_vehicle(v)
        tag = Tag("journey", j["status"])
        tag.setParent(photo)
        tag.move(12, 12)
        lay.addWidget(photo)
        body = QWidget()
        b = QVBoxLayout(body)
        b.setContentsMargins(18, 14, 18, 16)
        b.setSpacing(7)
        b.addWidget(bold(f"{j['origin']}  →  {j['destination']}", 17))
        b.addWidget(icon_text("car", j["plate"] + (f", {v['model']}" if v else "")))
        b.addWidget(icon_text("cal", f"{fmt_date(j['depart_date'])}   ·   {km(j['distance_km'])} km"))
        lay.addWidget(body)


class DashboardPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.head = header("Tableau de bord", "")
        self.v.addLayout(self.head)
        self.kpis = QHBoxLayout()
        self.kpis.setSpacing(16)
        self.v.addLayout(self.kpis)
        self.mid = QHBoxLayout()
        self.mid.setSpacing(16)
        self.v.addLayout(self.mid)
        self.v.addWidget(section_title("route", "Trajets en cours"))
        self.trips = ResponsiveGrid(290)
        self.v.addWidget(self.trips)
        self.v.addStretch()

    def refresh(self):
        api = self.ctx.api
        try:
            stats, vehicles, journeys = api.get("/stats"), api.get("/vehicles"), api.get("/journeys")
        except ApiError as e:
            return self.fail(e)
        self.head.subtitle.setText(f"Vue d'ensemble de la flotte, {fr_date(date.today())}")
        by_id = {v["id"]: v for v in vehicles}
        running = [j for j in journeys if j["status"] == "EN_COURS"]
        win = self.ctx.window

        self._fill(self.kpis, [
            self._kpi("car", "Véhicules", stats["vehicles"], "vehicles"),
            self._kpi("wrench", "Interventions à suivre", stats["maintenance_open"], "maintenance"),
            self._kpi("route", "Trajets en cours", len(running), "journeys"),
            self._kpi("alert", "En panne", stats["en_panne"], "vehicles")])

        donut_card = Card()
        d = QHBoxLayout(donut_card)
        d.setContentsMargins(24, 20, 24, 20)
        d.setSpacing(26)
        parts = [(theme.OK, stats["en_service"], "En service"), (theme.WARN, stats["en_maintenance"], "En maintenance"),
                 (theme.DANGER, stats["en_panne"], "En panne")]
        d.addWidget(Donut([(c, n) for c, n, _ in parts], "véhicules"))
        legend = QVBoxLayout()
        legend.setSpacing(10)
        legend.addWidget(bold("Aperçu de la flotte", 18))
        for color, n, text in parts:
            row = QHBoxLayout()
            dot = QLabel()
            dot.setFixedSize(12, 12)
            dot.setStyleSheet(f"background: {color}; border-radius: 6px;")
            row.addWidget(dot)
            row.addWidget(label(text), 1)
            row.addWidget(bold(str(n)))
            legend.addLayout(row)
        legend.addStretch()
        d.addLayout(legend, 1)

        alerts = Card()
        a = QVBoxLayout(alerts)
        a.setContentsMargins(24, 20, 24, 20)
        a.setSpacing(10)
        a.addWidget(bold("Alertes actives", 18))
        bad = [v for v in vehicles if v["status"] != "EN_SERVICE"]
        if not bad:
            ok = QHBoxLayout()
            ok.addWidget(icon_label("check", theme.OK, 22))
            ok.addWidget(label("Aucune alerte : toute la flotte est en service."), 1)
            a.addLayout(ok)
        for v in bad[:5]:
            row = Card(clickable=True, shadow=False)
            r = QHBoxLayout(row)
            r.setContentsMargins(12, 8, 12, 8)
            r.setSpacing(12)
            r.addWidget(Tag("vehicle", v["status"]))
            r.addWidget(bold(v["plate"]))
            r.addWidget(label(v["model"], "muted"), 1)
            row.clicked.connect(lambda v=v: win.open_vehicle(v["id"]))
            a.addWidget(row)
        a.addStretch()
        self._fill(self.mid, [donut_card, alerts], stretch=1)

        if running:
            self.trips.set_widgets([self._journey(j, by_id.get(j["vehicle_id"])) for j in running])
        else:
            empty = Card()
            e = QHBoxLayout(empty)
            e.setContentsMargins(22, 18, 22, 18)
            e.addWidget(icon_label("route", theme.MUTED, 22))
            e.addWidget(label("Aucun trajet en cours pour le moment.", "muted"), 1)
            self.trips.set_widgets([empty])

    def _kpi(self, ic, title, value, page):
        c = KpiCard(ic, title, value)
        c.clicked.connect(lambda: self.ctx.window.go_to(page))
        return c

    def _journey(self, j, v):
        c = JourneyCard(j, v, self.ctx.images)
        c.clicked.connect(lambda: self.ctx.window.open_vehicle(j["vehicle_id"]))
        return c

    @staticmethod
    def _fill(layout, widgets, stretch: int = 1):
        _clear(layout)
        for w in widgets:
            layout.addWidget(w, stretch, Qt.AlignTop)
