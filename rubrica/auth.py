from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import unicodedata
from dataclasses import asdict
from pathlib import Path

from rubrica.domain import Utente, contains_control, new_id
from rubrica.storage import StorageError, read_json, write_json


SCRYPT_N = 16_384
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32
SCRYPT_MAXMEM = 64 * 1024 * 1024
SALT_BYTES = 16

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 99

PASSWORD_RULES = (
    f"La password deve contenere da {PASSWORD_MIN_LENGTH} "
    f"a {PASSWORD_MAX_LENGTH} caratteri, "
    "una lettera maiuscola e un carattere speciale, "
    "ad esempio !, ?, @ oppure #."
)

USER_KEYS = {
    "id",
    "username",
    "salt",
    "password_hash",
    "n",
    "r",
    "p",
    "dklen",
}


class AccountError(ValueError):
    pass


class AccountStorageError(StorageError):
    pass


def normalized_username(value: str) -> str:
    if not isinstance(value, str):
        raise AccountError("Nome utente non valido.")

    username = value.strip()

    if (
        not username
        or len(username) > 64
        or contains_control(username)
    ):
        raise AccountError(
            "Inserire un nome utente di 1-64 caratteri, "
            "senza caratteri di controllo."
        )

    return username


def validate_password(password: str) -> None:
    if not isinstance(password, str):
        raise AccountError("Password non valida.")

    if not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH:
        raise AccountError(
            f"La password deve contenere da {PASSWORD_MIN_LENGTH} "
            f"a {PASSWORD_MAX_LENGTH} caratteri."
        )

    if contains_control(password):
        raise AccountError(
            "La password non può contenere caratteri di controllo."
        )

    if not any(character.isupper() for character in password):
        raise AccountError(
            "La password deve contenere almeno una lettera maiuscola."
        )

    if not any(
        unicodedata.category(character).startswith(("P", "S"))
        for character in password
    ):
        raise AccountError(
            "La password deve contenere almeno un carattere speciale, "
            "ad esempio !, ?, @ oppure #."
        )

    try:
        encoded = password.encode("utf-8")
    except UnicodeError as exc:
        raise AccountError(
            "La password contiene caratteri non validi."
        ) from exc

    if len(encoded) > 4096:
        raise AccountError(
            "La password è troppo lunga in codifica UTF-8."
        )


def derive_password(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
        maxmem=SCRYPT_MAXMEM,
    )


class UserRepository:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> list[Utente]:
        if not self.path.exists() and not self.path.is_symlink():
            return []

        try:
            data = read_json(self.path)

            if (
                type(data) is not dict
                or set(data) != {"version", "utenti"}
                or type(data["version"]) is not int
                or data["version"] != 1
                or type(data["utenti"]) is not list
                or len(data["utenti"]) > 1000
            ):
                raise ValueError("Schema utenti non valido.")

            users: list[Utente] = []
            names: set[str] = set()
            identifiers: set[str] = set()

            for record in data["utenti"]:
                if type(record) is not dict or set(record) != USER_KEYS:
                    raise ValueError("Record utente non valido.")

                for key in ("id", "username", "salt", "password_hash"):
                    if not isinstance(record[key], str):
                        raise ValueError("Tipo non valido.")

                username = normalized_username(record["username"])
                if username != record["username"]:
                    raise ValueError("Username non canonico.")

                expected_parameters = {
                    "n": SCRYPT_N,
                    "r": SCRYPT_R,
                    "p": SCRYPT_P,
                    "dklen": SCRYPT_DKLEN,
                }

                for key, expected in expected_parameters.items():
                    if type(record[key]) is not int or record[key] != expected:
                        raise ValueError("Parametri scrypt non supportati.")

                if not re.fullmatch(r"[0-9a-f]{32}", record["salt"]):
                    raise ValueError("Salt non valido.")

                if not re.fullmatch(r"[0-9a-f]{64}", record["password_hash"]):
                    raise ValueError("Hash non valido.")

                user = Utente(**record)
                name_key = user.username.casefold()

                if name_key in names or user.id in identifiers:
                    raise ValueError("Utente duplicato.")

                names.add(name_key)
                identifiers.add(user.id)
                users.append(user)

            return users

        except (StorageError, ValueError, TypeError, KeyError) as exc:
            raise AccountStorageError(
                "Il file utenti è illeggibile o danneggiato. "
                "L'accesso e la creazione di account sono bloccati. "
                "Ripristinare un backup a programma chiuso."
            ) from exc

    def save(self, users: list[Utente]) -> None:
        write_json(
            self.path,
            {
                "version": 1,
                "utenti": [asdict(user) for user in users],
            },
        )


class AuthService:
    def __init__(self, repository: UserRepository) -> None:
        self.repository = repository
        self._users: list[Utente] = []
        self._loaded = False
        self._session: Utente | None = None

    @property
    def session(self) -> Utente | None:
        return self._session

    @property
    def has_accounts(self) -> bool:
        self._require_loaded()
        return bool(self._users)

    def load(self) -> None:
        self._session = None
        self._loaded = False
        self._users = []

        users = self.repository.load()
        self._users = users
        self._loaded = True

    def _require_loaded(self) -> None:
        if not self._loaded:
            raise AccountStorageError(
                "Gli account non sono stati caricati correttamente."
            )

    def create_user(
        self,
        username: str,
        password: str,
        confirmation: str,
    ) -> Utente:
        self._require_loaded()

        username = normalized_username(username)
        validate_password(password)

        if password != confirmation:
            raise AccountError("Le password non coincidono.")

        # La registrazione è disponibile anche senza una sessione.
        # Il file deve però essere ancora coerente con quello caricato.
        stored_users = self.repository.load()

        if stored_users != self._users:
            raise AccountStorageError(
                "Il file utenti è cambiato. Riavviare Rubrica."
            )

        if len(self._users) >= 1000:
            raise AccountError(
                "È stato raggiunto il limite di 1000 account locali."
            )

        # Non consentiamo account distinguibili soltanto per maiuscole.
        if any(
            user.username.casefold() == username.casefold()
            for user in self._users
        ):
            raise AccountError("Questo nome utente è già presente.")

        salt = secrets.token_bytes(SALT_BYTES)

        try:
            password_hash = derive_password(password, salt).hex()
        except (ValueError, MemoryError) as exc:
            raise AccountError(
                "Impossibile elaborare la password su questo sistema."
            ) from exc

        user = Utente(
            id=new_id(),
            username=username,
            salt=salt.hex(),
            password_hash=password_hash,
            n=SCRYPT_N,
            r=SCRYPT_R,
            p=SCRYPT_P,
            dklen=SCRYPT_DKLEN,
        )

        updated = [*self._users, user]
        self.repository.save(updated)

        # Nessun aggiornamento in memoria prima della scrittura riuscita.
        self._users = updated

        # La registrazione non autentica automaticamente il nuovo account.
        return user

    def delete_current_user(self) -> str:
        """Rimuove soltanto l'account della sessione corrente."""
        self._require_loaded()

        user = self._session
        if user is None:
            raise AccountError(
                "È necessario autenticarsi prima di eliminare un account."
            )

        stored_users = self.repository.load()
        if stored_users != self._users:
            raise AccountStorageError(
                "Il file utenti è cambiato. Riavviare Rubrica "
                "prima di eliminare l'account."
            )

        if not any(candidate.id == user.id for candidate in stored_users):
            raise AccountStorageError(
                "L'account autenticato non è più disponibile."
            )

        updated = [
            candidate
            for candidate in stored_users
            if candidate.id != user.id
        ]

        # Aggiorna la memoria e chiude la sessione soltanto
        # dopo il salvataggio persistente riuscito.
        self.repository.save(updated)
        self._users = updated
        self._session = None

        return user.id

    def login(self, username: str, password: str) -> bool:
        self._require_loaded()
        self._session = None

        # Non usare account rimasti in memoria se il file è stato corrotto.
        self.load()

        if (
            not isinstance(username, str)
            or not isinstance(password, str)
            or len(password) > PASSWORD_MAX_LENGTH
        ):
            return False

        entered_username = username.strip()

        user = next(
            (
                candidate
                for candidate in self._users
                if candidate.username == entered_username
            ),
            None,
        )

        # Derivazione anche per username inesistenti.
        salt = bytes.fromhex(user.salt) if user else bytes(SALT_BYTES)
        expected = (
            bytes.fromhex(user.password_hash)
            if user
            else bytes(SCRYPT_DKLEN)
        )

        try:
            actual = derive_password(password, salt)
        except (ValueError, UnicodeError, MemoryError):
            return False

        matches = hmac.compare_digest(actual, expected)

        if user is not None and matches:
            self._session = user
            return True

        return False

    def logout(self) -> None:
        self._session = None
