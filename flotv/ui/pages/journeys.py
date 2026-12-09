from .. import actions
from ..widgets import actions_cell, fmt_date, icon_button, km, tag_cell, text_cell, vehicle_cell
from .base import ListPage


class JourneysPage(ListPage):
    title, subtitle, add_label = "Trajets", "Trajets effectués et planifiés", "Enregistrer un trajet"
    search_hint = "Rechercher un trajet ou un véhicule"
    chips = [("", "Tous"), ("PLANIFIE", "Planifiés"), ("EN_COURS", "En cours"), ("TERMINE", "Terminés")]
    columns = [("N°", 1), ("Date", 2), ("Trajet", 4), ("Véhicule", 3), ("Distance", 2), ("Statut", 2), ("", 2)]
    empty = "Aucun trajet ne correspond à votre recherche."

    def load(self):
        self.vehicles = {v["id"]: v for v in self.ctx.api.get("/vehicles")}
        return self.ctx.api.get("/journeys")

    def summary(self):
        done = [j for j in self.rows if j["status"] == "TERMINE"]
        return f"{len(done)} trajet(s) terminé(s), {km(sum(j['distance_km'] for j in done))} km parcourus"

    def haystack(self, j):
        return f"{j['origin']} {j['destination']} {j['plate']} {self.vehicles.get(j['vehicle_id'], {}).get('model', '')}"

    def keep(self, j, chip):
        return not chip or j["status"] == chip

    def cells(self, j):
        edit, rm = icon_button("edit", "Modifier"), icon_button("trash", "Supprimer", "danger")
        edit.clicked.connect(lambda _=False, j=j: self.changed(actions.edit_journey(self, j)))
        rm.clicked.connect(lambda _=False, j=j: self.changed(actions.delete_journey(self, j)))
        return [text_cell(f"T{j['id']:03d}", muted=True), text_cell(fmt_date(j["depart_date"]), muted=True),
                text_cell(f"{j['origin']}  →  {j['destination']}", weight=700),
                vehicle_cell(self.ctx.images, self.vehicles.get(j["vehicle_id"]), j["plate"]),
                text_cell(f"{km(j['distance_km'])} km"), tag_cell("journey", j["status"]), actions_cell(edit, rm)]

    def on_add(self):
        self.changed(actions.add_journey(self))
