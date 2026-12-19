from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Callable, TextIO


class StorageError(RuntimeError):
    """Errore comprensibile, senza includere dati personali."""


def atomic_write(
    path: Path,
    writer: Callable[[TextIO], None],
) -> None:
    """
    Il temporaneo è nella stessa directory del file finale.
    Tutte le operazioni fallibili di scrittura precedono os.replace.

    fsync del file protegge il contenuto prima della sostituzione.
    Non promette durabilità assoluta del rename dopo perdita di alimentazione:
    dipende dal filesystem e dal sistema operativo.
    """
    temporary: Path | None = None
    descriptor: int | None = None

    try:
        path.parent.mkdir(parents=True, exist_ok=True)

        if path.is_symlink():
            raise StorageError("Il file destinazione è un collegamento simbolico.")

        descriptor, temporary_name = tempfile.mkstemp(
            prefix=".rubrica-",
            suffix=".tmp",
            dir=path.parent,
        )
        temporary = Path(temporary_name)

        stream = os.fdopen(
            descriptor,
            mode="w",
            encoding="utf-8",
            newline="",
        )
        descriptor = None

        with stream:
            writer(stream)
            stream.flush()
            os.fsync(stream.fileno())

        os.replace(temporary, path)
        temporary = None

    except StorageError:
        raise
    except (OSError, UnicodeError) as exc:
        raise StorageError(
            "Scrittura non riuscita. Controllare spazio disponibile e permessi."
        ) from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                # Non mascherare il problema originario.
                # I temporanei residui vengono ignorati durante il caricamento.
                pass


def write_json(path: Path, value: Any) -> None:
    def writer(stream: TextIO) -> None:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")

    atomic_write(path, writer)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Chiave JSON duplicata.")
        result[key] = value
    return result


def read_json(path: Path, maximum_bytes: int = 2_000_000) -> Any:
    try:
        if path.is_symlink():
            raise StorageError("Il file è un collegamento simbolico.")

        with path.open("rb") as stream:
            raw = stream.read(maximum_bytes + 1)

        if len(raw) > maximum_bytes:
            raise StorageError("Il file supera la dimensione consentita.")

        return json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=lambda _: (_ for _ in ()).throw(
                ValueError("Costante JSON non valida.")
            ),
        )
    except StorageError:
        raise
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        raise StorageError("File illeggibile o contenuto JSON non valido.") from exc