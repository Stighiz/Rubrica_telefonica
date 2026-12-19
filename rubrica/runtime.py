from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QLockFile

from rubrica.storage import StorageError


def data_directory() -> Path:
    """
    Directory esplicita e stabile: non dipende da cwd o sys._MEIPASS.

    Windows: %LOCALAPPDATA%/Rubrica
    macOS:   ~/Library/Application Support/Rubrica
    Linux:   $XDG_DATA_HOME/Rubrica, oppure ~/.local/share/Rubrica
    """
    home = Path.home()

    if sys.platform == "win32":
        value = os.environ.get("LOCALAPPDATA")
        base = Path(value) if value else home / "AppData" / "Local"
    elif sys.platform == "darwin":
        base = home / "Library" / "Application Support"
    else:
        value = os.environ.get("XDG_DATA_HOME")
        candidate = Path(value) if value else None
        base = (
            candidate
            if candidate is not None and candidate.is_absolute()
            else home / ".local" / "share"
        )

    if not base.is_absolute():
        raise StorageError("La directory dati configurata non è assoluta.")

    return base / "Rubrica"


class ApplicationLock:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self._lock = QLockFile(str(directory / "rubrica.lock"))
        # Un'istanza aperta a lungo non deve diventare obsoleta per età.
        # Qt può comunque riconoscere un processo locale non più esistente.
        self._lock.setStaleLockTime(0)
        self._held = False

    def acquire(self) -> None:
        if self._held:
            return

        try:
            self.directory.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise StorageError(
                "Impossibile creare la directory dati. Controllare i permessi."
            ) from exc

        if not self._lock.tryLock(0):
            raise StorageError(
                "Rubrica è già aperta su questi dati oppure il lock "
                "non può essere acquisito. Chiudere l'altra istanza "
                "e verificare i permessi."
            )

        self._held = True

    def release(self) -> None:
        if self._held:
            self._lock.unlock()
            self._held = False

    def __enter__(self) -> ApplicationLock:
        self.acquire()
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.release()