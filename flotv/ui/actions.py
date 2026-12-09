"""Actions de gestion partagées par toutes les pages : ajouter, modifier, supprimer, terminer.

Chaque fonction ouvre le formulaire si besoin, appelle l'API et renvoie True si quelque chose a changé
(la page se rafraîchit alors). Les erreurs du serveur s'affichent dans une boîte de dialogue."""
from PySide6.QtWidgets import QMessageBox

from ..network.client import ApiError
from .dialogs import FormDialog

VTYPES = [("Camion", "camion"), ("Pick-up", "pickup"), ("Jeep 4x4", "jeep"), ("Fourgon", "fourgon"), ("Berline", "berline")]
VSTATUS = [("En service", "EN_SERVICE"), ("En maintenance", "EN_MAINTENANCE"), ("En panne", "EN_PANNE")]
MSTATUS = [("Planifiée", "PLANIFIEE"), ("En cours", "EN_COURS"), ("Terminée", "TERMINEE")]
JSTATUS = [("Planifié", "PLANIFIE"), ("En cours", "EN_COURS"), ("Terminé", "TERMINE")]


def vehicle_choices(api):
    return [(f"{v['plate']}, {v['model']}", v["id"]) for v in api.get("/vehicles")]


def vehicle_fields(store, edit: bool) -> tuple:
    base = (("plate", "Immatriculation", "text", None), ("model", "Marque et modèle", "text", None), ("vtype", "Type", "combo", VTYPES),
            ("year", "Année", "int", (1990, 2035, 2022)), ("mileage", "Kilométrage", "int", (0, 2_000_000, 0)))
    return base + ((("status", "État", "combo", VSTATUS),) if edit else ()) + (("photo", "Photo", "photo", store),)


MAINT_FIELDS = (("vehicle_id", "Véhicule", "combo", vehicle_choices), ("kind", "Intervention", "text", None), ("planned_date", "Date prévue", "date", None))
JOURNEY_FIELDS = (("vehicle_id", "Véhicule", "combo", vehicle_choices), ("origin", "Départ", "text", None), ("destination", "Arrivée", "text", None),
                  ("depart_date", "Date de départ", "date", None), ("distance_km", "Distance (km)", "int", (0, 5000, 0)))


def confirm(parent, text: str, ok_label: str = "Supprimer") -> bool:
    box = QMessageBox(QMessageBox.Question, "Confirmation", text, QMessageBox.Yes | QMessageBox.No, parent)
    box.button(QMessageBox.Yes).setText(ok_label)
    box.button(QMessageBox.No).setText("Annuler")
    box.setDefaultButton(QMessageBox.No)
    return box.exec() == QMessageBox.Yes


def _run(page, fn) -> bool:
    try:
        return bool(fn())
    except ApiError as e:
        QMessageBox.warning(page, "Erreur", str(e))
        return False


def _save_photo(api, vid: int, photo: dict) -> None:
    if photo["data"]:
        api.put_bytes(f"/vehicles/{vid}/image", photo["data"], "image/jpeg")
    elif photo["reset"]:
        api.delete(f"/vehicles/{vid}/image")


# --- véhicules -----------------------------------------------------------------------------------------------------

def add_vehicle(page) -> bool:
    def go():
        d = FormDialog("Ajouter un véhicule", vehicle_fields(page.ctx.images, False), page.ctx.api, page)
        if not d.exec():
            return False
        vals = d.values()
        photo = vals.pop("photo")
        _save_photo(page.ctx.api, page.ctx.api.post("/vehicles", vals)["id"], photo)
        return True
    return _run(page, go)


def edit_vehicle(page, v: dict) -> bool:
    def go():
        d = FormDialog("Modifier le véhicule", vehicle_fields(page.ctx.images, True), page.ctx.api, page, initial=v)
        if not d.exec():
            return False
        vals = d.values()
        photo = vals.pop("photo")
        page.ctx.api.put(f"/vehicles/{v['id']}", vals)
        _save_photo(page.ctx.api, v["id"], photo)
        return True
    return _run(page, go)


def set_vehicle_status(page, v: dict, status: str) -> bool:
    body = {k: v[k] for k in ("plate", "model", "vtype", "year", "mileage")} | {"status": status}
    return _run(page, lambda: page.ctx.api.put(f"/vehicles/{v['id']}", body) is not None)


def delete_vehicle(page, v: dict) -> bool:
    if not confirm(page, f"Supprimer le véhicule {v['plate']} ?\nCette action est définitive."):
        return False
    return _run(page, lambda: page.ctx.api.delete(f"/vehicles/{v['id']}") is not None)


# --- maintenances et trajets ---------------------------------------------------------------------------------------

def _add(page, title, endpoint, fields, initial=None) -> bool:
    def go():
        d = FormDialog(title, fields, page.ctx.api, page, initial=initial)
        if not d.exec():
            return False
        page.ctx.api.post(endpoint, d.values())
        return True
    return _run(page, go)


def _edit(page, title, endpoint, fields, row, with_status) -> bool:
    def go():
        d = FormDialog(title, fields + ((("status", "Statut", "combo", with_status),)), page.ctx.api, page, initial=row)
        if not d.exec():
            return False
        page.ctx.api.put(f"{endpoint}/{row['id']}", d.values())
        return True
    return _run(page, go)


def _delete(page, endpoint, row, what) -> bool:
    if not confirm(page, f"Supprimer {what} ?\nCette action est définitive."):
        return False
    return _run(page, lambda: page.ctx.api.delete(f"{endpoint}/{row['id']}") is not None)


def add_maintenance(page, vehicle_id: int | None = None) -> bool:
    return _add(page, "Planifier une maintenance", "/maintenance", MAINT_FIELDS, {"vehicle_id": vehicle_id} if vehicle_id else None)


def edit_maintenance(page, m: dict) -> bool:
    return _edit(page, "Modifier la maintenance", "/maintenance", MAINT_FIELDS, m, MSTATUS)


def delete_maintenance(page, m: dict) -> bool:
    return _delete(page, "/maintenance", m, "cette maintenance")


def finish_maintenance(page, m: dict) -> bool:
    return _run(page, lambda: page.ctx.api.patch(f"/maintenance/{m['id']}/done") is not None)


def add_journey(page, vehicle_id: int | None = None) -> bool:
    return _add(page, "Enregistrer un trajet", "/journeys", JOURNEY_FIELDS, {"vehicle_id": vehicle_id} if vehicle_id else None)


def edit_journey(page, j: dict) -> bool:
    return _edit(page, "Modifier le trajet", "/journeys", JOURNEY_FIELDS, j, JSTATUS)


def delete_journey(page, j: dict) -> bool:
    return _delete(page, "/journeys", j, "ce trajet")
