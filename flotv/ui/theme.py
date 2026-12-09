"""Thème de l'application : toutes les couleurs viennent de DEUX valeurs, PRIMARY et PRIMARY_DARK.

Pour changer l'allure de toute l'application (menu, boutons, icônes, graphiques, illustrations, fonds, bordures),
modifiez uniquement les deux lignes ci-dessous, ou ajoutez FLOTV_PRIMARY et FLOTV_PRIMARY_DARK dans le fichier .env.
Les fonds, bordures, textes et pastilles sont calculés automatiquement à partir de ces deux couleurs.
"""
import os
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

load_dotenv()

# ======================================= COULEURS GLOBALES (à modifier ici) =======================================
PRIMARY = os.getenv("FLOTV_PRIMARY", "#6B3BE8")            # couleur principale : boutons, menu actif, icônes, graphiques
PRIMARY_DARK = os.getenv("FLOTV_PRIMARY_DARK", "#4D2BC2")  # fin des dégradés, survol, titres
# ===================================================================================================================

# États : couleurs sémantiques, volontairement indépendantes de la couleur principale
OK, WARN, DANGER = "#1FA971", "#D98A00", "#DC3C4A"
WHITE = "#FFFFFF"


def mix(a: str, b: str, t: float) -> str:
    """Mélange deux couleurs : t = part de b (0 = a, 1 = b)."""
    ca, cb = QColor(a), QColor(b)
    return QColor(*(round(x * (1 - t) + y * t) for x, y in ((ca.red(), cb.red()), (ca.green(), cb.green()), (ca.blue(), cb.blue())))).name().upper()


# Dérivées de PRIMARY / PRIMARY_DARK
BACKGROUND = mix(PRIMARY, WHITE, 0.955)     # fond des pages
TINT = mix(PRIMARY, WHITE, 0.91)            # survols, pastilles, fonds d'icônes
LINE = mix(PRIMARY, WHITE, 0.88)            # bordures fines
LINE_STRONG = mix(PRIMARY, WHITE, 0.65)     # soulignement des en-têtes de tableau
INK = mix(PRIMARY_DARK, "#000000", 0.78)    # texte
MUTED = mix(INK, WHITE, 0.38)               # texte secondaire
GRADIENT = f"qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {PRIMARY},stop:1 {PRIMARY_DARK})"
SHADOW = QColor(PRIMARY)
SHADOW.setAlpha(34)

# Pastilles d'état : (texte, fond)
TONES = {
    "ok": (mix(OK, "#000000", 0.22), mix(OK, WHITE, 0.86)),
    "mt": (mix(WARN, "#000000", 0.25), mix(WARN, WHITE, 0.86)),
    "pn": (mix(DANGER, "#000000", 0.15), mix(DANGER, WHITE, 0.88)),
    "bl": (PRIMARY_DARK, TINT),
    "gy": (MUTED, mix(MUTED, WHITE, 0.88)),
}

_TAG_QSS = "\n".join(
    f"QFrame#tag[tone=\"{k}\"] {{ background: {bg}; }}\nQFrame#tag[tone=\"{k}\"] QLabel {{ color: {fg}; }}" for k, (fg, bg) in TONES.items())

QSS = f"""
* {{ font-family: 'Aptos Display','Segoe UI','Helvetica Neue',sans-serif; font-size: 14px; color: {INK}; }}
QMainWindow, QStackedWidget, QScrollArea, QWidget#pagebody {{ background: {BACKGROUND}; border: none; }}
QDialog {{ background: white; }}
QLabel {{ background: transparent; }}
QToolTip {{ background: {INK}; color: white; border: none; padding: 5px 8px; }}

#sidebar {{ background: white; border-right: 1px solid {LINE}; }}
#logo {{ font-size: 30px; font-weight: 800; padding: 0 6px 2px 6px; }}
QFrame#rolebadge {{ background: {TINT}; border: 1px solid {LINE}; border-radius: 12px; }}
QLabel#rolename {{ color: {PRIMARY_DARK}; font-weight: 700; }}
QFrame#mebox {{ border: 1px solid {LINE}; border-radius: 12px; background: white; }}
QPushButton#nav {{ text-align: left; padding: 12px 14px; border: none; border-radius: 12px; background: transparent; font-weight: 500; }}
QPushButton#nav:hover {{ background: {TINT}; }}
QPushButton#nav:checked {{ background: {GRADIENT}; color: white; font-weight: 700; }}
QLabel#navbadge {{ background: {DANGER}; color: white; border-radius: 10px; padding: 1px 7px; font-size: 12px; font-weight: 800; }}

QPushButton#primary {{ background: {GRADIENT}; color: white; border: none; border-radius: 12px; padding: 10px 20px; font-weight: 700; }}
QPushButton#primary:hover {{ background: {PRIMARY_DARK}; }}
QPushButton#primary:disabled {{ background: {LINE}; color: {MUTED}; }}
QPushButton#ghost {{ background: white; color: {PRIMARY}; border: 1.5px solid {PRIMARY}; border-radius: 12px; padding: 9px 18px; font-weight: 600; }}
QPushButton#ghost:hover {{ background: {TINT}; }}
QPushButton#danger {{ background: white; color: {DANGER}; border: 1.5px solid {DANGER}; border-radius: 12px; padding: 9px 18px; font-weight: 600; }}
QPushButton#danger:hover {{ background: {TONES['pn'][1]}; }}
QPushButton[compact="true"] {{ padding: 6px 12px; border-radius: 10px; font-size: 13px; }}
QPushButton#iconbtn {{ background: white; border: 1.5px solid {LINE}; border-radius: 10px; padding: 6px; }}
QPushButton#iconbtn:hover {{ background: {TINT}; border-color: {PRIMARY}; }}
QPushButton#iconbtn[tone="danger"]:hover {{ background: {TONES['pn'][1]}; border-color: {DANGER}; }}
QPushButton#link {{ background: transparent; border: none; color: {PRIMARY}; font-weight: 600; padding: 4px 2px; text-align: left; }}
QPushButton#link:hover {{ color: {PRIMARY_DARK}; text-decoration: underline; }}
QPushButton#chip {{ background: white; border: 1.5px solid {LINE}; border-radius: 19px; padding: 8px 16px; }}
QPushButton#chip:hover {{ border-color: {PRIMARY}; }}
QPushButton#chip:checked {{ background: {GRADIENT}; border-color: {PRIMARY}; color: white; font-weight: 600; }}

QFrame#card {{ background: white; border: 1px solid {LINE}; border-radius: 16px; }}
QFrame#card[clickable="true"]:hover {{ border-color: {PRIMARY}; }}
QFrame#row {{ background: transparent; border: none; border-radius: 10px; }}
QFrame#row:hover {{ background: {BACKGROUND}; }}
QFrame#hline {{ background: {LINE}; border: none; }}
QFrame#hline[strong="true"] {{ background: {LINE_STRONG}; }}
QFrame#tag {{ border-radius: 11px; }}
QFrame#tag QLabel {{ font-size: 12.5px; font-weight: 600; }}
{_TAG_QSS}
QLabel#h1 {{ font-size: 28px; font-weight: 800; }}
QLabel#h2 {{ font-size: 18px; font-weight: 700; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#th {{ color: {MUTED}; font-weight: 600; font-size: 13px; }}
QLabel#kpi {{ font-size: 36px; font-weight: 800; color: {INK}; }}
QLabel#kpiicon {{ background: {TINT}; border-radius: 12px; }}
QLabel#avatar {{ background: {GRADIENT}; color: white; font-weight: 700; border-radius: 19px; }}
QLabel#error {{ color: {DANGER}; }}
QLabel#fieldlabel {{ color: {MUTED}; font-size: 13px; font-weight: 600; }}

QLineEdit, QComboBox, QDateEdit, QSpinBox {{ background: white; border: 1.5px solid {LINE}; border-radius: 10px; padding: 8px 12px; min-height: 22px; }}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus {{ border-color: {PRIMARY}; }}
QLineEdit#search {{ border-radius: 12px; padding-left: 8px; }}
QComboBox QAbstractItemView {{ background: white; border: 1px solid {LINE}; selection-background-color: {TINT}; selection-color: {INK}; outline: 0; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {LINE_STRONG}; border-radius: 4px; min-height: 36px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QStatusBar {{ background: white; border-top: 1px solid {LINE}; color: {MUTED}; }}
"""


def _arrows() -> str:
    """Flèches des listes déroulantes et compteurs, dessinées à la couleur du thème (QSS ne lit que des fichiers)."""
    from . import icons
    d = Path(tempfile.gettempdir()) / "flotv_icons"
    d.mkdir(exist_ok=True)
    urls = {}
    for name in ("chevdown", "chevup"):
        f = d / f"{name}_{PRIMARY.lstrip('#')}.png"
        icons.pixmap(name, PRIMARY, 14).save(str(f))
        urls[name] = f.as_posix()
    return f"""
QComboBox::drop-down, QDateEdit::drop-down {{ border: none; width: 30px; }}
QComboBox::down-arrow, QDateEdit::down-arrow, QSpinBox::down-arrow {{ image: url({urls['chevdown']}); width: 14px; height: 14px; }}
QSpinBox::up-arrow {{ image: url({urls['chevup']}); width: 14px; height: 14px; }}
QSpinBox::up-button, QSpinBox::down-button {{ border: none; background: transparent; width: 28px; }}
"""


def apply(app: QApplication) -> None:
    app.setStyleSheet(QSS + _arrows())
