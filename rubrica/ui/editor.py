from __future__ import annotations

from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QCloseEvent, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from rubrica.contacts import (
    ContactService,
    DuplicateContactError,
)
from rubrica.domain import FIELDS, Persona, ValidationError
from rubrica.storage import StorageError
from rubrica.theme import ThemeManager
from rubrica.ui.common import (
    add_action,
    add_theme_action,
    confirm,
    message,
    plain_label,
    toolbar,
)


FIELD_LABELS = {
    "nome": "&Nome",
    "cognome": "&Cognome",
    "indirizzo": "&Indirizzo",
    "telefono": "&Telefono",
    "eta": "&Età",
    "email": "&Email",
}


class PersonEditor(QDialog):
    saved = Signal(object)

    def __init__(
        self,
        service: ContactService,
        theme: ThemeManager,
        person: Persona | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.theme = theme
        self.person_id = person.id if person else None

        self.setWindowTitle("Editor persona")
        self.setModal(True)
        self.resize(600, 650)
        self.setMinimumSize(420, 360)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        bar = toolbar(self)
        layout.addWidget(bar)

        self.save_action = add_action(
            bar,
            theme,
            "Salva",
            "save",
            "Valida e salva il contatto — Ctrl+S",
            self.save,
        )

        # La scorciatoia appartiene all'editor, non al pulsante
        # della toolbar: funziona anche quando il pulsante è nascosto.
        self.save_shortcut = QShortcut("Ctrl+S", self)
        self.save_shortcut.setContext(
            Qt.ShortcutContext.WidgetWithChildrenShortcut
        )
        self.save_shortcut.setAutoRepeat(False)
        self.save_shortcut.activated.connect(self.save)

        add_action(
            bar,
            theme,
            "Annulla",
            "cancel",
            "Chiude senza salvare, chiedendo conferma "
            "se necessario — Esc",
            self.reject,
        )
        add_theme_action(bar, theme)

        layout.addWidget(
            plain_label("Editor persona", "heading")
        )
        layout.addWidget(
            plain_label(
                "Nome, cognome e telefono sono obbligatori. "
                "Indirizzo, età ed email sono facoltativi.",
                "secondary",
            )
        )

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        layout.addWidget(scroll, 1)

        content = QWidget()
        form = QFormLayout(content)
        form.setContentsMargins(8, 8, 8, 8)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(14)
        form.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
        )
        form.setRowWrapPolicy(
            QFormLayout.RowWrapPolicy.WrapLongRows
        )

        scroll.setWidget(content)

        self.fields: dict[str, QLineEdit] = {}
        self.errors = {}

        for name in FIELDS:
            field = QLineEdit()
            field.setObjectName(f"field_{name}")
            field.setAccessibleName(
                FIELD_LABELS[name].replace("&", "")
            )
            field.setProperty("invalid", False)

            if person:
                value = getattr(person, name)
                field.setText(
                    "" if value is None else str(value)
                )

            placeholders = {
                "nome": "Inserisci il nome",
                "cognome": "Inserisci il cognome",
                "indirizzo": "Facoltativo, via e numero civico",
                "telefono": "Esempio: +39 333 123 4567",
                "eta": "Facoltativa, da 0 a 130",
                "email": "Facoltativa, nome@example.com",
            }
            field.setPlaceholderText(placeholders[name])

            error = plain_label("", "fieldError")
            error.hide()

            container = QWidget()
            field_layout = QVBoxLayout(container)
            field_layout.setContentsMargins(0, 0, 0, 0)
            field_layout.setSpacing(4)
            field_layout.addWidget(field)
            field_layout.addWidget(error)

            label = plain_label(
                FIELD_LABELS[name],
                wrap=False,
            )
            label.setBuddy(field)
            form.addRow(label, container)

            self.fields[name] = field
            self.errors[name] = error

        for first, second in zip(FIELDS, FIELDS[1:]):
            QWidget.setTabOrder(
                self.fields[first],
                self.fields[second],
            )

        self.initial_values = self.values()
        self.fields["nome"].setFocus()

    def values(self) -> dict[str, str]:
        return {
            name: field.text()
            for name, field in self.fields.items()
        }

    @property
    def dirty(self) -> bool:
        return self.values() != self.initial_values

    def clear_errors(self) -> None:
        for name, field in self.fields.items():
            field.setProperty("invalid", False)
            field.style().unpolish(field)
            field.style().polish(field)
            self.errors[name].clear()
            self.errors[name].hide()

    def show_errors(self, errors: dict[str, str]) -> None:
        for name in FIELDS:
            if name not in errors:
                continue

            field = self.fields[name]
            field.setProperty("invalid", True)
            field.style().unpolish(field)
            field.style().polish(field)

            self.errors[name].setText(
                f"Attenzione: {errors[name]}"
            )
            self.errors[name].show()

        first = next(
            name for name in FIELDS if name in errors
        )
        self.fields[first].setFocus()
        self.fields[first].selectAll()

    def save(self) -> None:
        self.clear_errors()
        values = self.values()

        try:
            try:
                person = self.service.save(
                    values,
                    self.person_id,
                )
            except DuplicateContactError:
                if not confirm(
                    self,
                    "Possibile duplicato",
                    "Esiste già un contatto con nome, cognome "
                    "e telefono equivalenti. Salvare comunque?",
                ):
                    return

                person = self.service.save(
                    values,
                    self.person_id,
                    allow_duplicate=True,
                )

        except ValidationError as exc:
            self.show_errors(exc.errors)
            return

        except (StorageError, LookupError) as exc:
            message(
                self,
                "Salvataggio non riuscito",
                f"{exc}\n\n"
                "I dati inseriti rimangono nell'editor.",
            )
            return

        self.initial_values = self.values()
        self.saved.emit(person)
        self.accept()

    def can_discard(self) -> bool:
        return not self.dirty or confirm(
            self,
            "Modifiche non salvate",
            "Scartare le modifiche non salvate?",
        )

    def reject(self) -> None:
        if self.can_discard():
            super().reject()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.can_discard():
            event.accept()
            QDialog.reject(self)
        else:
            event.ignore()