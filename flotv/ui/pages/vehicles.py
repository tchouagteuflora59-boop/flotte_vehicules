from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from ...network.client import ApiError
from .. import actions
from ..widgets import (TYPE_LABEL, Card, ChipBar, DataTable, PhotoLabel, ResponsiveGrid, Stat, Tag, VehicleCard, actions_cell, bold, button,
                       fmt_date, header, icon_button, km, label, link_button, search_box, section_title, tag_cell, text_cell, _clear)
from .base import Page


class VehiclesPage(Page):
    """Deux vues : la grille des véhicules (cartes avec photo) et la fiche détaillée d'un véhicule."""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.vehicles: list = []
        self.current: int | None = None

        # --- vue liste
        self.list_view = QWidget()
        lv = QVBoxLayout(self.list_view)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(18)
        add = button("Ajouter un véhicule", "primary", "plus")
        add.clicked.connect(lambda: self.changed(actions.add_vehicle(self)))
        self.head = header("Véhicules", "", add)
        lv.addLayout(self.head)
        bar = QHBoxLayout()
        bar.setSpacing(14)
        self.search = search_box("Rechercher une plaque, un modèle ou un type")
        self.search.textChanged.connect(self.render_list)
        bar.addWidget(self.search)
        self.chips = ChipBar([("", "Tous"), ("EN_SERVICE", "En service"), ("EN_MAINTENANCE", "En maintenance"), ("EN_PANNE", "En panne")])
        self.chips.changed.connect(self.render_list)
        bar.addWidget(self.chips, 1)
        lv.addLayout(bar)
        self.grid = ResponsiveGrid(290)
        lv.addWidget(self.grid)
        self.v.addWidget(self.list_view)

        # --- vue détail
        self.detail_view = QWidget()
        self.dv = QVBoxLayout(self.detail_view)
        self.dv.setContentsMargins(0, 0, 0, 0)
        self.dv.setSpacing(18)
        self.v.addWidget(self.detail_view)
        self.v.addStretch()
        self.detail_view.hide()

    # --- navigation
    def show_list(self):
        self.current = None
        self.refresh()

    def show_vehicle(self, vid: int):
        self.current = vid
        self.refresh()

    def changed(self, ok: bool):
        if ok:
            self.refresh()

    def refresh(self):
        try:
            self.vehicles = self.ctx.api.get("/vehicles")
            if self.current is not None:
                self.maints = [m for m in self.ctx.api.get("/maintenance") if m["vehicle_id"] == self.current]
                self.trips = [j for j in self.ctx.api.get("/journeys") if j["vehicle_id"] == self.current]
        except ApiError as e:
            return self.fail(e)
        v = next((x for x in self.vehicles if x["id"] == self.current), None)
        if v is None:
            self.current = None
        self.list_view.setVisible(v is None)
        self.detail_view.setVisible(v is not None)
        if v is None:
            self.head.subtitle.setText(f"{len(self.vehicles)} véhicule(s) : camions, pick-up, jeeps, fourgons et berlines")
            self.render_list()
        else:
            self.render_detail(v)

    # --- liste
    def render_list(self, *_):
        text, state = self.search.text().strip().lower(), self.chips.key
        shown = [v for v in self.vehicles if (not state or v["status"] == state)
                 and text in f"{v['plate']} {v['model']} {TYPE_LABEL.get(v['vtype'], '')} {v['year']}".lower()]
        cards = []
        for v in shown:
            c = VehicleCard(v, self.ctx.images)
            c.clicked.connect(lambda v=v: self.show_vehicle(v["id"]))
            cards.append(c)
        if not cards:
            empty = label("Aucun véhicule ne correspond à votre recherche.", "muted")
            cards = [empty]
        self.grid.set_widgets(cards)

    # --- détail
    def render_detail(self, v: dict):
        _clear(self.dv)
        back = link_button("Retour aux véhicules", "back")
        back.clicked.connect(self.show_list)
        self.dv.addWidget(back)

        top = Card()
        t = QVBoxLayout(top)
        t.setContentsMargins(20, 20, 20, 20)
        t.setSpacing(16)
        row = QHBoxLayout()
        row.setSpacing(22)
        photo = PhotoLabel(self.ctx.images, 170, 14, "all")
        photo.setFixedWidth(280)
        photo.set_vehicle(v)
        row.addWidget(photo)
        info = QVBoxLayout()
        info.setSpacing(8)
        line = QHBoxLayout()
        line.setSpacing(14)
        line.addWidget(bold(v["plate"], 28))
        line.addWidget(Tag("vehicle", v["status"]))
        line.addStretch()
        info.addLayout(line)
        info.addWidget(label(f"{TYPE_LABEL.get(v['vtype'], v['vtype'])}, {v['model']}, {v['year']}"))
        info.addStretch()
        row.addLayout(info, 1)
        t.addLayout(row)

        btns = QHBoxLayout()
        btns.setSpacing(10)
        plan = button("Planifier une maintenance", "ghost", "wrench")
        plan.clicked.connect(lambda: self.changed(actions.add_maintenance(self, v["id"])))
        btns.addWidget(plan)
        if v["status"] == "EN_SERVICE":
            st = button("Signaler une panne", "ghost", "alert")
            st.clicked.connect(lambda: self.changed(actions.set_vehicle_status(self, v, "EN_PANNE")))
        else:
            st = button("Remettre en service", "ghost", "check")
            st.clicked.connect(lambda: self.changed(actions.set_vehicle_status(self, v, "EN_SERVICE")))
        btns.addWidget(st)
        edit = button("Modifier", "ghost", "edit")
        edit.clicked.connect(lambda: self.changed(actions.edit_vehicle(self, v)))
        btns.addWidget(edit)
        rm = button("Supprimer", "danger", "trash")
        rm.clicked.connect(lambda: actions.delete_vehicle(self, v) and self.show_list())
        btns.addWidget(rm)
        btns.addStretch()
        t.addLayout(btns)
        self.dv.addWidget(top)

        stats = Card()
        s = QHBoxLayout(stats)
        s.setContentsMargins(24, 18, 24, 18)
        s.setSpacing(20)
        nxt = next(iter(sorted(m["planned_date"] for m in self.maints if m["status"] != "TERMINEE")), None)
        for ic, title, value in (("gauge", "Kilométrage", f"{km(v['mileage'])} km"), ("cal", "Année", str(v["year"])),
                                 ("wrench", "Prochain entretien", fmt_date(nxt) if nxt else "Aucun"),
                                 ("route", "Trajets effectués", str(sum(j["status"] == "TERMINE" for j in self.trips)))):
            s.addWidget(Stat(ic, title, value), 1)
        self.dv.addWidget(stats)

        self.dv.addWidget(section_title("wrench", "Historique de maintenance"))
        mt = DataTable([("Intervention", 4), ("Date prévue", 2), ("Statut", 2), ("", 3)])
        rows = []
        for m in self.maints:
            b = []
            if m["status"] != "TERMINEE":
                done = button("Terminer", "primary", "check", compact=True)
                done.clicked.connect(lambda _=False, m=m: self.changed(actions.finish_maintenance(self, m)))
                b.append(done)
            e, d = icon_button("edit", "Modifier"), icon_button("trash", "Supprimer", "danger")
            e.clicked.connect(lambda _=False, m=m: self.changed(actions.edit_maintenance(self, m)))
            d.clicked.connect(lambda _=False, m=m: self.changed(actions.delete_maintenance(self, m)))
            rows.append([text_cell(m["kind"]), text_cell(fmt_date(m["planned_date"]), muted=True), tag_cell("maintenance", m["status"]), actions_cell(*b, e, d)])
        mt.set_rows(rows, "Aucune maintenance pour ce véhicule.")
        self.dv.addWidget(mt)

        self.dv.addWidget(section_title("route", "Trajets"))
        jt = DataTable([("Date", 2), ("Trajet", 5), ("Distance", 2), ("Statut", 2), ("", 2)])
        rows = []
        for j in self.trips:
            e, d = icon_button("edit", "Modifier"), icon_button("trash", "Supprimer", "danger")
            e.clicked.connect(lambda _=False, j=j: self.changed(actions.edit_journey(self, j)))
            d.clicked.connect(lambda _=False, j=j: self.changed(actions.delete_journey(self, j)))
            rows.append([text_cell(fmt_date(j["depart_date"]), muted=True), text_cell(f"{j['origin']}  →  {j['destination']}", weight=700),
                         text_cell(f"{km(j['distance_km'])} km"), tag_cell("journey", j["status"]), actions_cell(e, d)])
        jt.set_rows(rows, "Aucun trajet pour ce véhicule.")
        self.dv.addWidget(jt)
