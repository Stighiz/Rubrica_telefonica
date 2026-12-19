from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Slot
from PySide6.QtWidgets import QApplication, QComboBox, QWidget

from rubrica.storage import StorageError
from rubrica.theme import ThemeManager
from rubrica.ui.common import message
from rubrica.ui.combobox import NoScrollComboBox

class TextSizeSelector(NoScrollComboBox):
    """Dimensione del testo con valori limitati e preferenza persistente."""

    SIZES = (12, 14, 16, 18)

    def __init__(
        self,
        theme: ThemeManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.theme = theme

        self.setAccessibleName("Dimensione del testo")
        self.setToolTip(
            "Dimensione del testo in pixel logici. "
            "La scelta viene salvata per il prossimo avvio."
        )
        self.setMinimumContentsLength(10)
        self.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy
            .AdjustToMinimumContentsLengthWithIcon
        )

        for size in self.SIZES:
            self.addItem(f"Testo: {size} px", size)

        self.sync_selection(theme.text_size)

        self.currentIndexChanged.connect(self.select_size)
        theme.text_size_changed.connect(self.sync_selection)

    @Slot(int)
    def sync_selection(self, size: int) -> None:
        index = self.findData(size)

        previous = self.blockSignals(True)
        try:
            self.setCurrentIndex(index if index >= 0 else 1)
        finally:
            self.blockSignals(previous)

    @Slot(int)
    def select_size(self, index: int) -> None:
        if index < 0:
            return

        size = self.itemData(index)

        if size not in self.SIZES or size == self.theme.text_size:
            return

        self.theme.text_size = size
        self.theme.apply()

        # Sincronizza i selettori delle altre finestre.
        self.theme.text_size_changed.emit(size)

        # Aggiorna anche gli altri componenti collegati al tema.
        self.theme.changed.emit()

        try:
            self.theme.preferences.save(
                replace(
                    self.theme.preferences.value,
                    text_size=size,
                )
            )
        except StorageError as exc:
            app = QApplication.instance()
            parent = (
                app.activeModalWidget() or app.activeWindow()
                if app is not None
                else self
            )

            message(
                parent,
                "Dimensione del testo non salvata",
                "La dimensione è stata applicata sullo schermo, "
                "ma non è stata salvata per il prossimo avvio.\n\n"
                f"{exc}",
            )