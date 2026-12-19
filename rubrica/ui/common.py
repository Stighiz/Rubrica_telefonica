from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QAction, QCursor, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QLabel,
    QMenu,
    QMessageBox,
    QToolBar,
    QToolButton,
    QWidget,
    QSizePolicy,
)

from rubrica.theme import ThemeManager, color


def plain_label(
    text: str = "",
    object_name: str = "",
    wrap: bool = True,
) -> QLabel:
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(wrap)

    if object_name:
        label.setObjectName(object_name)

    return label


def message(
    parent: QWidget | None,
    title: str,
    text: str,
) -> None:
    dialog = QMessageBox(parent)
    dialog.setWindowTitle(title)
    dialog.setTextFormat(Qt.TextFormat.PlainText)
    dialog.setText(text)
    dialog.setIcon(QMessageBox.Icon.NoIcon)
    dialog.setStandardButtons(QMessageBox.StandardButton.Ok)
    dialog.button(QMessageBox.StandardButton.Ok).setText("OK")
    dialog.exec()


def confirm(
    parent: QWidget,
    title: str,
    text: str,
) -> bool:
    dialog = QMessageBox(parent)
    dialog.setWindowTitle(title)
    dialog.setTextFormat(Qt.TextFormat.PlainText)
    dialog.setText(text)
    dialog.setIcon(QMessageBox.Icon.NoIcon)
    dialog.setStandardButtons(
        QMessageBox.StandardButton.Yes
        | QMessageBox.StandardButton.No
    )
    dialog.button(QMessageBox.StandardButton.Yes).setText("Sì")
    dialog.button(QMessageBox.StandardButton.No).setText("No")
    dialog.setDefaultButton(QMessageBox.StandardButton.No)
    dialog.setEscapeButton(QMessageBox.StandardButton.No)

    return dialog.exec() == QMessageBox.StandardButton.Yes


class RubricaToolBar(QToolBar):
    """
    Toolbar con menu di estensione esplicito.

    Il pulsante nativo viene mantenuto per il ridimensionamento,
    ma clic e attivazione da tastiera aprono il nostro menu.

    I QComboBox vengono rappresentati da sottomenu, senza spostare
    i widget originali fuori dalla toolbar.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._overflow_menu: QMenu | None = None

    def configure_extension(self) -> None:
        button = self.findChild(
            QToolButton,
            "qt_toolbar_ext_button",
        )

        if button is None:
            return

        button.setAccessibleName("Menu della toolbar")
        button.setToolTip(
            "Mostra le azioni della toolbar, font e dimensione testo"
        )
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        if not button.property("rubricaMenuConfigured"):
            button.setProperty("rubricaMenuConfigured", True)
            button.installEventFilter(self)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.configure_extension()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.configure_extension()

    def add_combo_menu(
        self,
        menu: QMenu,
        combo: QComboBox,
    ) -> None:
        title = combo.accessibleName() or "Selezione"
        submenu = QMenu(title, menu)
        submenu.setEnabled(combo.isEnabled())
        menu.addMenu(submenu)

        for index in range(combo.count()):
            option = submenu.addAction(combo.itemText(index))
            option.setCheckable(True)
            option.setChecked(index == combo.currentIndex())

            # Richiama il selettore originale: applicazione del valore,
            # sincronizzazione e persistenza restano nel suo servizio.
            option.triggered.connect(
                lambda checked=False, selected=index, target=combo:
                    target.setCurrentIndex(selected)
            )

    def build_overflow_menu(self) -> QMenu:
        if self._overflow_menu is not None:
            self._overflow_menu.close()
            self._overflow_menu.deleteLater()

        menu = QMenu(self)
        menu.setObjectName("rubricaToolbarMenu")
        self._overflow_menu = menu

        # Elenchiamo tutte le azioni per offrire un menu coerente
        # anche nelle finestre di dialogo e con diversi font/scaling.
        separator_pending = False

        for action in self.actions():
            if (
                not action.isVisible()
                or action.property("rubricaOverflowIgnore")
            ):
                continue


            if action.isSeparator():
                if not menu.isEmpty():
                    separator_pending = True
                continue

            widget = self.widgetForAction(action)

            if separator_pending:
                menu.addSeparator()
                separator_pending = False

            if isinstance(widget, QComboBox):
                self.add_combo_menu(menu, widget)
            else:
                # Riutilizza l'azione reale: mantiene icona, stato,
                # scorciatoia e comportamento originale.
                menu.addAction(action)

        return menu

    def open_overflow_menu(self, button: QToolButton) -> None:
        if (
            self._overflow_menu is not None
            and self._overflow_menu.isVisible()
        ):
            return

        menu = self.build_overflow_menu()

        if menu.isEmpty():
            return

        position = button.mapToGlobal(
            QPoint(0, button.height())
        )
        menu.popup(position)

    def paint_extension(self, button: QToolButton) -> None:
        app = QApplication.instance()
        dark = bool(app.property("rubricaDark")) if app else False

        colorful = (
            app.property("rubricaTheme") == "colorful"
            if app is not None
            else False
        )

        foreground = color("white" if dark else "night")
        background = color(
            "ochre" if colorful else ("night" if dark else "white")
        )
        border = color("petrol" if dark else "slate")

        if button.isDown():
            background = color("petrol")
            foreground = color("night")
        elif button.underMouse():
            background = color("ochre")
            foreground = color("night")

        painter = QPainter(button)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(background)
        painter.setPen(
            QPen(
                foreground if button.hasFocus() else border,
                2 if button.hasFocus() else 1,
            )
        )

        bounds = QRectF(button.rect()).adjusted(1, 1, -1, -1)
        painter.drawRoundedRect(bounds, 6, 6)

        pen = QPen(foreground, 2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)

        center_x = bounds.center().x()
        center_y = bounds.center().y()
        half_width = min(
            10.0,
            max(2.0, bounds.width() / 2 - 5),
        )

        for offset in (-6, 0, 6):
            painter.drawLine(
                QPointF(
                    center_x - half_width,
                    center_y + offset,
                ),
                QPointF(
                    center_x + half_width,
                    center_y + offset,
                ),
            )

        painter.end()

    def eventFilter(self, watched, event) -> bool:
        if (
            isinstance(watched, QToolButton)
            and watched.objectName() == "qt_toolbar_ext_button"
        ):
            event_type = event.type()

            if event_type == QEvent.Type.Paint:
                self.paint_extension(watched)
                return True

            if event_type == QEvent.Type.MouseButtonPress:
                if event.button() == Qt.MouseButton.LeftButton:
                    self.open_overflow_menu(watched)
                    return True

            if event_type == QEvent.Type.MouseButtonRelease:
                if event.button() == Qt.MouseButton.LeftButton:
                    return True

            if event_type == QEvent.Type.KeyPress:
                if event.key() in (
                    Qt.Key.Key_Return,
                    Qt.Key.Key_Enter,
                    Qt.Key.Key_Space,
                    Qt.Key.Key_Down,
                ):
                    self.open_overflow_menu(watched)
                    return True

            if event_type == QEvent.Type.KeyRelease:
                if event.key() in (
                    Qt.Key.Key_Return,
                    Qt.Key.Key_Enter,
                    Qt.Key.Key_Space,
                    Qt.Key.Key_Down,
                ):
                    return True

        return super().eventFilter(watched, event)


def toolbar(parent: QWidget) -> QToolBar:
    bar = RubricaToolBar(parent)
    bar.setMovable(False)
    bar.setFloatable(False)
    bar.setToolButtonStyle(
        Qt.ToolButtonStyle.ToolButtonTextBesideIcon
    )
    bar.setIconSize(QSize(22, 22))
    return bar


def add_action(
    bar: QToolBar,
    theme: ThemeManager,
    text: str,
    icon_name: str,
    tooltip: str,
    callback: Callable,
    shortcut: str | None = None,
    context: Qt.ShortcutContext = Qt.ShortcutContext.WindowShortcut,
) -> QAction:
    action = QAction(text, bar)
    action.setToolTip(tooltip)

    if shortcut:
        action.setShortcut(shortcut)
        action.setShortcutContext(context)

    action.triggered.connect(callback)
    theme.bind_icon(action, icon_name)
    bar.addAction(action)

    button = bar.widgetForAction(action)

    if isinstance(button, QToolButton):
        button.setAccessibleName(text)
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    return action


def add_theme_action(
    bar: QToolBar,
    theme: ThemeManager,
) -> QAction:
    action = theme.theme_action(bar)
    bar.addAction(action)

    button = bar.widgetForAction(action)

    if isinstance(button, QToolButton):
        button.setAccessibleName("Cambia tema")
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    return action

def add_personalize_action(
    bar: QToolBar,
    theme: ThemeManager,
    parent: QWidget,
) -> QAction:
    """Aggiunge Personalizza a destra, come ultima azione della toolbar."""

    # Lo spazio elastico separa i comandi dalle impostazioni grafiche.
    spacer = QWidget(bar)
    spacer.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.Preferred,
    )
    spacer.setMinimumWidth(0)
    spacer_action = bar.addWidget(spacer)
    spacer_action.setProperty("rubricaOverflowIgnore", True)

    def open_personalization() -> None:
        # Import locale per evitare dipendenze circolari con common.py.
        from rubrica.ui.personalization import PersonalizationDialog

        dialog = PersonalizationDialog(theme, parent)

        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    action = add_action(
        bar,
        theme,
        "Personalizza",
        "personalize",
        "Personalizza tema, font e dimensione del testo",
        open_personalization,
    )

    button = bar.widgetForAction(action)

    if isinstance(button, QToolButton):
        button.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonIconOnly
        )
        button.setAccessibleName("Personalizza")
        button.setIconSize(QSize(28, 28))
        button.setMinimumWidth(42)

    return action




def add_profile_action(
    bar: QToolBar,
    theme: ThemeManager,
    logout_callback: Callable,
    delete_account_callback: Callable,
) -> QAction:
    """Pulsante Profilo con menu Logout ed Elimina account."""
    menu = QMenu(bar)
    menu.setObjectName("profileMenu")

    logout_action = QAction("Logout", menu)
    logout_action.setToolTip("Chiude la sessione e torna al login")
    theme.bind_icon(logout_action, "logout")
    logout_action.triggered.connect(logout_callback)
    menu.addAction(logout_action)

    menu.addSeparator()

    delete_action = QAction("Elimina account", menu)
    delete_action.setToolTip(
        "Elimina l'account e tutti i suoi contatti dopo una conferma"
    )
    theme.bind_icon(delete_action, "delete")
    delete_action.triggered.connect(delete_account_callback)
    menu.addAction(delete_action)

    def open_profile_menu() -> None:
        button = bar.widgetForAction(action)

        if button is not None and button.isVisible():
            position = button.mapToGlobal(
                QPoint(0, button.height())
            )
        else:
            # Consente l'apertura anche dal menu delle tre righe.
            position = QCursor.pos()

        menu.popup(position)

    action = add_action(
        bar,
        theme,
        "Profilo",
        "user",
        "Apri il menu profilo: logout ed eliminazione account",
        open_profile_menu,
    )

    # Conserva un riferimento esplicito al menu.
    action.profile_menu = menu

    button = bar.widgetForAction(action)

    if isinstance(button, QToolButton):
        button.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonIconOnly
        )
        button.setAccessibleName("Profilo")
        button.setIconSize(QSize(28, 28))
        button.setMinimumWidth(42)

    return action



class EmptyIllustration(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(110)
        self.setMaximumHeight(160)
        self.setAccessibleName(
            "Illustrazione di una rubrica vuota"
        )

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(
            (self.width() - 180) / 2,
            (self.height() - 110) / 2,
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color("peach"))
        painter.drawEllipse(QRectF(8, 10, 105, 85))

        painter.setBrush(color("coral"))
        painter.drawEllipse(QRectF(88, 28, 77, 72))

        painter.setBrush(color("ochre"))
        painter.setPen(QPen(color("slate"), 2))
        painter.drawRoundedRect(QRectF(55, 12, 78, 88), 8, 8)
        painter.drawLine(68, 13, 68, 99)

        painter.setBrush(color("petrol"))
        painter.drawEllipse(QRectF(89, 30, 20, 20))

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(QRectF(80, 55, 38, 35), 0, 180 * 16)
        painter.drawLine(82, 78, 116, 78)
        painter.end()