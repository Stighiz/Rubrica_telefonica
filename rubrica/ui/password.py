from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt, Slot
from PySide6.QtGui import (
    QAction,
    QFont,
    QFontDatabase,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QLineEdit,
    QToolButton,
    QWidget,
)

from rubrica.theme import ThemeManager


class PasswordEdit(QLineEdit):
    """Password mascherata con font di sistema; visibile con font scelto."""

    BUTTON_SIZE = 36
    ICON_SIZE = 28
    RIGHT_GAP = 6

    def __init__(
        self,
        theme: ThemeManager,
        accessible_name: str = "Password",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self._updating_font = False
        self._font_ready = False

        self.system_font = QFontDatabase.systemFont(
            QFontDatabase.SystemFont.GeneralFont
        )

        self.setAccessibleName(accessible_name)
        self.setEchoMode(QLineEdit.EchoMode.Password)
        self.setMinimumHeight(48)

        self.visibility_action = QAction("Mostra password", self)
        self.visibility_action.setCheckable(True)
        self.visibility_action.setToolTip("Mostra password")
        theme.bind_icon(self.visibility_action, "eye")

        self.visibility_button = QToolButton(self)
        self.visibility_button.setObjectName("passwordVisibility")
        self.visibility_button.setDefaultAction(self.visibility_action)
        self.visibility_button.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonIconOnly
        )
        self.visibility_button.setIconSize(
            QSize(self.ICON_SIZE, self.ICON_SIZE)
        )
        self.visibility_button.setFixedSize(
            self.BUTTON_SIZE,
            self.BUTTON_SIZE,
        )
        self.visibility_button.setFocusPolicy(
            Qt.FocusPolicy.StrongFocus
        )

        self.visibility_button.setStyleSheet(
            """
            QToolButton#passwordVisibility {
                padding: 0px;
                margin: 0px;
                min-width: 0px;
                min-height: 0px;
                border: none;
                background-color: transparent;
            }
            QToolButton#passwordVisibility:focus {
                border: 2px solid palette(text);
            }
            """
        )

        self.setTextMargins(
            0,
            0,
            self.BUTTON_SIZE + self.RIGHT_GAP * 2,
            0,
        )

        self.visibility_action.toggled.connect(
            self.set_password_visible
        )

        self._font_ready = True
        self.update_password_font()
        self.update_button_accessibility()
        self.position_button()

    def position_button(self) -> None:
        x = self.width() - self.BUTTON_SIZE - self.RIGHT_GAP
        y = (self.height() - self.BUTTON_SIZE) // 2
        self.visibility_button.move(x, y)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)

        if hasattr(self, "visibility_button"):
            self.position_button()

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)

        # Segue anche i cambiamenti del font e dello stylesheet globali.
        if (
            getattr(self, "_font_ready", False)
            and not self._updating_font
            and event.type() in (
                QEvent.Type.FontChange,
                QEvent.Type.ApplicationFontChange,
                QEvent.Type.StyleChange,
            )
        ):
            self.update_password_font()

    def update_password_font(self) -> None:
        if self._updating_font:
            return

        app = QApplication.instance()
        visible = self.echoMode() == QLineEdit.EchoMode.Normal

        if visible and app is not None:
            selected_font = QFont(app.font())
            family = (
                app.property("rubricaFontFamily")
                or selected_font.family()
            )
            selected_font.setFamily(str(family))
        else:
            selected_font = QFont(self.system_font)

        family = (
            selected_font.family()
            .replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("\r", "")
            .replace("\n", "")
        )

        local_style = (
            f'QLineEdit {{ font-family: "{family}"; }}'
        )

        self._updating_font = True

        try:
            # La famiglia locale prevale su quella globale del tema.
            # Colori, bordi e dimensioni restano gestiti dal tema.
            if self.styleSheet() != local_style:
                self.setStyleSheet(local_style)
        finally:
            self._updating_font = False

    def update_button_accessibility(self) -> None:
        text = self.visibility_action.text()
        self.visibility_button.setAccessibleName(text)
        self.visibility_button.setToolTip(text)

    @Slot(bool)
    def set_password_visible(self, visible: bool) -> None:
        self.setEchoMode(
            QLineEdit.EchoMode.Normal
            if visible
            else QLineEdit.EchoMode.Password
        )

        text = "Nascondi password" if visible else "Mostra password"
        self.visibility_action.setText(text)
        self.visibility_action.setToolTip(text)

        binding = self.visibility_action._rubrica_theme_binding
        binding.icon_name = "eye_off" if visible else "eye"
        binding.refresh()

        self.update_password_font()
        self.update_button_accessibility()

    def reset_visibility(self) -> None:
        self.visibility_action.setChecked(False)
        self.setEchoMode(QLineEdit.EchoMode.Password)
        self.update_password_font()