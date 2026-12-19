from __future__ import annotations

from PySide6.QtCore import Slot
from PySide6.QtWidgets import QComboBox, QWidget

from rubrica.theme import THEME_LABELS, ThemeManager
from rubrica.ui.combobox import NoScrollComboBox


class ThemeSelector(NoScrollComboBox):
    """Selezione dei temi disponibili, con salvataggio immediato."""

    def __init__(
        self,
        theme: ThemeManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.theme = theme

        self.setAccessibleName("Tema dell'applicazione")
        self.setToolTip(
            "Scegli Chiaro, Scuro, Colorato 1, Colorato 2 o Colorato 3."
        )
        self.setMinimumContentsLength(12)
        self.setMaxVisibleItems(5)
        self.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy
            .AdjustToMinimumContentsLengthWithIcon
        )

        for theme_id, label in THEME_LABELS.items():
            self.addItem(label, theme_id)

        self.sync_selection()

        self.currentIndexChanged.connect(self.select_theme)
        self.theme.changed.connect(self.sync_selection)

    @Slot()
    def sync_selection(self) -> None:
        index = self.findData(self.theme.current)

        previous = self.blockSignals(True)
        try:
            self.setCurrentIndex(index if index >= 0 else 1)
        finally:
            self.blockSignals(previous)

    @Slot(int)
    def select_theme(self, index: int) -> None:
        if index >= 0:
            self.theme.set_theme(self.itemData(index))