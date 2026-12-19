from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QObject, QSize, Qt, Signal, Slot
from PySide6.QtGui import QFont, QFontDatabase, QFontMetrics
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QStyledItemDelegate,
    QWidget,
)

from rubrica.storage import StorageError
from rubrica.theme import ThemeManager
from rubrica.ui.combobox import NoScrollComboBox


class FontController(QObject):
    """Gestisce i font disponibili sul computer e la scelta persistente."""

    changed = Signal()

    def __init__(
        self,
        app: QApplication,
        theme: ThemeManager,
    ) -> None:
        super().__init__(app)
        self.app = app
        self.theme = theme

        # Conserva il font iniziale come opzione "Font standard".
        self.standard_font = QFont(app.font())

        # Non carica font da file: usa quelli disponibili sul sistema.
        self.families = sorted(
            (
                family
                for family in set(QFontDatabase.families())
                if QFontDatabase.isSmoothlyScalable(family)
                and not any(
                    word in family.casefold()
                    for word in (
                        "barcode",
                        "bar code",
                        "code 39",
                        "code39",
                        "code 128",
                        "code128",
                        "wingdings",
                        "webdings",
                        "symbol",
                        "dingbat",
                    )
                )
            ),
            key=str.casefold,
        )
        # Usa Cascadia Code come font standard, se disponibile.
        # Altrimenti mantiene il font iniziale del sistema.
        cascadia = next(
            (
                family
                for family in self.families
                if family.casefold() == "cascadia code"
            ),
            None,
        )

        if cascadia is not None:
            self.standard_font.setFamily(cascadia)
            
        self.selected_family: str | None = None

        saved_family = theme.preferences.value.font_family

        if saved_family in self.families:
            self.selected_family = saved_family

        # Se il font salvato non esiste su questo computer,
        # usa lo standard senza bloccare l'avvio.
        self.apply()

    def apply(self) -> None:
        selected_font = QFont(self.standard_font)

        if self.selected_family is not None:
            selected_font.setFamily(self.selected_family)

        self.app.setProperty(
            "rubricaFontFamily",
            selected_font.family(),
        )
        self.app.setFont(selected_font)

        # Aggiorna anche il font definito nello stylesheet globale.
        self.theme.apply()

    def select(self, family: str | None) -> None:
        if family is not None and family not in self.families:
            raise ValueError("Font non disponibile sul computer.")

        if family == self.selected_family:
            return

        self.selected_family = family
        self.apply()
        self.changed.emit()

        try:
            self.theme.preferences.save(
                replace(
                    self.theme.preferences.value,
                    font_family=family,
                    theme=self.theme.current,
                    text_size=self.theme.text_size,
                )
            )
        except StorageError as exc:
            from rubrica.ui.common import message

            message(
                self.app.activeModalWidget() or self.app.activeWindow(),
                "Font non salvato",
                "Il font è stato applicato sullo schermo, "
                "ma non è stato salvato per il prossimo avvio.\n\n"
                f"{exc}",
            )


class FontPreviewDelegate(QStyledItemDelegate):
    """Mostra ogni voce della lista con il proprio font."""

    def __init__(
        self,
        controller: FontController,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.controller = controller

    def initStyleOption(self, option, index) -> None:
        super().initStyleOption(option, index)

        family = index.data(Qt.ItemDataRole.UserRole)
        preview_font = QFont(self.controller.standard_font)

        if family is not None:
            preview_font.setFamily(family)

        preview_font.setPixelSize(
            self.controller.theme.text_size
        )

        option.font = preview_font
        option.fontMetrics = QFontMetrics(preview_font)

    def sizeHint(self, option, index) -> QSize:
        self.initStyleOption(option, index)

        metrics = option.fontMetrics

        return QSize(
            min(420, metrics.horizontalAdvance(option.text) + 32),
            min(48, max(36, metrics.height() + 14)),
        )


class FontSelector(NoScrollComboBox):
    """Selettore dei font installati, con anteprime e scelta persistente."""

    def __init__(
        self,
        theme: ThemeManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        app = QApplication.instance()

        if app is None:
            raise RuntimeError(
                "Creare QApplication prima del selettore font."
            )

        # application.py crea normalmente il controller all'avvio.
        # Questo ramo consente anche l'uso isolato del componente.
        if not hasattr(app, "_rubrica_font_controller"):
            app._rubrica_font_controller = FontController(
                app,
                theme,
            )

        self.controller: FontController = (
            app._rubrica_font_controller
        )

        self.setAccessibleName("Font dell'applicazione")
        self.setToolTip(
            "Scegli uno dei font installati sul computer. "
            "La scelta viene salvata per il prossimo avvio."
        )

        self.setEditable(False)
        self.setMinimumContentsLength(12)
        self.setMinimumWidth(150)
        self.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy
            .AdjustToMinimumContentsLengthWithIcon
        )
        self.setMaxVisibleItems(14)

        self.addItem("Font standard", None)

        for family in self.controller.families:
            self.addItem(family, family)

        self.preview_delegate = FontPreviewDelegate(
            self.controller,
            self.view(),
        )
        self.view().setItemDelegate(self.preview_delegate)

        self.sync_selection()

        self.currentIndexChanged.connect(
            self.selection_changed
        )
        self.controller.changed.connect(
            self.sync_selection
        )

    @Slot()
    def sync_selection(self) -> None:
        selected = self.controller.selected_family

        index = next(
            (
                row
                for row in range(self.count())
                if self.itemData(row) == selected
            ),
            0,
        )

        previous = self.blockSignals(True)

        try:
            self.setCurrentIndex(index)
        finally:
            self.blockSignals(previous)

    @Slot(int)
    def selection_changed(self, index: int) -> None:
        if index >= 0:
            self.controller.select(self.itemData(index))