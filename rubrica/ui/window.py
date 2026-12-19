from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtGui import QAction, QCloseEvent, QResizeEvent, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFrame,
    QGridLayout,
    QHeaderView,
    QHBoxLayout,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from rubrica.auth import AuthService
from rubrica.contacts import ContactService
from rubrica.domain import Persona
from rubrica.preferences import PreferenceService
from rubrica.storage import StorageError
from rubrica.theme import ThemeManager
from rubrica.ui.common import (
    EmptyIllustration,
    add_personalize_action,
    add_action,
    add_profile_action,
    add_theme_action,
    confirm,
    message,
    plain_label,
    toolbar,
)
from rubrica.ui.editor import PersonEditor
from rubrica.ui.table import (
    ContactProxyModel,
    ContactTableModel,
    ContactTableView,
    ID_ROLE,
)

class MainWindow(QMainWindow):
    logout_requested = Signal()
    exit_requested = Signal()
    delete_account_requested = Signal()

    def __init__(
        self,
        service: ContactService,
        auth: AuthService,
        theme: ThemeManager,
        preferences: PreferenceService,
    ) -> None:
        super().__init__()

        if auth.session is None:
            raise ValueError(
                "La finestra principale richiede una sessione autenticata."
            )

        self.service = service
        self.auth = auth
        self.theme = theme
        self.preferences = preferences
        self.editor: PersonEditor | None = None
        self._session_closing = False

        self.setWindowTitle("Rubrica")
        self.setMinimumSize(640, 480)
        self.resize(1080, 720)

        bar = toolbar(self)
        self.addToolBar(bar)
        

        self.new_action = add_action(
            bar,
            theme,
            "Nuovo",
            "new",
            "Crea un nuovo contatto - Ctrl+N",
            self.new_person,
            "Ctrl+N",
        )
        self.edit_action = add_action(
            bar,
            theme,
            "Modifica",
            "edit",
            "Modifica il contatto selezionato - Ctrl+E",
            self.edit_person,
            "Ctrl+E",
        )
        self.delete_action = add_action(
            bar,
            theme,
            "Elimina",
            "delete",
            "Elimina il contatto selezionato dopo una conferma "
            "- Canc nella tabella",
            self.delete_person,
        )
        self.copy_action = add_action(
            bar,
            theme,
            "Copia telefono",
            "copy",
            "Copia negli appunti il telefono del contatto selezionato",
            self.copy_phone,
        )

        bar.addSeparator()

        

        self.details_action = add_action(
            bar,
            theme,
            "Dettagli",
            "details",
            "Mostra o nasconde il pannello del contatto selezionato",
            self.toggle_details,
        )
        self.details_action.setCheckable(True)
        self.details_action.setChecked(
            preferences.value.details_visible
        )
    
        # Personalizza aggiunge già lo spazio elastico:
        # questi due pulsanti restano raggruppati a destra.
        self.personalize_action = add_personalize_action(
            bar,
            theme,
            self,
        )

        self.profile_action = add_profile_action(
            bar,
            theme,
            self.logout,
            self.request_account_deletion,
        )

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(12)

        heading_row = QHBoxLayout()
        heading_row.addWidget(
            plain_label("La tua rubrica", "heading")
        )
        heading_row.addStretch()

        self.user_label = plain_label(
            f"Utente: {auth.session.username}",
            "secondary",
        )
        heading_row.addWidget(self.user_label)
        layout.addLayout(heading_row)

        search_row = QHBoxLayout()

        self.search = QLineEdit()
        self.search.setAccessibleName("Ricerca contatti")
        self.search.setPlaceholderText(
            "Cerca nome, cognome o telefono - Ctrl+F"
        )
        self.search.setToolTip(
            "Ricerca immediata, senza distinzione di maiuscole "
            "e accenti - Ctrl+F"
        )
        search_row.addWidget(self.search, 1)

        self.clear_search = QPushButton("Svuota")
        self.clear_search.setAccessibleName("Svuota ricerca")
        self.clear_search.setToolTip(
            "Rimuove il filtro e mostra tutti i tuoi contatti"
        )
        self.clear_search.clicked.connect(self.search.clear)
        search_row.addWidget(self.clear_search)

        layout.addLayout(search_row)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        layout.addWidget(self.splitter, 1)

        self.model = ContactTableModel(service.people, self)
        self.proxy = ContactProxyModel(self)
        self.proxy.setSourceModel(self.model)

        self.table = ContactTableView()
        self.table.setAccessibleName(
            "Tabella contatti: nome, cognome e telefono"
        )
        self.table.setModel(self.proxy)
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(
            1,
            Qt.SortOrder.AscendingOrder,
        )
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)

        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(42)

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.table.horizontalHeader().setMinimumSectionSize(90)

        self.stack = QStackedWidget()
        self.stack.addWidget(self.table)

        empty = QWidget()
        empty_layout = QVBoxLayout(empty)
        empty_layout.setContentsMargins(20, 15, 20, 15)
        empty_layout.addStretch()
        empty_layout.addWidget(EmptyIllustration())

        self.empty_title = plain_label("", "subheading")
        self.empty_title.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        empty_layout.addWidget(self.empty_title)

        self.empty_text = plain_label("", "secondary")
        self.empty_text.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        empty_layout.addWidget(self.empty_text)

        self.empty_create = QPushButton("Crea il primo contatto")
        self.empty_create.setToolTip(
            "Apre l'editor per un nuovo contatto - Ctrl+N"
        )
        self.empty_create.clicked.connect(self.new_person)
        empty_layout.addWidget(
            self.empty_create,
            alignment=Qt.AlignmentFlag.AlignCenter,
        )
        empty_layout.addStretch()

        self.stack.addWidget(empty)
        self.splitter.addWidget(self.stack)

        self.details_scroll = QScrollArea()
        self.details_scroll.setWidgetResizable(True)
        self.details_scroll.setMinimumWidth(220)

        card = QFrame()
        card.setObjectName("card")

        detail_layout = QVBoxLayout(card)
        detail_layout.setContentsMargins(16, 16, 16, 16)
        detail_layout.setSpacing(14)
        detail_layout.addWidget(
            plain_label("Dettaglio contatto", "subheading")
        )

        self.detail_hint = plain_label(
            "Seleziona una persona nella tabella "
            "per vedere tutti i dati.",
            "secondary",
        )
        detail_layout.addWidget(self.detail_hint)

        self.detail_fields = {}

        detail_grid = QGridLayout()
        detail_grid.setContentsMargins(0, 0, 0, 0)
        detail_grid.setHorizontalSpacing(0)
        detail_grid.setVerticalSpacing(0)
        detail_grid.setColumnStretch(0, 1)
        detail_grid.setColumnStretch(1, 2)
        detail_layout.addLayout(detail_grid)

        detail_grid.addWidget(
            plain_label("Campo", "detailHeader"),
            0,
            0,
        )
        detail_grid.addWidget(
            plain_label("Valore", "detailHeader"),
            0,
            1,
        )

        for row, (field, label_text) in enumerate(
            (
                ("nome", "Nome"),
                ("cognome", "Cognome"),
                ("indirizzo", "Indirizzo"),
                ("telefono", "Telefono"),
                ("eta", "Età"),
                ("email", "Email"),
            ),
            start=1,
        ):
            name_label = plain_label(label_text, "detailKey")
            name_label.setAlignment(
                Qt.AlignmentFlag.AlignLeft
                | Qt.AlignmentFlag.AlignTop
            )

            value_label = plain_label("-", "detailValue")
            value_label.setAlignment(
                Qt.AlignmentFlag.AlignLeft
                | Qt.AlignmentFlag.AlignTop
            )
            value_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
                | Qt.TextInteractionFlag.TextSelectableByKeyboard
            )
            value_label.setAccessibleName(
                f"Valore: {label_text}"
            )

            self.detail_fields[field] = value_label
            detail_grid.addWidget(name_label, row, 0)
            detail_grid.addWidget(value_label, row, 1)

        detail_copy = QPushButton("Copia telefono")
        detail_copy.setToolTip(
            "Copia il numero del contatto selezionato "
            "senza modificarlo"
        )
        detail_copy.clicked.connect(self.copy_phone)
        detail_layout.addWidget(detail_copy)
        detail_layout.addStretch()

        self.details_scroll.setWidget(card)
        self.splitter.addWidget(self.details_scroll)
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 1)
        self.details_scroll.setVisible(
            preferences.value.details_visible
        )

        self.counter = plain_label("", wrap=False)
        self.statusBar().addPermanentWidget(self.counter)

        self.search.textChanged.connect(self.filter_changed)
        self.table.selectionModel().selectionChanged.connect(
            self.update_detail
        )
        self.table.doubleClicked.connect(
            lambda index: self.edit_person()
        )

        # Canc è attivo solo nella tabella e nei suoi componenti interni,
        # come il viewport. Non è attivo nella ricerca o negli editor.
        self.table_delete_shortcut = QShortcut(
            "Delete",
            self.table,
        )
        self.table_delete_shortcut.setContext(
            Qt.ShortcutContext.WidgetWithChildrenShortcut
        )
        self.table_delete_shortcut.setAutoRepeat(False)
        self.table_delete_shortcut.activated.connect(
            self.delete_person
        )

        search_shortcut = QAction(self)
        search_shortcut.setShortcut("Ctrl+F")
        search_shortcut.triggered.connect(self.focus_search)
        self.addAction(search_shortcut)

        QWidget.setTabOrder(self.search, self.clear_search)
        QWidget.setTabOrder(self.clear_search, self.table)

        self.restore_geometry()
        self.update_responsive_layout()
        self.update_view()
        self.table.setFocus()

    def selected_id(self) -> str | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        return rows[0].data(ID_ROLE)

    def selected_person(self, operation: str) -> Persona | None:
        person_id = self.selected_id()

        if person_id is None:
            message(
                self,
                "Seleziona una persona",
                f"Per {operation} è necessario prima "
                "selezionare una persona.",
            )
            return None

        try:
            return self.service.get(person_id)
        except LookupError as exc:
            message(
                self,
                "Contatto non disponibile",
                str(exc),
            )
            return None
        

    def request_account_deletion(self) -> None:
        if self.auth.session is None:
            return

        self.delete_account_requested.emit()
        
    def focus_search(self) -> None:
        self.search.setFocus()
        self.search.selectAll()

    def filter_changed(self, query: str) -> None:
        self.proxy.set_query(query)
        self.update_view()

    def update_view(self) -> None:
        total = self.model.rowCount()
        results = self.proxy.rowCount()
        searching = bool(self.search.text().strip())

        self.counter.setText(
            f"Risultati: {results} / {total}"
            if searching
            else f"Contatti: {total}"
        )
        self.clear_search.setEnabled(bool(self.search.text()))

        if results:
            self.stack.setCurrentIndex(0)
        else:
            self.stack.setCurrentIndex(1)

            if total == 0:
                self.empty_title.setText(
                    "La tua rubrica è ancora vuota"
                )
                self.empty_text.setText(
                    "Crea il primo contatto: verrà salvato "
                    "nella rubrica di questo account."
                )
                self.empty_create.show()
            else:
                self.empty_title.setText("Nessun risultato")
                self.empty_text.setText(
                    "Prova un altro nome o telefono, "
                    "oppure svuota la ricerca."
                )
                self.empty_create.hide()

        self.update_detail()

    def update_detail(self, *args) -> None:
        person_id = self.selected_id()
        person = None

        if person_id:
            try:
                person = self.service.get(person_id)
            except LookupError:
                pass

        self.detail_hint.setVisible(person is None)

        for field, label in self.detail_fields.items():
            value = getattr(person, field) if person else None

            label.setText(
                "-"
                if value is None or value == ""
                else str(value)
            )

    def select_id(self, person_id: str) -> bool:
        for row in range(self.proxy.rowCount()):
            index = self.proxy.index(row, 0)

            if index.data(ID_ROLE) == person_id:
                self.table.selectRow(row)
                self.table.scrollTo(index)
                return True

        self.table.clearSelection()
        self.update_detail()
        return False

    def refresh(self, person_id: str | None = None) -> bool:
        self.model.replace_people(self.service.people)
        visible = (
            self.select_id(person_id)
            if person_id is not None
            else False
        )
        self.update_view()
        return visible

    def new_person(self) -> None:
        self.open_editor(None)

    def edit_person(self) -> None:
        person = self.selected_person("modificare")
        if person:
            self.open_editor(person)

    def open_editor(self, person: Persona | None) -> None:
        if self.editor is not None:
            self.editor.raise_()
            self.editor.activateWindow()
            return

        editor = PersonEditor(
            self.service,
            self.theme,
            person,
            self,
        )
        self.editor = editor
        editor.saved.connect(self.person_saved)

        try:
            editor.exec()
        finally:
            self.editor = None
            editor.deleteLater()

    def person_saved(self, person: Persona) -> None:
        visible = self.refresh(person.id)

        text = (
            "Contatto salvato nella tua rubrica."
            if visible
            else "Contatto salvato, ma non è visibile perché "
                 "non corrisponde alla ricerca attuale."
        )
        self.statusBar().showMessage(text, 9000)

    def delete_person(self) -> None:
        person = self.selected_person("eliminare")
        if not person:
            return

        if not confirm(
            self,
            "Conferma eliminazione",
            f"Eliminare la persona {person.nome} {person.cognome}?",
        ):
            return

        try:
            self.service.delete(person.id)
        except (StorageError, LookupError) as exc:
            message(
                self,
                "Eliminazione non riuscita",
                str(exc),
            )
            return

        self.refresh()
        self.statusBar().showMessage(
            "Contatto eliminato.",
            5000,
        )

    def copy_phone(self) -> None:
        person = self.selected_person("copiare il telefono")

        if person:
            QApplication.clipboard().setText(person.telefono)
            self.statusBar().showMessage(
                "Telefono copiato negli appunti.",
                5000,
            )

    def toggle_details(self) -> None:
        self.details_scroll.setVisible(
            self.details_action.isChecked()
        )
        self.save_preferences()

    def close_editor(self) -> bool:
        if self.editor is None or not self.editor.isVisible():
            return True

        self.editor.reject()
        return not self.editor.isVisible()

    def logout(self) -> None:
        if not self.close_editor():
            return

        self.save_preferences()
        self.logout_requested.emit()

    def clear_session_view(self) -> None:
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)

        self.proxy.set_query("")
        self.model.replace_people([])
        self.table.clearSelection()
        self.user_label.clear()

        for label in self.detail_fields.values():
            label.setText("-")

        self.detail_hint.show()
        self.counter.setText("Contatti: 0")
        self.statusBar().clearMessage()

    def close_for_logout(self) -> None:
        self._session_closing = True
        self.close()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._session_closing:
            event.accept()
            return

        if not self.close_editor():
            event.ignore()
            return

        self.save_preferences()
        event.accept()
        self.exit_requested.emit()

    def save_preferences(self) -> None:
        geometry = self.geometry()

        preferences = replace(
            self.preferences.value,
            theme=self.theme.current,
            text_size=self.theme.text_size,
            geometry={
                "x": geometry.x(),
                "y": geometry.y(),
                "width": geometry.width(),
                "height": geometry.height(),
            },
            details_visible=self.details_action.isChecked(),
        )

        try:
            self.preferences.save(preferences)
        except StorageError as exc:
            message(
                self,
                "Preferenze non salvate",
                str(exc),
            )

    def restore_geometry(self) -> None:
        saved = self.preferences.value.geometry
        if not saved:
            return

        desired = QRect(
            saved["x"],
            saved["y"],
            saved["width"],
            saved["height"],
        )
        screens = QApplication.screens()
        if not screens:
            return

        def intersection_area(screen) -> int:
            intersection = (
                screen.availableGeometry().intersected(desired)
            )
            return (
                max(0, intersection.width())
                * max(0, intersection.height())
            )

        screen = max(screens, key=intersection_area)
        available = screen.availableGeometry()

        width = max(
            self.minimumWidth(),
            min(saved["width"], available.width()),
        )
        height = max(
            self.minimumHeight(),
            min(saved["height"], available.height()),
        )

        x = min(
            max(saved["x"], available.left()),
            max(
                available.left(),
                available.right() - width + 1,
            ),
        )
        y = min(
            max(saved["y"], available.top()),
            max(
                available.top(),
                available.bottom() - height + 1,
            ),
        )

        self.setGeometry(x, y, width, height)

    def update_responsive_layout(self) -> None:
        orientation = (
            Qt.Orientation.Horizontal
            if self.width() >= 900
            else Qt.Orientation.Vertical
        )

        if self.splitter.orientation() != orientation:
            self.splitter.setOrientation(orientation)

            if orientation == Qt.Orientation.Vertical:
                self.splitter.setSizes([350, 190])
            else:
                self.splitter.setSizes([650, 300])

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)

        if hasattr(self, "splitter"):
            self.update_responsive_layout()