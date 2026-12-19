from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from rubrica.storage import StorageError
from rubrica.ui.application import ApplicationController
from rubrica.ui.common import message


def main() -> int:
    if not (3, 11) <= sys.version_info[:2] < (3, 13):
        print("Rubrica richiede Python 3.11 o 3.12.", file=sys.stderr)
        return 1

    app = QApplication(sys.argv)
    app.setApplicationName("Rubrica")
    app.setOrganizationName("RubricaDesktop")
    app.setApplicationVersion("1.0.0")

    # Qt 6 gestisce automaticamente lo scaling HiDPI.
    try:
        controller = ApplicationController(app)
    except StorageError as exc:
        message(None, "Impossibile avviare Rubrica", str(exc))
        return 1

    # Mantiene esplicitamente il controller vivo per tutto l'event loop.
    app.controller = controller
    controller.start()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())