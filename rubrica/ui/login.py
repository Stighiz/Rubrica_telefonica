from __future__ import annotations

from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QDialog,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from rubrica.auth import (
    AccountError,
    AccountStorageError,
    AuthService,
    PASSWORD_RULES,
)
from rubrica.storage import StorageError
from rubrica.theme import ThemeManager
from rubrica.ui.common import (
    add_personalize_action,
    add_action,
    add_theme_action,
    confirm,
    plain_label,
    toolbar,
)
from rubrica.ui.password import PasswordEdit
from rubrica.ui.font_selector import FontSelector
from rubrica.ui.text_size_selector import TextSizeSelector

def create_scroll_content(
    dialog: QDialog,
) -> tuple[QVBoxLayout, QVBoxLayout, QScrollArea]:
    """
    Toolbar fuori dallo scorrimento e contenuto scorrevole.

    Il contenuto conserva la propria dimensione minima: quando la
    finestra è troppo piccola, Qt mostra lo scorrimento invece di
    comprimere i campi.
    """
    outer = QVBoxLayout(dialog)
    outer.setContentsMargins(12, 12, 12, 12)
    outer.setSpacing(8)

    scroll = QScrollArea(dialog)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QScrollArea.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(
        Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    )

    content = QWidget()
    content.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.Preferred,
    )

    layout = QVBoxLayout(content)
    layout.setContentsMargins(10, 12, 10, 12)
    layout.setSpacing(16)
    layout.setSizeConstraint(
        QLayout.SizeConstraint.SetMinimumSize
    )

    scroll.setWidget(content)
    return outer, layout, scroll


def add_labeled_field(
    layout: QVBoxLayout,
    label_text: str,
    field: QLineEdit,
) -> None:
    """Etichetta sopra il campo, con spazio e altezza protetti."""
    field.setAccessibleName(label_text.replace("&", ""))
    field.setMinimumHeight(48)
    field.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.Fixed,
    )

    label = plain_label(label_text, wrap=False)
    label.setBuddy(field)
    label.setSizePolicy(
        QSizePolicy.Policy.Preferred,
        QSizePolicy.Policy.Fixed,
    )

    group = QWidget()
    group.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.Minimum,
    )

    group_layout = QVBoxLayout(group)
    group_layout.setContentsMargins(0, 0, 0, 0)
    group_layout.setSpacing(7)
    group_layout.setSizeConstraint(
        QLayout.SizeConstraint.SetMinimumSize
    )
    group_layout.addWidget(label)
    group_layout.addWidget(field)

    layout.addWidget(group)


def create_error_label(initial_text: str) -> QLabel:
    """Riserva una riga di errore anche mentre il messaggio è nascosto."""
    label = plain_label(initial_text, "warning")
    label.setMinimumHeight(42)

    policy = label.sizePolicy()
    policy.setHorizontalPolicy(QSizePolicy.Policy.Expanding)
    policy.setVerticalPolicy(QSizePolicy.Policy.Minimum)
    policy.setRetainSizeWhenHidden(True)
    label.setSizePolicy(policy)

    label.hide()
    return label


class AccountDialog(QDialog):
    def __init__(
        self,
        auth: AuthService,
        theme: ThemeManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.auth = auth
        self.created_username: str | None = None

        self.setWindowTitle("Crea account")
        self.setModal(True)
        self.resize(560, 580)
        self.setMinimumSize(420, 420)

        outer, layout, self.account_scroll = create_scroll_content(self)

        bar = toolbar(self)
        outer.addWidget(bar)
        outer.addWidget(self.account_scroll, 1)

        add_action(
            bar,
            theme,
            "Crea account",
            "user",
            "Crea un account locale con una rubrica personale",
            self.create,
        )
        add_action(
            bar,
            theme,
            "Annulla",
            "cancel",
            "Chiude senza creare un account, chiedendo conferma "
            "se ci sono modifiche — Esc",
            self.reject,
        )
        self.personalize_action = add_personalize_action(
            bar,
            theme,
            self,
        )

        layout.addWidget(
            plain_label("Crea il tuo account", "heading")
        )
        layout.addWidget(
            plain_label(
                "Ogni account ha una rubrica separata. "
                "Il nome utente distingue maiuscole e minuscole "
                "durante l'accesso.",
                "secondary",
            )
        )

        self.username = QLineEdit()
        self.username.setObjectName("accountUsername")

        self.password = PasswordEdit(theme, "Password")
        self.password.setObjectName("accountPassword")

        self.confirmation = PasswordEdit(
            theme,
            "Conferma password",
        )
        self.confirmation.setObjectName("accountConfirmation")

        add_labeled_field(
            layout,
            "&Utente",
            self.username,
        )
        add_labeled_field(
            layout,
            "&Password",
            self.password,
        )
        add_labeled_field(
            layout,
            "&Conferma password",
            self.confirmation,
        )

        self.password_rules = plain_label(
            PASSWORD_RULES,
            "secondary",
        )
        layout.addWidget(self.password_rules)


        self.error = create_error_label(
            "Attenzione: controllare i dati inseriti."
        )
        layout.addWidget(self.error)
        layout.addStretch(1)

        QWidget.setTabOrder(self.username, self.password)
        QWidget.setTabOrder(self.password, self.confirmation)

        self.username.returnPressed.connect(
            self.password.setFocus
        )
        self.password.returnPressed.connect(
            self.confirmation.setFocus
        )
        self.confirmation.returnPressed.connect(self.create)

        self.initial_values = self.values()
        self.username.setFocus()

    def values(self) -> tuple[str, str, str]:
        return (
            self.username.text(),
            self.password.text(),
            self.confirmation.text(),
        )

    @property
    def dirty(self) -> bool:
        # Mostrare o nascondere la password non rende il modulo modificato.
        return self.values() != self.initial_values

    def show_error(self, text: str) -> None:
        self.error.setText(text)
        self.error.show()
        self.account_scroll.ensureWidgetVisible(self.error)

    def can_discard(self) -> bool:
        return not self.dirty or confirm(
            self,
            "Modifiche non salvate",
            "Scartare le modifiche non salvate?",
        )

    def reject(self) -> None:
        # Copre il pulsante Annulla ed Esc.
        if self.can_discard():
            super().reject()

    def closeEvent(self, event: QCloseEvent) -> None:
        # Copre la X senza chiedere conferma due volte.
        if self.can_discard():
            event.accept()
            QDialog.reject(self)
        else:
            event.ignore()

    def create(self) -> None:
        self.error.hide()

        try:
            user = self.auth.create_user(
                self.username.text(),
                self.password.text(),
                self.confirmation.text(),
            )
        except (AccountError, StorageError) as exc:
            self.show_error(f"Attenzione: {exc}")
            return

        self.created_username = user.username
        self.accept()

    def done(self, result: int) -> None:
        self.password.clear()
        self.confirmation.clear()
        self.password.reset_visibility()
        self.confirmation.reset_visibility()
        super().done(result)


class LoginDialog(QDialog):
    authenticated = Signal()

    def __init__(
        self,
        auth: AuthService,
        theme: ThemeManager,
        blocked_error: str | None = None,
    ) -> None:
        super().__init__()
        self.auth = auth
        self.theme = theme
        self.blocked = blocked_error is not None
        self._login_in_progress = False

        self.setWindowTitle("Rubrica — Accesso")
        self.resize(560, 580)
        self.setMinimumSize(420, 420)

        outer, layout, self.login_scroll = create_scroll_content(self)

        bar = toolbar(self)
        outer.addWidget(bar)
        outer.addWidget(self.login_scroll, 1)

        self.personalize_action = add_personalize_action(
            bar,
            theme,
            self,
        )

        layout.addWidget(plain_label("Rubrica", "heading"))
        layout.addWidget(
            plain_label(
                "Accedi alla tua rubrica personale, disponibile offline.",
                "secondary",
            )
        )

        self.username = QLineEdit()
        self.username.setObjectName("loginUsername")

        self.password = PasswordEdit(theme)
        self.password.setObjectName("loginPassword")

        add_labeled_field(
            layout,
            "&Utente",
            self.username,
        )
        add_labeled_field(
            layout,
            "&Password",
            self.password,
        )

        layout.addWidget(
            plain_label(
                "Nome utente e password distinguono "
                "maiuscole e minuscole.",
                "secondary",
            )
        )

        self.login_button = QPushButton("LOGIN")
        self.login_button.setObjectName("loginButton")
        self.login_button.setAccessibleName(
            "Accedi alla tua rubrica"
        )
        self.login_button.setToolTip(
            "Accedi con le credenziali locali "
            "— Invio nel campo password"
        )
        self.login_button.setMinimumHeight(44)
        self.login_button.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )

        # Invio viene gestito esplicitamente dai campi:
        # evita una seconda attivazione attraverso il pulsante predefinito.
        self.login_button.setAutoDefault(False)
        self.login_button.setDefault(False)
        self.login_button.clicked.connect(self.login)
        layout.addWidget(self.login_button)

        self.create_button = QPushButton("Crea account")
        self.create_button.setAccessibleName(
            "Crea un nuovo account"
        )
        self.create_button.setToolTip(
            "Crea un account locale con una rubrica separata"
        )
        self.create_button.setMinimumHeight(44)
        self.create_button.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        self.create_button.setAutoDefault(False)
        self.create_button.clicked.connect(self.create_account)
        layout.addWidget(self.create_button)

        self.error = create_error_label("Login errato")
        layout.addWidget(self.error)

        self.hint = plain_label("", "secondary")
        layout.addWidget(self.hint)
        layout.addStretch(1)

        self.username.returnPressed.connect(
            self.password.setFocus
        )
        self.password.returnPressed.connect(self.login)

        QWidget.setTabOrder(self.username, self.password)
        QWidget.setTabOrder(self.password, self.login_button)
        QWidget.setTabOrder(self.login_button, self.create_button)

        if blocked_error is not None:
            self.block_access(blocked_error)
        else:
            self.update_account_state()

        self.username.setFocus()

    def update_account_state(self) -> None:
        if self.blocked:
            self.login_button.setEnabled(False)
            self.create_button.setEnabled(False)
            return

        has_accounts = self.auth.has_accounts
        self.login_button.setEnabled(has_accounts)
        self.create_button.setEnabled(True)

        self.hint.setText(
            "Non hai un account? Premi Crea account."
            if has_accounts
            else "Primo avvio: premi Crea account per iniziare."
        )

    def show_error(self, text: str) -> None:
        self.error.setText(text)
        self.error.show()
        self.login_scroll.ensureWidgetVisible(self.error)

    def block_access(self, error: str) -> None:
        self.blocked = True
        self.login_button.setEnabled(False)
        self.create_button.setEnabled(False)
        self.show_error(f"Accesso bloccato: {error}")

    def create_account(self) -> None:
        if self.blocked:
            return

        dialog = AccountDialog(
            self.auth,
            self.theme,
            self,
        )

        try:
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.update_account_state()
                self.error.hide()
                self.username.setText(
                    dialog.created_username or ""
                )
                self.password.clear()
                self.password.reset_visibility()
                self.hint.setText(
                    "Account creato. Inserisci la password "
                    "per accedere alla tua rubrica."
                )
                self.password.setFocus()
        finally:
            dialog.deleteLater()

    def login(self) -> None:
        if (
            self.blocked
            or not self.login_button.isEnabled()
            or self._login_in_progress
        ):
            return

        self._login_in_progress = True
        self.error.hide()

        try:
            try:
                valid = self.auth.login(
                    self.username.text(),
                    self.password.text(),
                )
            except AccountStorageError as exc:
                self.password.clear()
                self.password.reset_visibility()
                self.block_access(str(exc))
                return

            if not valid:
                self.password.clear()
                self.password.reset_visibility()
                self.password.setFocus()
                self.show_error("Login errato")
                return

            self.password.clear()
            self.password.reset_visibility()
            self.authenticated.emit()

        finally:
            self._login_in_progress = False

    def clear_credentials(self) -> None:
        self.username.clear()
        self.password.clear()
        self.password.reset_visibility()

    def done(self, result: int) -> None:
        self.clear_credentials()
        super().done(result)