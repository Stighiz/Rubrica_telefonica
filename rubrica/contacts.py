from __future__ import annotations

import csv
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
import os
import tempfile

from rubrica.domain import (
    Persona,
    canonical_uuid,
    folded,
    make_person,
    phone_digits,
)
from rubrica.storage import (
    StorageError,
    atomic_write,
    read_json,
    write_json,
)


LEGACY_FILENAME = re.compile(
    r"Persona_"
    r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-"
    r"[0-9a-f]{4}-[0-9a-f]{12})"
    r"\.txt"
)

NAMED_FILENAME = re.compile(
    r"([1-9][0-9]*)_([^/\\]+)_([^/\\]+)\.txt"
)


def filename_component(value: str) -> str:
    """Genera un componente breve e sicuro per un filename Windows."""
    normalized = unicodedata.normalize("NFC", value)

    cleaned = "".join(
        character
        if character.isalnum() or character in "-'"
        else "_"
        for character in normalized
    )
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return (cleaned[:40].rstrip("_") or "Contatto")


@dataclass(frozen=True, slots=True)
class LoadIssue:
    filename: str
    reason: str


@dataclass(frozen=True, slots=True)
class LoadResult:
    people: list[Persona]
    issues: list[LoadIssue]


class ContactRepository:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.index_path = directory / "indice.json"

    def _read_index(self) -> dict:
        if not self.index_path.exists() and not self.index_path.is_symlink():
            return {
                "version": 1,
                "last_id": 0,
                "files": {},
            }

        try:
            data = read_json(self.index_path)

            if (
                type(data) is not dict
                or set(data) != {"version", "last_id", "files"}
                or type(data["version"]) is not int
                or data["version"] != 1
                or type(data["last_id"]) is not int
                or not 0 <= data["last_id"] <= 10**12
                or type(data["files"]) is not dict
            ):
                raise ValueError("Indice non valido.")

            filenames: set[str] = set()
            numbers: set[int] = set()

            for person_id, filename in data["files"].items():
                canonical_uuid(person_id)

                if not isinstance(filename, str):
                    raise ValueError("Nome file non valido.")

                match = NAMED_FILENAME.fullmatch(filename)
                if match is None:
                    raise ValueError("Formato filename non valido.")

                # Il numero viene assegnato una sola volta nell'indice.
                number = int(match.group(1))

                if (
                    number > data["last_id"]
                    or number in numbers
                    or filename.casefold() in filenames
                    or len(filename) > 150
                    or any(
                        character in '<>:"|?*'
                        or ord(character) < 32
                        for character in filename
                    )
                ):
                    raise ValueError("Indice incoerente.")

                filenames.add(filename.casefold())
                numbers.add(number)

            return data

        except (StorageError, ValueError, TypeError) as exc:
            raise StorageError(
                "L'indice dei contatti è illeggibile o danneggiato. "
                "Non viene sovrascritto. Ripristinare indice.json "
                "insieme ai contatti da un backup coerente."
            ) from exc

    def path_for(self, person_id: str) -> Path:
        canonical_uuid(person_id)
        index = self._read_index()
        filename = index["files"].get(person_id)

        if filename is not None:
            return self.directory / filename

        return self.directory / f"Persona_{person_id}.txt"

    def _read(self, path: Path, person_id: str) -> Persona:
        try:
            if path.is_symlink():
                raise StorageError(
                    "Collegamento simbolico non consentito."
                )

            if path.stat().st_size > 1_000_000:
                raise StorageError("File troppo grande.")

            with path.open(
                "r",
                encoding="utf-8",
                newline="",
            ) as stream:
                reader = csv.reader(
                    stream,
                    delimiter=";",
                    strict=True,
                )
                record = next(reader, None)
                extra = next(reader, None)

            if (
                record is None
                or len(record) not in (5, 6)
                or extra is not None
            ):
                raise StorageError(
                    "È richiesto un solo record di cinque o sei campi."
                )

            age: int | None = None
            if record[4]:
                if not re.fullmatch(r"[0-9]{1,3}", record[4]):
                    raise StorageError("Età non valida.")
                age = int(record[4])

            return Persona(
                id=person_id,
                nome=record[0],
                cognome=record[1],
                indirizzo=record[2],
                telefono=record[3],
                eta=age,
                email=record[5] if len(record) == 6 else "",
            )

        except StorageError:
            raise
        except (OSError, UnicodeError, csv.Error, ValueError) as exc:
            raise StorageError(
                "File illeggibile o dati del contatto non validi."
            ) from exc

    def load(self) -> LoadResult:
        if not self.directory.exists():
            return LoadResult([], [])

        index = self._read_index()

        try:
            paths = sorted(
                self.directory.iterdir(),
                key=lambda item: item.name,
            )
        except OSError as exc:
            raise StorageError(
                "Impossibile leggere la cartella informazioni."
            ) from exc

        registered = {
            filename: person_id
            for person_id, filename in index["files"].items()
        }

        people: list[Persona] = []
        issues: list[LoadIssue] = []
        loaded_ids: set[str] = set()

        for path in paths:
            person_id = registered.get(path.name)

            if person_id is None:
                legacy = LEGACY_FILENAME.fullmatch(path.name)

                if legacy is not None:
                    person_id = legacy.group(1)

                    if person_id in index["files"]:
                        issues.append(LoadIssue(
                            path.name,
                            "Identificatore già associato a un altro file.",
                        ))
                        continue

                elif NAMED_FILENAME.fullmatch(path.name):
                    # Non ricostruire identità o indice indovinando.
                    issues.append(LoadIssue(
                        "File con progressivo non registrato",
                        "File non associato a indice.json. "
                        "Il file è stato conservato.",
                    ))
                    continue
                else:
                    continue

            try:
                person = self._read(path, person_id)

                if person.id in loaded_ids:
                    raise StorageError(
                        "Identificatore duplicato."
                    )

                people.append(person)
                loaded_ids.add(person.id)

            except StorageError as exc:
                # Per i nuovi filename non riportare nomi personali.
                technical_name = (
                    f"Contatto {person_id}"
                    if path.name in registered
                    else path.name
                )
                issues.append(LoadIssue(technical_name, str(exc)))

        return LoadResult(people, issues)

    def _reserve_path(self, person: Persona) -> Path:
        index = self._read_index()

        if person.id in index["files"]:
            return self.directory / index["files"][person.id]

        legacy = self.directory / f"Persona_{person.id}.txt"
        if legacy.exists() or legacy.is_symlink():
            raise StorageError(
                "Esiste già un contatto con questo identificatore."
            )

        number = index["last_id"] + 1

        if number > 10**12:
            raise StorageError(
                "Limite della numerazione raggiunto."
            )

        filename = (
            f"{number}_"
            f"{filename_component(person.nome)}_"
            f"{filename_component(person.cognome)}.txt"
        )
        path = self.directory / filename

        if path.exists() or path.is_symlink():
            raise StorageError(
                "Il file destinazione esiste già. "
                "Nessun contatto è stato sovrascritto."
            )

        updated = {
            "version": 1,
            "last_id": number,
            "files": {
                **index["files"],
                person.id: filename,
            },
        }

        # Prenota prima UUID e progressivo.
        # Se il CSV fallisce, il numero resta riservato e non riutilizzato.
        write_json(self.index_path, updated)
        return path

    def save(
        self,
        person: Persona,
        expected: Persona | None,
    ) -> None:
        if expected is None:
            path = self._reserve_path(person)

            if path.exists() or path.is_symlink():
                raise StorageError(
                    "Il file del contatto esiste già. "
                    "Nessun dato è stato sovrascritto."
                )

            self._write_person(path, person)
            return

        if expected.id != person.id:
            raise ValueError(
                "Gli identificatori non coincidono."
            )

        original_index = self._read_index()
        original_path = self.path_for(person.id)
        self._check_expected(original_path, expected)

        registered_filename = original_index["files"].get(person.id)

        if registered_filename is not None:
            match = NAMED_FILENAME.fullmatch(registered_filename)

            if match is None:
                raise StorageError(
                    "Il nome del file registrato non è valido."
                )

            # Il progressivo resta quello originale.
            number = int(match.group(1))
        else:
            # Un contatto senza filename numerico riceve un progressivo
            # quando viene salvato, mantenendo il proprio UUID.
            number = original_index["last_id"] + 1

            if number > 10**12:
                raise StorageError(
                    "Limite della numerazione raggiunto."
                )

        new_filename = (
            f"{number}_"
            f"{filename_component(person.nome)}_"
            f"{filename_component(person.cognome)}.txt"
        )
        new_path = self.directory / new_filename

        if new_filename == original_path.name:
            # Nome e cognome non richiedono una rinominazione.
            self._write_person(original_path, person)
            return

        # Su Windows due nomi differenti solo per maiuscole possono
        # indicare lo stesso file. In quel caso la modifica è consentita.
        same_filesystem_path = (
            os.path.normcase(str(original_path))
            == os.path.normcase(str(new_path))
        )

        if (
            new_path.exists() or new_path.is_symlink()
        ) and not same_filesystem_path:
            raise StorageError(
                "Esiste già un file con il nuovo nome. "
                "Nessun dato è stato sovrascritto."
            )

        updated_index = {
            "version": original_index["version"],
            "last_id": max(original_index["last_id"], number),
            "files": {
                **original_index["files"],
                person.id: new_filename,
            },
        }

        self._replace_named_person(
            original_path,
            new_path,
            person,
            original_index,
            updated_index,
        )


    def _write_person(
        self,
        path: Path,
        person: Persona,
    ) -> None:
        def writer(stream) -> None:
            csv.writer(
                stream,
                delimiter=";",
                quoting=csv.QUOTE_MINIMAL,
                lineterminator="\n",
            ).writerow(person.record())

        atomic_write(path, writer)

    def _replace_named_person(
        self,
        original_path: Path,
        new_path: Path,
        person: Persona,
        original_index: dict,
        updated_index: dict,
    ) -> None:
        """
        Aggiorna filename, CSV e indice.

        Conserva temporaneamente il file originale per poter ripristinare
        lo stato precedente se una delle operazioni fallisce.
        """
        backup_path: Path | None = None
        original_moved = False
        new_written = False
        index_written = False

        try:
            descriptor, backup_name = tempfile.mkstemp(
                prefix=".rubrica-modifica-",
                suffix=".bak",
                dir=self.directory,
            )
            backup_path = Path(backup_name)
            os.close(descriptor)

            # Sposta l'originale nel backup prima di creare il nuovo file.
            # Gestisce anche rinominazioni solo di maiuscole su Windows.
            os.replace(original_path, backup_path)
            original_moved = True

            self._write_person(new_path, person)
            new_written = True

            write_json(self.index_path, updated_index)
            index_written = True

            backup_path.unlink()
            backup_path = None

        except (StorageError, OSError) as exc:
            rollback_errors: list[Exception] = []

            # Rimuove il nuovo file, se effettivamente scritto.
            if new_written:
                try:
                    new_path.unlink()
                except OSError as rollback_error:
                    rollback_errors.append(rollback_error)

            # Ripristina i byte originali dal backup.
            if original_moved and backup_path is not None:
                try:
                    os.replace(backup_path, original_path)
                    backup_path = None
                except OSError as rollback_error:
                    rollback_errors.append(rollback_error)

            # Ripristina l'indice soltanto se era stato aggiornato.
            if index_written:
                try:
                    write_json(self.index_path, original_index)
                except StorageError as rollback_error:
                    rollback_errors.append(rollback_error)

            # Se lo spostamento non è riuscito, il backup è solo
            # il file vuoto creato da mkstemp.
            if not original_moved and backup_path is not None:
                try:
                    backup_path.unlink()
                    backup_path = None
                except OSError as rollback_error:
                    rollback_errors.append(rollback_error)

            if rollback_errors:
                raise StorageError(
                    "Modifica non completata e ripristino automatico "
                    "non riuscito completamente. "
                    "I dati originali possono essere nel file temporaneo "
                    ".rubrica-modifica-*.bak. "
                    "Non eliminarlo. Chiudere Rubrica e verificare "
                    "file e indice prima di riprovare."
                ) from exc

            raise StorageError(
                "Modifica non riuscita. "
                "Il file e l'indice originali sono stati ripristinati. "
                "I dati inseriti rimangono nell'editor."
            ) from exc

        
    def _check_expected(
        self,
        path: Path,
        expected: Persona,
    ) -> None:
        if self._read(path, expected.id) != expected:
            raise StorageError(
                "Il file è cambiato dopo il caricamento. "
                "Chiudere e riaprire Rubrica prima di riprovare."
            )

    def delete(self, expected: Persona) -> None:
        path = self.path_for(expected.id)
        self._check_expected(path, expected)

        original_index = self._read_index()
        registered = expected.id in original_index["files"]

        updated_index = {
            "version": original_index["version"],
            "last_id": original_index["last_id"],
            "files": {
                person_id: filename
                for person_id, filename in original_index["files"].items()
                if person_id != expected.id
            },
        }

        # Se l'indice non può essere scritto, non cancellare il contatto.
        if registered:
            write_json(self.index_path, updated_index)

        try:
            path.unlink()

        except OSError as exc:
            # Se la cancellazione del file fallisce, ripristina
            # l'associazione nell'indice.
            if registered:
                try:
                    write_json(self.index_path, original_index)
                except StorageError as rollback_error:
                    raise StorageError(
                        "Il file del contatto non è stato eliminato, "
                        "ma non è stato possibile ripristinare l'indice. "
                        "Chiudere Rubrica e ripristinare indice.json "
                        "e contatti da un backup coerente."
                    ) from rollback_error

            raise StorageError(
                "Eliminazione non riuscita. "
                "Il contatto è stato conservato. "
                "Controllare i permessi del file."
            ) from exc
        

class DuplicateContactError(ValueError):
    """Il chiamante deve chiedere conferma."""


class ContactService:
    def __init__(self, repository: ContactRepository) -> None:
        self.repository = repository
        self._people: list[Persona] = []
        self.issues: list[LoadIssue] = []

    @property
    def people(self) -> list[Persona]:
        return list(self._people)

    def load(self) -> list[LoadIssue]:
        result = self.repository.load()
        self._people = result.people
        self.issues = result.issues
        return list(self.issues)

    def get(self, person_id: str) -> Persona:
        for person in self._people:
            if person.id == person_id:
                return person
        raise LookupError("Il contatto non è più disponibile.")

    def duplicates(self, candidate: Persona) -> list[Persona]:
        key = (
            folded(candidate.nome),
            folded(candidate.cognome),
            phone_digits(candidate.telefono),
        )

        return [
            person
            for person in self._people
            if person.id != candidate.id
            and (
                folded(person.nome),
                folded(person.cognome),
                phone_digits(person.telefono),
            ) == key
        ]

    def save(
        self,
        values: dict[str, str],
        person_id: str | None = None,
        allow_duplicate: bool = False,
    ) -> Persona:
        expected = (
            self.get(person_id)
            if person_id is not None
            else None
        )
        candidate = make_person(values, person_id)

        if self.duplicates(candidate) and not allow_duplicate:
            raise DuplicateContactError(
                "Possibile contatto duplicato."
            )

        self.repository.save(candidate, expected)

        if expected is None:
            self._people.append(candidate)
        else:
            self._people = [
                candidate if person.id == candidate.id else person
                for person in self._people
            ]

        return candidate

    def delete(self, person_id: str) -> None:
        expected = self.get(person_id)
        self.repository.delete(expected)
        self._people = [
            person
            for person in self._people
            if person.id != person_id
        ]


def matches_search(person: Persona, query: str) -> bool:
    query = query.strip()
    if not query:
        return True

    text = folded(query)
    searchable = folded(
        f"{person.nome} {person.cognome} {person.telefono}"
    )

    if text in searchable:
        return True

    if re.fullmatch(r"[+0-9 () .-]+", query):
        digits = phone_digits(query)
        return bool(digits) and digits in phone_digits(person.telefono)

    return False