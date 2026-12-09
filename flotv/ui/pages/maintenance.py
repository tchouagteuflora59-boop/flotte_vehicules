from .. import actions
from ..widgets import actions_cell, button, fmt_date, icon_button, tag_cell, text_cell, vehicle_cell
from .base import ListPage


class MaintenancePage(ListPage):
    title, subtitle, add_label = "Maintenance", "Interventions planifiées, en cours et terminées", "Planifier une maintenance"
    search_hint = "Rechercher un véhicule ou une intervention"
    chips = [("", "Toutes"), ("PLANIFIEE", "Planifiées"), ("EN_COURS", "En cours"), ("TERMINEE", "Terminées")]
    columns = [("Véhicule", 3), ("Intervention", 3), ("Date prévue", 2), ("Statut", 2), ("", 3)]
    empty = "Aucune maintenance ne correspond à votre recherche."

    def load(self):
        self.vehicles = {v["id"]: v for v in self.ctx.api.get("/vehicles")}
        return self.ctx.api.get("/maintenance")

    def summary(self):
        open_ = sum(m["status"] != "TERMINEE" for m in self.rows)
        return f"{open_} intervention(s) à suivre sur {len(self.rows)}"

    def haystack(self, m):
        v = self.vehicles.get(m["vehicle_id"], {})
        return f"{m['plate']} {v.get('model', '')} {m['kind']}"

    def keep(self, m, chip):
        return not chip or m["status"] == chip

    def cells(self, m):
        btns = []
        if m["status"] != "TERMINEE":
            done = button("Terminer", "primary", "check", compact=True)
            done.clicked.connect(lambda _=False, m=m: self.changed(actions.finish_maintenance(self, m)))
            btns.append(done)
        edit, rm = icon_button("edit", "Modifier"), icon_button("trash", "Supprimer", "danger")
        edit.clicked.connect(lambda _=False, m=m: self.changed(actions.edit_maintenance(self, m)))
        rm.clicked.connect(lambda _=False, m=m: self.changed(actions.delete_maintenance(self, m)))
        return [vehicle_cell(self.ctx.images, self.vehicles.get(m["vehicle_id"]), m["plate"]), text_cell(m["kind"]),
                text_cell(fmt_date(m["planned_date"]), muted=True), tag_cell("maintenance", m["status"]), actions_cell(*btns, edit, rm)]

    def on_add(self):
        self.changed(actions.add_maintenance(self))
