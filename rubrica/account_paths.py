from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path

from rubrica.domain import canonical_uuid
from rubrica.storage import StorageError, read_json, write_json


def safe_username(value: str) -> str:
    """Componente leggibile e sicuro per il nome della cartella."""
    value = unicodedata.normalize("NFC", value)

    cleaned = "".join(
        character
        if character.isalnum() or character in "-'"
        else "_"
        for character in value
    )
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")

    return cleaned[:60].rstrip("_") or "Utente"


class AccountPaths:
    """
    Associa UUID e progressivo stabile.

    La posizione effettiva viene cercata attraverso il progressivo,
    non attraverso lo username: una rinominazione non perde l'identità.
    """

    def __init__(self, base_directory: Path) -> None:
        self.base_directory = base_directory
        self.root = base_directory / "account"
        self.index_path = self.root / "indice_account.json"

    def _check_root(self) -> None:
        if self.root.is_symlink():
            raise StorageError(
                "La cartella account è un collegamento simbolico "
                "non consentito."
            )

        if self.root.exists() and not self.root.is_dir():
            raise StorageError(
                "Il percorso account non è una directory."
            )

    def _read_index(self) -> dict:
        self._check_root()

        if (
            not self.index_path.exists()
            and not self.index_path.is_symlink()
        ):
            return {
                "version": 1,
                "last_id": 0,
                "accounts": {},
            }

        try:
            data = read_json(self.index_path)

            if (
                type(data) is not dict
                or set(data) != {"version", "last_id", "accounts"}
                or type(data["version"]) is not int
                or data["version"] != 1
                or type(data["last_id"]) is not int
                or not 0 <= data["last_id"] <= 10**12
                or type(data["accounts"]) is not dict
            ):
                raise ValueError("Indice non valido.")

            used_numbers: set[int] = set()

            for user_id, number in data["accounts"].items():
                canonical_uuid(user_id)

                if (
                    type(number) is not int
                    or not 1 <= number <= data["last_id"]
                    or number in used_numbers
                ):
                    raise ValueError("Progressivo non valido.")

                used_numbers.add(number)

            return data

        except (StorageError, ValueError, TypeError) as exc:
            raise StorageError(
                "L'indice delle cartelle account è danneggiato "
                "o illeggibile. Non viene sovrascritto. "
                "Ripristinarlo insieme alle cartelle da un backup."
            ) from exc

    def _numbered_directory(self, number: int) -> Path | None:
        self._check_root()

        if not self.root.exists():
            return None

        try:
            candidates = [
                path
                for path in self.root.iterdir()
                if path.name.startswith(f"{number}_")
            ]
        except OSError as exc:
            raise StorageError(
                "Impossibile leggere le cartelle account."
            ) from exc

        if len(candidates) > 1:
            raise StorageError(
                "Più cartelle hanno lo stesso progressivo account. "
                "Nessuna cartella viene scelta o modificata."
            )

        if not candidates:
            return None

        directory = candidates[0]

        if directory.is_symlink() or not directory.is_dir():
            raise StorageError(
                "Il percorso dell'account non è una directory "
                "ordinaria."
            )

        return directory

    def directory_for_id(self, user_id: str) -> Path:
        """
        Trova i dati tramite UUID anche senza una sessione.

        Serve alla cancellazione e alla ripresa delle eliminazioni
        dopo che l'account è stato rimosso da utenti.json.
        """
        canonical_uuid(user_id)
        index = self._read_index()
        number = index["accounts"].get(user_id)

        legacy = self.root / user_id

        if number is None:
            return legacy

        numbered = self._numbered_directory(number)

        if numbered is not None:
            if legacy.exists() or legacy.is_symlink():
                raise StorageError(
                    "Sono presenti due cartelle per lo stesso account. "
                    "Nessuna viene modificata automaticamente."
                )
            return numbered

        # Consente di riprendere dopo una prenotazione riuscita
        # ma una rinominazione interrotta o fallita.
        if legacy.exists() or legacy.is_symlink():
            return legacy

        return self.root / f"{number}_Utente"

    def prepare_for_user(
        self,
        user_id: str,
        username: str,
    ) -> Path:
        """
        Crea o rinomina la cartella per l'account autenticato.

        Il numero è stabile e non viene riutilizzato.
        La rinominazione avviene all'interno della stessa directory.
        """
        canonical_uuid(user_id)
        index = self._read_index()
        number = index["accounts"].get(user_id)

        if number is None:
            number = index["last_id"] + 1

            if number > 10**12:
                raise StorageError(
                    "Limite della numerazione account raggiunto."
                )

            # Non sovrascrivere una cartella numerata non registrata.
            if self._numbered_directory(number) is not None:
                raise StorageError(
                    "Esiste una cartella con un progressivo "
                    "non registrato. Verificare l'indice account."
                )

            updated = {
                "version": 1,
                "last_id": number,
                "accounts": {
                    **index["accounts"],
                    user_id: number,
                },
            }

            # Prenota prima l'associazione: un'interruzione non
            # permette di assegnare il numero a un altro account.
            write_json(self.index_path, updated)

        source = self.directory_for_id(user_id)
        destination = self.root / (
            f"{number}_{safe_username(username)}"
        )

        if source == destination:
            return destination

        if destination.exists() or destination.is_symlink():
            raise StorageError(
                "La cartella destinazione esiste già. "
                "Nessun dato è stato sovrascritto."
            )

        try:
            self.root.mkdir(parents=True, exist_ok=True)

            if source.exists() or source.is_symlink():
                if source.is_symlink() or not source.is_dir():
                    raise StorageError(
                        "La cartella originale dell'account "
                        "non è una directory ordinaria."
                    )

                os.rename(source, destination)
            else:
                destination.mkdir()

        except StorageError:
            raise
        except OSError as exc:
            raise StorageError(
                "Impossibile creare o rinominare la cartella "
                "dell'account. Controllare i permessi e chiudere "
                "eventuali programmi che stanno usando i file."
            ) from exc

        return destination