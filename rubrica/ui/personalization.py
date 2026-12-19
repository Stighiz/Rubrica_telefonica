from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QLayout,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from rubrica.theme import ThemeManager
from rubrica.ui.common import plain_label
from rubrica.ui.font_selector import FontSelector
from rubrica.ui.text_size_selector import TextSizeSelector
from rubrica.ui.theme_selector import ThemeSelector


class PersonalizationDialog(QDialog):
    """Impostazioni grafiche applicate e salvate immediatamente."""

    def __init__(
        self,
        theme: ThemeManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self.setWindowTitle("Personalizza")
        self.setModal(True)

        # Dimensione iniziale: larghezza, altezza.
        self.resize(520, 480)
        self.setMinimumSize(380, 320)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.setSpacing(16)

        outer.addWidget(
            plain_label("Personalizza", "heading")
        )

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        outer.addWidget(scroll, 1)

        content = QWidget()
        scroll.setWidget(content)

        layout = QVBoxLayout(content)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(20)
        layout.setSizeConstraint(
            QLayout.SizeConstraint.SetMinimumSize
        )

        layout.addWidget(
            plain_label(
                "Le modifiche si applicano subito e vengono "
                "salvate per il prossimo avvio.",
                "secondary",
            )
        )

        form = QFormLayout()
        form.setHorizontalSpacing(20)
        form.setVerticalSpacing(18)
        form.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
        )
        form.setRowWrapPolicy(
            QFormLayout.RowWrapPolicy.WrapLongRows
        )
        layout.addLayout(form)

        self.theme_selector = ThemeSelector(theme, content)
        self.font_selector = FontSelector(theme, content)
        self.text_size_selector = TextSizeSelector(theme, content)

        # Rimuove il limite di larghezza che serviva nella toolbar.
        self.font_selector.setMaximumWidth(16777215)

        for label_text, selector in (
            ("&Tema", self.theme_selector),
            ("&Font", self.font_selector),
            ("&Dimensione testo", self.text_size_selector),
        ):
            selector.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed,
            )

            label = plain_label(label_text, wrap=False)
            label.setBuddy(selector)
            form.addRow(label, selector)

        layout.addStretch(1)

        close_button = QPushButton("Chiudi")
        close_button.setMinimumHeight(40)
        close_button.setToolTip(
            "Chiude Personalizza. Le modifiche sono già applicate."
        )
        close_button.clicked.connect(self.accept)
        outer.addWidget(close_button)

        QWidget.setTabOrder(
            self.theme_selector,
            self.font_selector,
        )
        QWidget.setTabOrder(
            self.font_selector,
            self.text_size_selector,
        )
        QWidget.setTabOrder(
            self.text_size_selector,
            close_button,
        )