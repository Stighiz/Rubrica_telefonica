from __future__ import annotations

import shutil
import stat
from dataclasses import dataclass
from pathlib import Path

from rubrica.auth import AccountError, AuthService
from rubrica.domain import canonical_uuid
from rubrica.storage import StorageError, read_json, write_json
from rubrica.account_paths import AccountPaths

@dataclass(frozen=True, slots=True)
class AccountDeletionResult:
    completed: bool
    warning: str | None = None


def _is_link_or_reparse(path: Path) -> bool:
    """
    Rifiuta collegamenti simbolici e reparse point Windows,
    comprese le junction, prima di cancellare directory.
    """
    try:
        information = path.lstat()
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise StorageError(
            "Impossibile verificare la directory dell'account."
        ) from exc

    if stat.S_ISLNK(information.st_mode):
        return True

    attributes = getattr(information, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return bool(attributes & reparse_flag)


def _check_tree(path: Path) -> None:
    """Verifica che la cartella da eliminare non contenga collegamenti."""
    if _is_link_or_reparse(path):
        raise StorageError(
            "La directory dell'account contiene un collegamento "
            "simbolico o una junction. Eliminazione bloccata."
        )

    if not path.exists():
        return

    if not path.is_dir():
        raise StorageError(
            "Il percorso dell'account non è una directory."
        )

    try:
        children = list(path.iterdir())
    except OSError as exc:
        raise StorageError(
            "Impossibile leggere i dati dell'account. "
            "Controllare i permessi."
        ) from exc

    for child in children:
        if _is_link_or_reparse(child):
            raise StorageError(
                "I dati dell'account contengono un collegamento "
                "simbolico o una junction. Eliminazione bloccata."
            )
        if child.is_dir():
            _check_tree(child)


class AccountDeletionService:
    def __init__(self, base_directory: Path, auth: AuthService) -> None:
        self.base_directory = base_directory
        self.auth = auth
        self.pending_directory = base_directory / "eliminazioni"

    def account_directory(self, user_id: str) -> Path:
        canonical_uuid(user_id)

        return AccountPaths(
            self.base_directory
        ).directory_for_id(user_id)

    
    def marker_path(self, user_id: str) -> Path:
        canonical_uuid(user_id)
        return self.pending_directory / f"{user_id}.json"

    def check_paths(self, user_id: str) -> None:
        for path in (
            self.base_directory,
            self.base_directory / "account",
            self.pending_directory,
        ):
            if _is_link_or_reparse(path):
                raise StorageError(
                    "La directory dati contiene un collegamento "
                    "simbolico o una junction. Eliminazione bloccata."
                )

        _check_tree(self.account_directory(user_id))

    def cleanup(self, user_id: str) -> None:
        canonical_uuid(user_id)
        self.check_paths(user_id)

        paths = AccountPaths(self.base_directory)
        original_index = paths._read_index()
        directory = self.account_directory(user_id)

        updated_index = {
            "version": original_index["version"],
            "last_id": original_index["last_id"],
            "accounts": {
                account_id: number
                for account_id, number
                in original_index["accounts"].items()
                if account_id != user_id
            },
        }

        try:
            # Conserva l'associazione finché la cartella non è stata
            # cancellata: serve per ritentare in caso di errore.
            if directory.exists():
                shutil.rmtree(directory)

            # Tolta la cartella, elimina anche la voce dall'indice.
            # Il progressivo massimo resta invariato.
            if user_id in original_index["accounts"]:
                write_json(paths.index_path, updated_index)

            # Nessuno storico: elimina il record temporaneo
            # soltanto quando anche l'indice è stato aggiornato.
            self.marker_path(user_id).unlink(missing_ok=True)

        except (OSError, StorageError) as exc:
            raise StorageError(
                "La pulizia dell'account non è stata completata. "
                "Il record temporaneo viene conservato per ritentare "
                "al prossimo avvio. Controllare i permessi."
            ) from exc
        
    def delete_current_account(self) -> AccountDeletionResult:
        user = self.auth.session
        if user is None:
            raise AccountError(
                "È necessario autenticarsi prima di eliminare un account."
            )

        self.check_paths(user.id)

        # Verifica preventiva del file utenti.
        users = self.auth.repository.load()
        if not any(candidate == user for candidate in users):
            raise StorageError(
                "L'account autenticato non corrisponde al file utenti. "
                "Riavviare Rubrica."
            )

        marker = self.marker_path(user.id)

        # Registra l'intenzione prima dell'operazione persistente.
        # Il marker non contiene username, contatti, password o hash.
        write_json(marker, {"version": 1, "user_id": user.id})

        # Se questa operazione fallisce, l'account resta attivo e i contatti
        # non vengono cancellati. Il marker sarà gestito al riavvio.
        self.auth.delete_current_user()

        try:
            self.cleanup(user.id)
        except StorageError as exc:
            return AccountDeletionResult(
                completed=False,
                warning=(
                    "L'account è stato eliminato e non può più accedere, "
                    "ma alcuni file possono essere ancora presenti sul disco.\n\n"
                    f"{exc}\n\n"
                    "Rubrica ritenterà la pulizia al prossimo avvio."
                ),
            )

        return AccountDeletionResult(completed=True)

    def recover_pending(self) -> list[str]:
        """
        Riprende la pulizia solo degli account già rimossi da utenti.json.

        Se l'account esiste ancora, la rimozione non è stata confermata
        nella persistenza: conserva tutti i dati e annulla il marker.
        """
        users = self.auth.repository.load()
        existing_ids = {user.id for user in users}

        if _is_link_or_reparse(self.pending_directory):
            raise StorageError(
                "La cartella delle eliminazioni contiene un collegamento "
                "non consentito."
            )

        if not self.pending_directory.exists():
            return []

        try:
            markers = sorted(self.pending_directory.glob("*.json"))
        except OSError as exc:
            raise StorageError(
                "Impossibile leggere le eliminazioni in sospeso."
            ) from exc

        warnings: list[str] = []

        for marker in markers:
            try:
                user_id = canonical_uuid(marker.stem)
                record = read_json(marker, maximum_bytes=5000)

                if (
                    type(record) is not dict
                    or set(record) != {"version", "user_id"}
                    or type(record["version"]) is not int
                    or record["version"] != 1
                    or record["user_id"] != user_id
                ):
                    raise StorageError(
                        "Record di eliminazione non valido."
                    )

                if user_id in existing_ids:
                    # La rimozione dell'account non è avvenuta:
                    # non cancellare i suoi contatti.
                    marker.unlink()
                else:
                    self.cleanup(user_id)

            except (StorageError, OSError, ValueError):
                warnings.append(
                    "Un'eliminazione in sospeso non è stata completata. "
                    "Il record è stato conservato. Verificare permessi "
                    "e integrità della directory dati."
                )

        return warnings