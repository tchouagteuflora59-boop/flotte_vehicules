"""Illustrations de véhicules (une par type), dessinées avec les couleurs du thème.

Affichées quand la photo d'un véhicule n'est pas (encore) disponible : un véhicule n'est jamais montré sans image."""
from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from . import theme

_cache: dict[tuple, QPixmap] = {}


def _wheel(x: float, y: float, w: float, dark: str, ring: str) -> str:
    cx, cy, k = x + w / 2, y + w / 2, w / 20
    return (f'<circle cx="{cx}" cy="{cy}" r="{9 * k}" fill="{dark}" stroke="{ring}" stroke-width="{2 * k}"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{3 * k}" fill="{ring}"/>')


def _svg(vtype: str) -> str:
    body, glass, dark = theme.PRIMARY, theme.mix(theme.PRIMARY, theme.WHITE, 0.82), theme.INK
    ring, cargo = theme.mix(theme.PRIMARY, theme.WHITE, 0.55), theme.PRIMARY_DARK
    w = lambda x, y, s: _wheel(x, y, s, dark, ring)  # noqa: E731
    shapes = {
        "camion": f'<rect x="4" y="8" width="94" height="48" rx="4" fill="{cargo}"/><rect x="4" y="52" width="148" height="6" rx="2" fill="{dark}"/>'
                  f'<path d="M102 22h26l24 20v14h-50z" fill="{body}"/><path d="M110 28h14l14 14h-28z" fill="{glass}"/>{w(18, 50, 20)}{w(46, 50, 20)}{w(120, 50, 20)}',
        "pickup": f'<path d="M6 36h64v18H6z" fill="{cargo}"/><path d="M70 54V28h26l18 14h30a6 6 0 0 1 6 6v6z" fill="{body}"/>'
                  f'<path d="M74 31h20l12 11H74z" fill="{glass}"/>{w(20, 46, 20)}{w(116, 46, 20)}',
        "jeep": f'<path d="M8 54V34a4 4 0 0 1 4-4h14l4-10h64l6 10h26a6 6 0 0 1 6 6v18z" fill="{body}"/>'
                f'<path d="M34 23h24v7H31zM62 23h28l4 7H62z" fill="{glass}"/><circle cx="6" cy="40" r="6" fill="{dark}"/>{w(22, 44, 22)}{w(104, 44, 22)}',
        "fourgon": f'<path d="M6 54V20a6 6 0 0 1 6-6h86l22 18h22a6 6 0 0 1 6 6v16z" fill="{body}"/><path d="M102 19h12l14 13h-26z" fill="{glass}"/>'
                   f'<rect x="14" y="22" width="30" height="12" rx="2" fill="{dark}" opacity=".25"/>{w(24, 46, 20)}{w(110, 46, 20)}',
        "berline": f'<path d="M6 54v-8a6 6 0 0 1 5-6l16-3 14-14h46l18 14 24 3a6 6 0 0 1 5 6v8z" fill="{body}"/>'
                   f'<path d="M44 26h20v11H33zM68 26h18l12 11H68z" fill="{glass}"/>{w(22, 44, 22)}{w(98, 44, 22)}',
    }
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 76">{shapes.get(vtype, shapes["berline"])}</svg>'


def vehicle_pixmap(vtype: str, width: int) -> QPixmap:
    """Illustration du type de véhicule, de largeur `width` pixels (double définition)."""
    key = (vtype, width)
    if key not in _cache:
        h = round(width * 76 / 160)
        pm = QPixmap(width * 2, h * 2)
        pm.setDevicePixelRatio(2)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        QSvgRenderer(QByteArray(_svg(vtype).encode())).render(p, QRectF(0, 0, width, h))
        p.end()
        _cache[key] = pm
    return _cache[key]
