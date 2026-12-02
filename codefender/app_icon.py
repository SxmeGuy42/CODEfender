"""
Ikona aplikace - štít s promptem `>_` na CRT obrazovce.

Kreslí se kódem, takže repozitář nepotřebuje binární obrázky. Stejnou
funkci používá okno aplikace i build skript, který z ní dělá .ico pro .exe.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap

# velikosti, které Windows používá (taskbar, Průzkumník, plocha, Alt+Tab)
ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)

# barvy z palety "Fosforová zelená" v ui_theme.py
_SCREEN = "#0b0f0a"
_BEZEL = "#5b5338"
_PHOSPHOR = "#33ff5b"
_SHIELD_FILL = "#0f2a15"


def render_icon_image(size: int) -> QImage:
    """Vykreslí ikonu do QImage dané velikosti (průhledné pozadí)."""
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    s = float(size)

    # obrazovka v plastovém rámečku
    border = max(1.0, s * 0.055)
    screen = QRectF(border / 2, border / 2, s - border, s - border)
    painter.setPen(QPen(QColor(_BEZEL), border))
    painter.setBrush(QColor(_SCREEN))
    painter.drawRoundedRect(screen, s * 0.22, s * 0.22)

    # štít
    cx = s / 2
    half_width = s * 0.27
    top = s * 0.17
    bottom = s * 0.85
    shield = QPainterPath()
    shield.moveTo(cx, top)
    shield.lineTo(cx + half_width, top + s * 0.07)
    shield.lineTo(cx + half_width, s * 0.47)
    shield.cubicTo(cx + half_width, s * 0.66, cx + s * 0.12, s * 0.78, cx, bottom)
    shield.cubicTo(cx - s * 0.12, s * 0.78, cx - half_width, s * 0.66, cx - half_width, s * 0.47)
    shield.lineTo(cx - half_width, top + s * 0.07)
    shield.closeSubpath()

    outline = QPen(QColor(_PHOSPHOR), max(1.2, s * 0.065))
    outline.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(outline)
    painter.setBrush(QColor(_SHIELD_FILL))
    painter.drawPath(shield)

    # prompt ">_" - u nejmenších ikon by byl jen šum, tam stačí štít
    if size >= 24:
        prompt = QPen(QColor(_PHOSPHOR), max(1.2, s * 0.06))
        prompt.setCapStyle(Qt.PenCapStyle.RoundCap)
        prompt.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(prompt)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        chevron = QPainterPath()
        chevron.moveTo(cx - s * 0.12, s * 0.37)
        chevron.lineTo(cx - s * 0.02, s * 0.46)
        chevron.lineTo(cx - s * 0.12, s * 0.55)
        painter.drawPath(chevron)
        painter.drawLine(QPointF(cx + s * 0.01, s * 0.57), QPointF(cx + s * 0.12, s * 0.57))

    painter.end()
    return image


def app_icon() -> QIcon:
    """QIcon se všemi velikostmi. Volat až po vytvoření QApplication."""
    icon = QIcon()
    for size in ICON_SIZES:
        icon.addPixmap(QPixmap.fromImage(render_icon_image(size)))
    return icon
