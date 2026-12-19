from __future__ import annotations

from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QComboBox


class NoScrollComboBox(QComboBox):
    """Impedisce cambiamenti accidentali con rotella o touchpad."""

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self.view().isVisible():
            # Il menu è aperto: consenti lo scorrimento della lista.
            super().wheelEvent(event)
        else:
            # Il menu è chiuso: non cambiare la selezione.
            # Lo scorrimento può proseguire nel contenitore esterno.
            event.ignore()