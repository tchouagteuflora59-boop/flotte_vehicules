"""Pages réservées au Super Administrateur : validation des comptes et serveur."""
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout

from ...network.client import ApiError
from ..widgets import (Card, DataTable, ROLE_LABEL, Tag, actions_cell, bold, button, fmt_datetime, header, icon_label, icon_text, label,
                       person_cell, tag_cell, text_cell)
from .base import ListPage, Page


class ValidationPage(ListPage):
    title, subtitle = "Validation des comptes", "Vérifiez l'identité de la personne avant d'activer son compte"
    search_hint = "Rechercher une personne"
    chips = [("", "Tous"), ("EN_ATTENTE", "En attente"), ("VALIDE", "Validés"), ("REFUSE", "Refusés")]
    columns = [("Nom", 3), ("Identifiant", 2), ("Rôle", 2), ("Demande", 2), ("Statut", 2), ("", 3)]
    empty = "Aucun compte."

    def load(self):
        return self.ctx.api.get("/users")

    def summary(self):
        n = sum(u["status"] == "EN_ATTENTE" for u in self.rows)
        return f"{n} demande(s) en attente de validation" if n else "Aucune demande en attente"

    def haystack(self, u):
        return f"{u['full_name']} {u['username']}"

    def keep(self, u, chip):
        return not chip or u["status"] == chip

    def decide(self, u, approve: bool):
        try:
            self.ctx.api.post(f"/users/{u['id']}/decision", {"approve": approve})
        except ApiError as e:
            return self.fail(e)
        self.refresh()
        self.ctx.window.update_pending()

    def cells(self, u):
        btns = []
        if u["role"] != "SUPER_ADMIN":  # le compte du Super Administrateur ne se valide ni ne se refuse
            if u["status"] != "VALIDE":
                ok = button("Valider", "primary", "check", compact=True)
                ok.clicked.connect(lambda _=False, u=u: self.decide(u, True))
                btns.append(ok)
            if u["status"] != "REFUSE":
                no = button("Refuser", "danger", "x", compact=True)
                no.clicked.connect(lambda _=False, u=u: self.decide(u, False))
                btns.append(no)
        return [person_cell(u["full_name"]), text_cell(u["username"], muted=True), text_cell(ROLE_LABEL.get(u["role"], u["role"])),
                text_cell(fmt_datetime(u["created_at"]), muted=True), tag_cell("user", u["status"]), actions_cell(*btns)]


class ServerPage(Page):
    def __init__(self, ctx, address: str):
        super().__init__(ctx)
        self.address = address
        self.v.addLayout(header("Serveur et postes", "Le poste central héberge la base de données et sert les autres postes"))
        self.info = Card()
        row = QHBoxLayout(self.info)
        row.setContentsMargins(22, 18, 22, 18)
        row.setSpacing(16)
        row.addWidget(icon_label("server", size=30))
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(bold("Serveur local", 17))
        self.addr = label(address, "muted")
        col.addWidget(self.addr)
        row.addLayout(col, 1)
        row.addWidget(Tag("server", "UP"))
        self.v.addWidget(self.info)
        self.v.addWidget(bold("Postes enregistrés", 18))
        self.table = DataTable([("Poste", 3), ("Adresse IP", 3), ("Port", 2), ("Dernière connexion", 3)])
        self.v.addWidget(self.table)
        self.v.addStretch()

    def refresh(self):
        try:
            devices, stats = self.ctx.api.get("/devices"), self.ctx.api.get("/stats")
        except ApiError as e:
            return self.fail(e)
        self.addr.setText(f"{self.address}   ·   {stats['vehicles']} véhicule(s) en base")
        rows = []
        for d in devices:
            rows.append([icon_text("net", d["name"], muted=False), text_cell(d["host"], muted=True), text_cell(str(d["port"]), muted=True),
                         text_cell(fmt_datetime(d["last_seen"]), muted=True)])
        self.table.set_rows(rows, "Aucun poste enregistré pour le moment.")
