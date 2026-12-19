from __future__ import annotations

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QEvent,
    QSortFilterProxyModel,
    Qt,
)

from rubrica.contacts import matches_search
from rubrica.domain import Persona, folded
from PySide6.QtWidgets import QTableView

ID_ROLE = int(Qt.ItemDataRole.UserRole)
SORT_ROLE = ID_ROLE + 1


class ContactTableModel(QAbstractTableModel):
    HEADERS = ("Nome", "Cognome", "Telefono")
    ATTRIBUTES = ("nome", "cognome", "telefono")

    def __init__(self, people: list[Persona] | None = None, parent=None) -> None:
        super().__init__(parent)
        self._people = list(people or [])

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._people)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else 3

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._people):
            return None

        person = self._people[index.row()]

        if role == ID_ROLE:
            return person.id

        value = getattr(person, self.ATTRIBUTES[index.column()])
        if role in (
            Qt.ItemDataRole.DisplayRole,
            Qt.ItemDataRole.ToolTipRole,
            Qt.ItemDataRole.AccessibleTextRole,
        ):
            return value
        if role == SORT_ROLE:
            return folded(value)
        return None

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal and 0 <= section < 3:
            return self.HEADERS[section]
        return section + 1

    def flags(self, index: QModelIndex) -> Qt.ItemFlag:
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable

    def person_at(self, row: int) -> Persona:
        return self._people[row]

    def replace_people(self, people: list[Persona]) -> None:
        self.beginResetModel()
        self._people = list(people)
        self.endResetModel()


class ContactProxyModel(QSortFilterProxyModel):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.query = ""
        self.setDynamicSortFilter(True)
        self.setSortRole(SORT_ROLE)

    def set_query(self, query: str) -> None:
        self.query = query.strip()
        self.invalidateFilter()

    def filterAcceptsRow(
        self,
        source_row: int,
        source_parent: QModelIndex,
    ) -> bool:
        model = self.sourceModel()
        if not isinstance(model, ContactTableModel):
            return False
        return matches_search(model.person_at(source_row), self.query)

class ContactTableView(QTableView):
    """Tabella con righe adattabili e deselezione sullo spazio vuoto."""

    def update_row_height(self) -> None:
        # Mantiene l'altezza minima originale, aumentando lo spazio
        # quando il font richiede righe più alte.
        height = max(42, self.fontMetrics().height() + 20)

        self.verticalHeader().setMinimumSectionSize(height)
        self.verticalHeader().setDefaultSectionSize(height)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.update_row_height()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)

        if event.type() in (
            QEvent.Type.FontChange,
            QEvent.Type.ApplicationFontChange,
            QEvent.Type.StyleChange,
        ):
            self.update_row_height()

    def mousePressEvent(self, event) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and not self.indexAt(
                event.position().toPoint()
            ).isValid()
        ):
            self.clearSelection()
            self.setCurrentIndex(QModelIndex())
            self.setFocus()
            event.accept()
            return

        super().mousePressEvent(event)