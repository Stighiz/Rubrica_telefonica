from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import (
    QObject,
    QPointF,
    QRectF,
    Qt,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QIcon,
    QPainter,
    QPalette,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QApplication, QProxyStyle, QStyle

from rubrica.preferences import PreferenceService
from rubrica.storage import StorageError


# Unico punto di definizione dei colori.
COLORS = {
    "coral": "#E19885",
    "peach": "#EAA56C",
    "ochre": "#E1C57B",
    "petrol": "#4F9B91",
    "slate": "#304352",
    "night": "#1C262F",
    "white": "#FFFFFF",
}

# L'ordine viene utilizzato anche nel selettore.
THEME_LABELS = {
    "light": "Chiaro",
    "dark": "Scuro",
    "colorful": "Colorato 1",
    "colorful2": "Colorato 2",
    "colorful3": "Colorato 3",
}

VALID_THEMES = set(THEME_LABELS)

# Ogni ruolo contiene un nome della palette, non un colore aggiuntivo.
# Nessuno dei tre temi colorati usa "white".
THEME_ROLES = {
    "light": {
        "background": "white",
        "surface": "white",
        "foreground": "night",
        "secondary": "slate",
        "border": "slate",
        "card": "white",
        "header_background": "slate",
        "header_foreground": "white",
        "tooltip_background": "night",
        "tooltip_foreground": "white",
        "selection": "ochre",
        "selection_foreground": "night",
        "hover": "ochre",
        "pressed": "petrol",
        "focus": "slate",
        "warning": "coral",
        "light": "white",
        "scroll_handle": "petrol",
    },
    "dark": {
        "background": "night",
        "surface": "slate",
        "foreground": "white",
        "secondary": "white",
        "border": "petrol",
        "card": "slate",
        "header_background": "slate",
        "header_foreground": "white",
        "tooltip_background": "night",
        "tooltip_foreground": "white",
        "selection": "ochre",
        "selection_foreground": "night",
        "hover": "ochre",
        "pressed": "petrol",
        "focus": "ochre",
        "warning": "coral",
        "light": "white",
        "scroll_handle": "petrol",
    },
    "colorful": {
        "background": "ochre",
        "surface": "peach",
        "foreground": "night",
        "secondary": "slate",
        "border": "slate",
        "card": "coral",
        "header_background": "petrol",
        "header_foreground": "night",
        "tooltip_background": "ochre",
        "tooltip_foreground": "night",
        "selection": "coral",
        "selection_foreground": "night",
        "hover": "coral",
        "pressed": "petrol",
        "focus": "night",
        "warning": "coral",
        "light": "ochre",
        "scroll_handle": "slate",
    },
    "colorful2": {
        "background": "coral",
        "surface": "ochre",
        "foreground": "night",
        "secondary": "night",
        "border": "slate",
        "card": "peach",
        "header_background": "slate",
        "header_foreground": "ochre",
        "tooltip_background": "slate",
        "tooltip_foreground": "ochre",
        "selection": "petrol",
        "selection_foreground": "night",
        "hover": "peach",
        "pressed": "petrol",
        "focus": "night",
        "warning": "peach",
        "light": "ochre",
        "scroll_handle": "slate",
    },
    "colorful3": {
        "background": "petrol",
        "surface": "peach",
        "foreground": "night",
        "secondary": "night",
        "border": "night",
        "card": "ochre",
        "header_background": "night",
        "header_foreground": "peach",
        "tooltip_background": "night",
        "tooltip_foreground": "peach",
        "selection": "ochre",
        "selection_foreground": "night",
        "hover": "coral",
        "pressed": "ochre",
        "focus": "night",
        "warning": "coral",
        "light": "ochre",
        "scroll_handle": "night",
    },
}


def color(name: str) -> QColor:
    return QColor(COLORS[name])


def contrast_ratio(first: str, second: str) -> float:
    """Rapporto di contrasto WCAG fra due colori della palette."""

    def luminance(name: str) -> float:
        value = color(name)
        channels = (value.redF(), value.greenF(), value.blueF())

        linear = [
            channel / 12.92
            if channel <= 0.04045
            else ((channel + 0.055) / 1.055) ** 2.4
            for channel in channels
        ]

        return (
            0.2126 * linear[0]
            + 0.7152 * linear[1]
            + 0.0722 * linear[2]
        )

    lower, higher = sorted(
        (luminance(first), luminance(second))
    )
    return (higher + 0.05) / (lower + 0.05)


def make_icon(
    name: str,
    dark: bool,
    size: int = 24,
) -> QIcon:
    """Disegna le icone locali senza immagini esterne."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 24, size / 24)

    foreground = color("white" if dark else "night")
    pen = QPen(foreground, 1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    def line(x1: float, y1: float, x2: float, y2: float) -> None:
        painter.drawLine(
            QPointF(x1, y1),
            QPointF(x2, y2),
        )

    if name == "new":
        painter.drawRoundedRect(QRectF(4, 3, 16, 18), 3, 3)
        line(8, 12, 16, 12)
        line(12, 8, 12, 16)

    elif name == "edit":
        line(5, 19, 8, 12)
        line(8, 12, 17, 3)
        line(17, 3, 21, 7)
        line(21, 7, 12, 16)
        line(12, 16, 5, 19)
        line(15, 5, 19, 9)
        line(4, 21, 20, 21)

    elif name == "delete":
        line(4, 6, 20, 6)
        line(9, 3, 15, 3)
        line(6, 6, 7, 21)
        line(7, 21, 17, 21)
        line(17, 21, 18, 6)
        line(10, 10, 10, 17)
        line(14, 10, 14, 17)

    elif name == "copy":
        painter.drawRoundedRect(QRectF(8, 7, 12, 14), 2, 2)
        line(15, 3, 4, 3)
        line(4, 3, 4, 16)

    elif name == "theme":
        painter.drawEllipse(QRectF(5, 5, 14, 14))
        painter.setBrush(foreground)
        painter.drawPie(QRectF(5, 5, 14, 14), 90 * 16, 180 * 16)

    elif name == "logout":
        line(10, 4, 4, 4)
        line(4, 4, 4, 20)
        line(4, 20, 10, 20)
        line(10, 12, 21, 12)
        line(17, 8, 21, 12)
        line(21, 12, 17, 16)

    elif name == "save":
        painter.drawRoundedRect(QRectF(4, 3, 16, 18), 2, 2)
        painter.drawRect(QRectF(8, 3, 8, 6))
        painter.drawRect(QRectF(8, 13, 8, 8))

    elif name == "cancel":
        line(6, 6, 18, 18)
        line(18, 6, 6, 18)

    elif name == "search":
        painter.drawEllipse(QRectF(3, 3, 12, 12))
        line(13, 13, 21, 21)

    elif name == "user":
        painter.drawEllipse(QRectF(8, 3, 8, 8))
        painter.drawArc(QRectF(4, 12, 16, 16), 0, 180 * 16)
        line(4, 20, 20, 20)

    elif name == "details":
        painter.drawRoundedRect(QRectF(3, 4, 18, 16), 2, 2)
        line(14, 4, 14, 20)
        line(6, 8, 11, 8)
        line(6, 12, 11, 12)
        line(6, 16, 11, 16)

    elif name in {"eye", "eye_off"}:
        painter.drawEllipse(QRectF(2, 5, 20, 14))
        painter.drawEllipse(QRectF(8, 8, 8, 8))

        if name == "eye_off":
            line(3, 3, 21, 21)

    elif name == "personalize":
        painter.drawEllipse(QRectF(2, 3, 20, 18))
        painter.setPen(Qt.PenStyle.NoPen)

        for x, y, color_name in (
            (7, 8, "coral"),
            (12, 6, "peach"),
            (17, 9, "ochre"),
            (7, 14, "petrol"),
        ):
            painter.setBrush(color(color_name))
            painter.drawEllipse(
                QRectF(x - 1.5, y - 1.5, 3, 3)
            )

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(pen)
        painter.drawEllipse(QRectF(13, 14, 5, 4))

    elif name == "menu":
        line(4, 6, 20, 6)
        line(4, 12, 20, 12)
        line(4, 18, 20, 18)

    else:
        painter.drawRoundedRect(QRectF(4, 4, 16, 16), 3, 3)

    painter.end()
    return QIcon(pixmap)


class _RubricaStyle(QProxyStyle):
    """Personalizza il pulsante di estensione della toolbar."""

    def __init__(self) -> None:
        super().__init__("Fusion")

    def pixelMetric(self, metric, option=None, widget=None):
        if metric == QStyle.PixelMetric.PM_ToolBarExtensionExtent:
            return 40

        return super().pixelMetric(metric, option, widget)

    def standardIcon(self, standard_icon, option=None, widget=None):
        if standard_icon in (
            QStyle.StandardPixmap.SP_ToolBarHorizontalExtensionButton,
            QStyle.StandardPixmap.SP_ToolBarVerticalExtensionButton,
        ):
            app = QApplication.instance()
            dark = bool(app.property("rubricaDark")) if app else False
            return make_icon("menu", dark)

        return super().standardIcon(standard_icon, option, widget)


class _ActionThemeBinding(QObject):
    """Ricevitore del tema con lo stesso ciclo di vita della QAction."""

    def __init__(
        self,
        action: QAction,
        theme: ThemeManager,
        icon_name: str,
        switch_theme: bool = False,
    ) -> None:
        super().__init__(action)
        self.theme = theme
        self.icon_name = icon_name
        self.switch_theme = switch_theme

    @Slot()
    def refresh(self) -> None:
        action = self.parent()

        if not isinstance(action, QAction):
            return

        action.setIcon(make_icon(self.icon_name, self.theme.dark))

        if self.switch_theme:
            target = "chiaro" if self.theme.dark else "scuro"
            action.setText(f"Tema {target}")
            action.setToolTip(f"Passa al tema {target}")


class ThemeManager(QObject):
    changed = Signal()
    persistence_error = Signal(str)
    text_size_changed = Signal(int)

    def __init__(
        self,
        app: QApplication,
        preferences: PreferenceService,
    ) -> None:
        super().__init__(app)
        self.app = app
        self.preferences = preferences
        self.current = preferences.value.theme
        self.text_size = preferences.value.text_size

        self._style = _RubricaStyle()
        self.app.setStyle(self._style)
        self.apply()

    @property
    def dark(self) -> bool:
        return self.current == "dark"

    def apply(self) -> None:
        if self.current not in VALID_THEMES:
            raise ValueError("Tema non valido.")

        self.app.setProperty("rubricaDark", self.dark)
        self.app.setProperty("rubricaTheme", self.current)

        names = THEME_ROLES[self.current]
        roles = {
            role: COLORS[name]
            for role, name in names.items()
        }

        background = roles["background"]
        surface = roles["surface"]
        foreground = roles["foreground"]
        secondary = roles["secondary"]
        border = roles["border"]
        card_surface = roles["card"]
        header_background = roles["header_background"]
        header_foreground = roles["header_foreground"]
        tooltip_background = roles["tooltip_background"]
        tooltip_foreground = roles["tooltip_foreground"]
        selection = roles["selection"]
        selection_foreground = roles["selection_foreground"]
        hover = roles["hover"]
        pressed = roles["pressed"]
        focus = roles["focus"]
        warning = roles["warning"]
        light_color = roles["light"]
        scroll_handle = roles["scroll_handle"]

        night = COLORS["night"]
        petrol = COLORS["petrol"]
        slate = COLORS["slate"]

        palette = QPalette()
        role_colors = {
            QPalette.ColorRole.Window: background,
            QPalette.ColorRole.WindowText: foreground,
            QPalette.ColorRole.Base: surface,
            QPalette.ColorRole.AlternateBase: background,
            QPalette.ColorRole.Text: foreground,
            QPalette.ColorRole.Button: surface,
            QPalette.ColorRole.ButtonText: foreground,
            QPalette.ColorRole.Highlight: selection,
            QPalette.ColorRole.HighlightedText: selection_foreground,
            QPalette.ColorRole.ToolTipBase: tooltip_background,
            QPalette.ColorRole.ToolTipText: tooltip_foreground,
            QPalette.ColorRole.PlaceholderText: secondary,
            QPalette.ColorRole.Light: light_color,
            QPalette.ColorRole.Midlight: petrol,
            QPalette.ColorRole.Dark: night,
            QPalette.ColorRole.Mid: slate,
            QPalette.ColorRole.Shadow: night,
            QPalette.ColorRole.BrightText: light_color,
            QPalette.ColorRole.Link: foreground,
            QPalette.ColorRole.LinkVisited: secondary,
        }

        for group in (
            QPalette.ColorGroup.Active,
            QPalette.ColorGroup.Inactive,
            QPalette.ColorGroup.Disabled,
        ):
            for role, value in role_colors.items():
                palette.setColor(group, role, QColor(value))

        self.app.setPalette(palette)

        font_family = (
            self.app.property("rubricaFontFamily")
            or self.app.font().family()
        )
        font_family = (
            str(font_family)
            .replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("\r", "")
            .replace("\n", "")
        )

        text_size = self.text_size
        subheading_size = round(text_size * 18 / 14)
        heading_size = round(text_size * 25 / 14)

        self.app.setStyleSheet(
            f"""
            QWidget {{
                color: {foreground};
                background-color: {background};
                font-family: "{font_family}";
                font-size: {text_size}px;
            }}

            QMainWindow, QDialog {{
                background-color: {background};
            }}

            QLabel {{
                background-color: transparent;
            }}

            QLabel#heading {{
                font-size: {heading_size}px;
                font-weight: 700;
            }}

            QLabel#subheading {{
                font-size: {subheading_size}px;
                font-weight: 600;
            }}

            QLabel#secondary {{
                color: {secondary};
            }}

            QLabel#warning, QLabel#fieldError {{
                background-color: {warning};
                color: {night};
                padding: 7px;
                border-radius: 5px;
            }}

            QFrame#card {{
                background-color: {card_surface};
                border: 1px solid {border};
                border-radius: 10px;
            }}

            QLabel#detailHeader {{
                background-color: {header_background};
                color: {header_foreground};
                padding: 9px;
                font-weight: 700;
                border-bottom: 1px solid {border};
            }}

            QLabel#detailKey {{
                background-color: {surface};
                color: {foreground};
                padding: 10px;
                font-weight: 600;
                border-bottom: 1px solid {border};
                border-right: 1px solid {border};
            }}

            QLabel#detailValue {{
                background-color: {background};
                color: {foreground};
                padding: 10px;
                border-bottom: 1px solid {border};
            }}

            QComboBox {{
                background-color: {surface};
                color: {foreground};
                border: 1px solid {border};
                border-radius: 6px;
                padding: 7px;
                padding-right: 32px;
                min-height: 24px;
            }}

            QComboBox::drop-down {{
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 26px;
                border: none;
                background-color: transparent;
                margin: 2px;
            }}

            QComboBox::down-arrow {{
                width: 12px;
                height: 12px;
            }}

            QComboBox:focus {{
                border: 2px solid {focus};
            }}

            QComboBox QAbstractItemView {{
                background-color: {surface};
                color: {foreground};
                selection-background-color: {selection};
                selection-color: {selection_foreground};
                border: 1px solid {border};
            }}

            QLineEdit {{
                background-color: {surface};
                border: 1px solid {border};
                border-radius: 6px;
                padding: 8px;
                min-height: 22px;
                selection-background-color: {selection};
                selection-color: {selection_foreground};
            }}

            QLineEdit:focus {{
                border: 2px solid {focus};
            }}

            QLineEdit[invalid="true"] {{
                border: 2px solid {foreground};
            }}

            QPushButton, QToolButton {{
                background-color: {surface};
                border: 1px solid {border};
                border-radius: 6px;
                padding: 7px 10px;
                min-height: 23px;
            }}

            QPushButton:hover, QToolButton:hover {{
                background-color: {hover};
                color: {night};
            }}

            QPushButton:pressed, QToolButton:pressed,
            QToolButton:checked {{
                background-color: {pressed};
                color: {night};
            }}

            QPushButton:focus, QToolButton:focus {{
                border: 2px solid {focus};
            }}

            QPushButton:disabled, QToolButton:disabled {{
                background-color: {background};
                color: {secondary};
                border: 1px dashed {border};
            }}

            QToolButton#qt_toolbar_ext_button {{
                min-width: 36px;
                max-width: 36px;
                padding: 0px;
                margin: 0px;
            }}

            QToolBar {{
                background-color: {background};
                border: none;
                border-bottom: 1px solid {border};
                spacing: 5px;
                padding: 8px;
            }}

            QToolBar::separator {{
                background-color: {border};
                width: 1px;
                margin: 5px;
            }}

            QTableView {{
                background-color: {surface};
                alternate-background-color: {background};
                border: 1px solid {border};
                border-radius: 7px;
                gridline-color: {border};
                selection-background-color: {selection};
                selection-color: {selection_foreground};
            }}

            QTableView::item {{
                padding: 7px;
                border: none;
            }}

            QTableView::item:selected {{
                background-color: {selection};
                color: {selection_foreground};
            }}

            QTableView:focus {{
                border: 2px solid {focus};
            }}

            QHeaderView::section {{
                background-color: {header_background};
                color: {header_foreground};
                border: none;
                border-right: 1px solid {border};
                padding: 10px;
                font-weight: 600;
            }}

            QStatusBar {{
                border-top: 1px solid {border};
                background-color: {background};
            }}

            QStatusBar::item {{
                border: none;
            }}

            QToolTip {{
                background-color: {tooltip_background};
                color: {tooltip_foreground};
                border: 1px solid {border};
                padding: 8px;
            }}

            QMenu {{
                background-color: {surface};
                color: {foreground};
                border: 1px solid {border};
                padding: 5px;
            }}

            QMenu::item {{
                padding: 8px 20px;
            }}

            QMenu::item:selected {{
                background-color: {selection};
                color: {selection_foreground};
            }}

            QScrollArea {{
                border: none;
                background-color: {background};
            }}

            QScrollBar:vertical {{
                background-color: {background};
                width: 14px;
            }}

            QScrollBar:horizontal {{
                background-color: {background};
                height: 14px;
            }}

            QScrollBar::handle {{
                background-color: {scroll_handle};
                border-radius: 5px;
                min-height: 25px;
                min-width: 25px;
            }}

            QScrollBar::add-line, QScrollBar::sub-line {{
                width: 0px;
                height: 0px;
            }}

            QScrollBar::add-page, QScrollBar::sub-page {{
                background-color: {background};
            }}

            QSplitter::handle {{
                background-color: {border};
            }}
            """
        )

    def set_theme(self, theme_name: str) -> None:
        if theme_name not in VALID_THEMES:
            raise ValueError("Tema non valido.")

        if theme_name == self.current:
            return

        self.current = theme_name
        self.apply()
        self.changed.emit()

        try:
            self.preferences.save(
                replace(
                    self.preferences.value,
                    theme=self.current,
                    text_size=self.text_size,
                )
            )
        except StorageError as exc:
            self.persistence_error.emit(str(exc))

    @Slot()
    def toggle(self) -> None:
        # Compatibilità con i pulsanti Chiaro/Scuro ancora presenti.
        self.set_theme("light" if self.dark else "dark")

    def bind_icon(self, action: QAction, name: str) -> None:
        binding = _ActionThemeBinding(
            action=action,
            theme=self,
            icon_name=name,
        )
        action._rubrica_theme_binding = binding

        self.changed.connect(binding.refresh)
        binding.refresh()

    def theme_action(self, parent: QObject) -> QAction:
        action = QAction(parent)
        action.triggered.connect(self.toggle)

        binding = _ActionThemeBinding(
            action=action,
            theme=self,
            icon_name="theme",
            switch_theme=True,
        )
        action._rubrica_theme_binding = binding

        self.changed.connect(binding.refresh)
        binding.refresh()
        return action