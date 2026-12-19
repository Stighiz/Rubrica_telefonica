from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QWidget

from rubrica.account_paths import AccountPaths
from rubrica.auth import AccountStorageError, AuthService, UserRepository
from rubrica.contacts import ContactRepository, ContactService
from rubrica.domain import canonical_uuid
from rubrica.preferences import PreferenceRepository, PreferenceService
from rubrica.runtime import ApplicationLock, data_directory
from rubrica.storage import StorageError
from rubrica.theme import ThemeManager
from rubrica.ui.common import confirm, message
from rubrica.ui.font_selector import FontController
from rubrica.ui.login import LoginDialog
from rubrica.ui.window import MainWindow
from rubrica.account_deletion import AccountDeletionService
from rubrica.auth import AccountError


def account_contact_directory(
    base: Path,
    user_id: str,
) -> Path:
    """Trova la rubrica attraverso l'identità stabile dell'account."""
    return AccountPaths(base).directory_for_id(user_id) / "informazioni"

def contact_service_for_session(
    auth: AuthService,
    base: Path,
) -> ContactService:
    """Prepara soltanto la rubrica dell'account autenticato."""
    user = auth.session

    if user is None:
        raise AccountStorageError(
            "È necessario autenticarsi prima di aprire una rubrica."
        )

    account_directory = AccountPaths(base).prepare_for_user(
        user.id,
        user.username,
    )
    directory = account_directory / "informazioni"

    for path in (
        base / "account",
        account_directory,
        directory,
    ):
        if path.is_symlink():
            raise StorageError(
                "La directory della rubrica contiene "
                "un collegamento simbolico non consentito."
            )

    return ContactService(ContactRepository(directory))

class ApplicationController(QObject):
    def __init__(self, app: QApplication) -> None:
        super().__init__(app)
        self.app = app
        self.app.setQuitOnLastWindowClosed(False)

        self.directory = data_directory()
        self.lock = ApplicationLock(self.directory)
        self.lock.acquire()
        self.app.aboutToQuit.connect(self.lock.release)

        self.preferences = PreferenceService(
            PreferenceRepository(self.directory / "preferenze.json")
        )
        self.preferences.load()

        self.theme = ThemeManager(app, self.preferences)
        self.theme.persistence_error.connect(self.theme_save_failed)
        self.font_controller = FontController(app, self.theme)
        app._rubrica_font_controller = self.font_controller

        self.auth = AuthService(
            UserRepository(self.directory / "utenti.json")
        )

        self.account_deletion = AccountDeletionService(
            self.directory,
            self.auth,
        )

        # Non caricare contatti prima dell'autenticazione.
        self.contacts: ContactService | None = None
        self.login_window: LoginDialog | None = None
        self.main_window: MainWindow | None = None
        self._legacy_notice_shown = False

    def start(self) -> None:
        self.show_login()

        if self.preferences.warning:
            QTimer.singleShot(
                0,
                lambda: message(
                    self.login_window,
                    "Preferenze",
                    self.preferences.warning or "",
                ),
            )

    def show_login(self) -> None:
        blocked_error = None
        cleanup_warnings: list[str] = []

        try:
            self.auth.load()
        except AccountStorageError as exc:
            blocked_error = str(exc)

        if blocked_error is None:
            try:
                cleanup_warnings = self.account_deletion.recover_pending()
            except StorageError:
                cleanup_warnings = [
                    "Non è stato possibile verificare le eliminazioni "
                    "in sospeso. Nessun dato è stato cancellato da "
                    "questa verifica."
                ]

        login = LoginDialog(self.auth, self.theme, blocked_error)
        self.login_window = login
        login.authenticated.connect(self.open_contacts)
        login.rejected.connect(self.quit)
        login.show()

        if cleanup_warnings:
            message(
                login,
                "Pulizia dei dati incompleta",
                "\n\n".join(cleanup_warnings),
            )

    def open_contacts(self) -> None:
        if self.auth.session is None:
            return

        try:
            contacts = contact_service_for_session(
                self.auth,
                self.directory,
            )
            issues = contacts.load()
        except StorageError as exc:
            self.contacts = None
            self.auth.logout()
            message(
                self.login_window,
                "Rubrica personale non caricata",
                str(exc),
            )
            return

        self.contacts = contacts

        window = MainWindow(
            contacts,
            self.auth,
            self.theme,
            self.preferences,
        )
        self.main_window = window
        window.logout_requested.connect(self.logout)
        window.exit_requested.connect(self.quit)
        window.delete_account_requested.connect(
            self.delete_current_account
        )

        if self.login_window:
            self.login_window.done(QDialog.DialogCode.Accepted)
            self.login_window.deleteLater()
            self.login_window = None

        window.show()

        if issues:
            summary = "\n".join(
                f"• {issue.filename}: {issue.reason}"
                for issue in issues[:20]
            )

            if len(issues) > 20:
                summary += (
                    f"\n• Altri {len(issues) - 20} file problematici."
                )

            message(
                window,
                "Alcuni contatti non sono stati caricati",
                f"Caricati {len(contacts.people)} contatti validi.\n"
                f"File problematici: {len(issues)}.\n\n"
                f"{summary}\n\n"
                "Questi file non sono stati modificati o eliminati. "
                "Verificarli o ripristinarli a programma chiuso.",
            )

        legacy_directory = self.directory / "informazioni"

        if (
            legacy_directory.exists()
            and not self._legacy_notice_shown
        ):
            self._legacy_notice_shown = True
            message(
                window,
                "Vecchia rubrica condivisa",
                "È presente la cartella della precedente rubrica condivisa.\n\n"
                "I suoi file non sono stati caricati nella rubrica personale, "
                "spostati o cancellati.\n\n"
                "Per assegnarli a un account, copiarli manualmente nella "
                "sua cartella informazioni a programma chiuso, "
                "dopo aver effettuato un backup.",
            )

        window.statusBar().showMessage(
            f"Rubrica personale: {contacts.repository.directory}",
            12000,
        )

    def logout(self) -> None:
        window = self.main_window

        if window and not window.close_editor():
            return

        self.auth.logout()

        if window:
            # Rimuove i contatti dal modello GUI prima della distruzione.
            window.clear_session_view()
            window.close_for_logout()
            window.deleteLater()
            self.main_window = None

        self.contacts = None
        self.show_login()

    def active_window(self) -> QWidget | None:
        return (
            self.app.activeModalWidget()
            or self.main_window
            or self.login_window
        )

    def delete_current_account(self) -> None:
        window = self.main_window
        user = self.auth.session

        if window is None or user is None:
            return

        if not confirm(
            window,
            "Elimina account",
            f"Eliminare definitivamente l'account {user.username} "
            "e tutti i suoi contatti?\n\n"
            "L'account non potrà più accedere e i contatti non "
            "saranno recuperabili tramite Rubrica.\n\n",
        ):
            return

        # Se un editor è aperto, rispetta la protezione delle modifiche.
        if not window.close_editor():
            return

        try:
            result = self.account_deletion.delete_current_account()
        except (AccountError, StorageError) as exc:
            message(
                window,
                "Eliminazione account non riuscita",
                f"{exc}\n\n"
                "L'account non è stato eliminato da questa operazione "
                "e i contatti non sono stati cancellati.",
            )
            return

        if result.completed:
            message(
                window,
                "Account eliminato",
                "L'account e tutti i suoi dati nella cartella personale "
                "sono stati eliminati. Ora tornerai al login.",
            )
        else:
            message(
                window,
                "Account eliminato, pulizia incompleta",
                result.warning or (
                    "La cancellazione dei file non è stata completata."
                ),
            )

        # La sessione è già stata annullata dal servizio di autenticazione.
        # Riutilizza il normale flusso di ritorno al login.
        self.logout()

    def theme_save_failed(self, error: str) -> None:
        message(
            self.active_window(),
            "Tema non salvato nelle preferenze",
            "Il tema è stato aggiornato sullo schermo, ma non è stato "
            f"salvato per il prossimo avvio.\n\n{error}",
        )

    def quit(self) -> None:
        self.auth.logout()

        if self.login_window:
            self.login_window.clear_credentials()

        if self.main_window:
            self.main_window.clear_session_view()

        self.contacts = None
        self.app.quit()