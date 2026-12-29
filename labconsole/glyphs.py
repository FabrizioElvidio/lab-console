# SPDX-License-Identifier: GPL-3.0-or-later
"""Original monochrome strokes rendered by Qt at the requested size."""
import re
from PySide6.QtCore import QByteArray
from PySide6.QtGui import QImage, QPainter
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtSvg import QSvgRenderer

PATHS = {
    "list": "M3 5h1m4 0h13M3 12h1m4 0h13M3 19h1m4 0h13",
    "grid": "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    "layers": "M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5",
    "search": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6",
    "close": "M6 6l12 12M6 18L18 6",
    "check": "M4 13l5 5L20 6",
    "add": "M5 12h14M12 5v14",
    "right": "M9 5l7 7-7 7",
    "down": "M5 9l7 7 7-7",
    "back": "M11 5l-7 7 7 7M5 12h15",
    "lock": "M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3",
    "exit": "M10 3H4v18h6M9 12h12m-5-5 5 5-5 5",
    "refresh": "M21 5v6h-6M3 19v-6h6M21 11a9 9 0 0 0-17-3M3 13a9 9 0 0 0 17 3",
    "system": "M2 4h20v13H2zM9 21h6m-3-4v4",
    "light": "M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1",
    "dark": "M20.7 14A9 9 0 0 1 10 3a9 9 0 1 0 10.7 11Z",
    "black": "M21 12a9 9 0 1 0-18 0 9 9 0 1 0 18 0M16 12a4 4 0 1 0-8 0 4 4 0 1 0 8 0",
    "star": "M12 2.5l3 6.2 6.8 1-4.9 4.8 1.2 6.8L12 18l-6.1 3.3 1.2-6.8-4.9-4.8 6.8-1z",
    "dots": "M5 12h.2M12 12h.2M19 12h.2",
    "info": "M21 12a9 9 0 1 0-18 0 9 9 0 1 0 18 0M12 11v5m0-9v.3",
    "folder": "M2 5h7l2 2h11v13H2zM2 10h20",
    "edit": "M4 16L17 3l4 4L8 20l-5 1zM14 6l4 4",
    "trash": "M3 6h18M6 6l1 15h10l1-15M9 6V3h6v3m-5 4v7m4-7v7",
    "power": "M12 2v9M7 5a8.6 8.6 0 1 0 10 0",
    "wheel": "M12 3l7 3 2 8-5 6H8l-5-6 2-8zM12 1v9M3 5l7 6m-9 4 9-2M7 22l4-8m6 8-4-8m10 1-9-2m7-8-7 6M14 12a2 2 0 1 0-4 0 2 2 0 1 0 4 0",
    "nodes": "M3 5l7 7-7 7h5l4-4 4 4h5l-7-7 7-7h-5l-4 4-4-4z",
    "terminal": "M2 4h20v16H2zM6 9l3 3-3 3m6 0h5",
    "git": "M6 7v10M8 5a2 2 0 1 0-4 0 2 2 0 1 0 4 0M8 19a2 2 0 1 0-4 0 2 2 0 1 0 4 0M20 5a2 2 0 1 0-4 0 2 2 0 1 0 4 0M18 7c0 11-12 2-12 10",
    "book": "M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14",
    "code": "M7 7l-5 5 5 5m10-10 5 5-5 5M14 4l-4 16",
    "shield": "M12 2q-4 3-9 3 0 13 9 17 9-4 9-17-5 0-9-3M8 12l3 3 5-6",
    "puzzle": "M3 4h6a3 3 0 0 1 6 0h5v6a3 3 0 1 0 0 6v5h-6a3 3 0 1 0-6 0H3v-6a3 3 0 1 0 0-6z",
    "pulse": "M2 12h5l3-9 4 18 3-9h5",
    "box": "M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5m-9 5v10M8 4.5l9 5",
    "chart": "M4 3v17h17M9 16v-5m5 5V6m5 10V9",
    "spark": "M10 3q1 9 8 10-7 1-8 9-1-8-8-9 7-1 8-10M19 2v6m-3-3h6",
    "cloud": "M7 19a5 5 0 1 1-1-10 7 7 0 0 1 13 2 4 4 0 1 1-1 8z",
    "server": "M3 4h18v6H3zM3 14h18v6H3zM7 7h1m-1 10h1",
    "globe": "M21 12a9 9 0 1 0-18 0 9 9 0 1 0 18 0M3 12h18M12 3q-8 9 0 18 8-9 0-18",
    "home": "M2 11l10-9 10 9M5 9v12h5v-7h4v7h5V9",
    "db": "M20 6a8 3 0 1 0-16 0 8 3 0 1 0 16 0v12a8 3 0 1 1-16 0V6M4 12a8 3 0 1 0 16 0",
}
PATHS.update(sync=PATHS["refresh"], favorite=PATHS["star"])


class Glyphs(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)

    def requestImage(self, name, size, requested):
        key, _, color = name.partition("/")
        if not re.fullmatch(r"[a-fA-F0-9]{6}", color):
            color = "008576"
        fill = "#" + color if key in ("favorite", "black") else "none"
        weight = 3.5 if key == "dots" else 1.8
        path = PATHS.get(key, PATHS["box"])
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{path}" fill="{fill}" stroke="#{color}" stroke-width="{weight}" stroke-linecap="round" stroke-linejoin="round"/></svg>'
        n = max(24, min(256, requested.width()))
        img = QImage(n, n, QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        painter = QPainter(img)
        QSvgRenderer(QByteArray(svg.encode())).render(painter)
        painter.end()
        size.setWidth(n)
        size.setHeight(n)
        return img
