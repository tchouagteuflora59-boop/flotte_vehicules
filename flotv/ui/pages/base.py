from PySide6.QtWidgets import QFrame, QHBoxLayout, QMessageBox, QScrollArea, QVBoxLayout, QWidget

from ...network.client import ApiError
from ..widgets import ChipBar, DataTable, button, header, search_box


class Page(QScrollArea):
    """Page défilante. `ctx` donne accès à l'API (ctx.api), aux photos (ctx.images) et à la navigation (ctx.window)."""

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(self.horizontalScrollBarPolicy().ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("pagebody")
        self.v = QVBoxLayout(body)
        self.v.setContentsMargins(32, 28, 32, 28)
        self.v.setSpacing(18)
        self.setWidget(body)

    def fail(self, e) -> None:
        QMessageBox.warning(self, "Erreur", str(e))

    def refresh(self) -> None:  # appelée à chaque affichage de la page
        pass


class ListPage(Page):
    """Page liste : en-tête, recherche, filtres en pastilles et tableau. Les sous-classes fournissent les colonnes
    et les hooks load / cells / haystack / keep / on_add / summary."""
    title = subtitle = add_label = ""
    search_hint = "Rechercher"
    chips: list = []
    columns: list = []
    empty = "Aucun résultat"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.rows: list = []
        add = None
        if self.add_label:
            add = button(self.add_label, "primary", "plus")
            add.clicked.connect(self.on_add)
        self.head = header(self.title, self.subtitle, *([add] if add else []))
        self.v.addLayout(self.head)
        bar = QHBoxLayout()
        bar.setSpacing(14)
        self.search = search_box(self.search_hint)
        self.search.textChanged.connect(self.render)
        bar.addWidget(self.search)
        self.chipbar = None
        if self.chips:
            self.chipbar = ChipBar(self.chips)
            self.chipbar.changed.connect(self.render)
            bar.addWidget(self.chipbar, 1)
        else:
            bar.addStretch()
        self.v.addLayout(bar)
        self.table = DataTable(self.columns)
        self.v.addWidget(self.table)
        self.v.addStretch()

    # hooks
    def load(self) -> list: raise NotImplementedError
    def cells(self, row) -> list: raise NotImplementedError
    def haystack(self, row) -> str: return ""
    def keep(self, row, chip: str) -> bool: return True
    def on_add(self) -> None: pass
    def summary(self) -> str: return self.subtitle

    def refresh(self) -> None:
        try:
            self.rows = self.load()
        except ApiError as e:
            return self.fail(e)
        self.head.subtitle.setText(self.summary())
        self.render()

    def render(self, *_) -> None:
        text = self.search.text().strip().lower()
        chip = self.chipbar.key if self.chipbar else ""
        shown = [r for r in self.rows if self.keep(r, chip) and text in self.haystack(r).lower()]
        self.table.set_rows([self.cells(r) for r in shown], self.empty)

    def changed(self, ok: bool) -> None:
        if ok:
            self.refresh()
