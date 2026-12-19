from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Mapping
from uuid import UUID, uuid4


FIELDS = ("nome", "cognome", "indirizzo", "telefono", "eta", "email")


class ValidationError(ValueError):
    def __init__(self, errors: Mapping[str, str]) -> None:
        self.errors = dict(errors)
        super().__init__("Correggere i campi indicati.")


def canonical_uuid(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Identificatore non valido.")

    parsed = UUID(value)
    canonical = str(parsed)

    if canonical != value:
        raise ValueError("Identificatore UUID non canonico.")

    return canonical


def new_id() -> str:
    return str(uuid4())


def folded(value: str) -> str:
    """Confronto senza distinzione di maiuscole o segni diacritici."""
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return "".join(
        character
        for character in decomposed
        if not unicodedata.combining(character)
    )


def phone_digits(value: str) -> str:
    return "".join(
        character
        for character in value
        if character in "0123456789"
    )


def contains_control(value: str) -> bool:
    return any(
        unicodedata.category(character) in {"Cc", "Cs"}
        for character in value
    )


def valid_phone(value: str) -> bool:
    """
    Controllo sintattico, non verifica dell'esistenza del numero.
    Accetta 3-20 cifre, + iniziale, spazi, punti, trattini
    e parentesi.
    """
    if not re.fullmatch(r"\+?[0-9 () .-]+", value):
        return False

    if not 3 <= len(phone_digits(value)) <= 20:
        return False

    depth = 0

    for character in value:
        if character == "(":
            depth += 1
            if depth > 1:
                return False
        elif character == ")":
            depth -= 1
            if depth < 0:
                return False

    return depth == 0


def valid_email(value: str) -> bool:
    """
    Controllo pratico di un singolo indirizzo email.

    Non verifica l'esistenza della casella e non pretende di supportare
    tutte le forme particolari ammesse dagli standard email.
    Il dominio viene controllato anche attraverso la codifica IDNA.
    """
    if (
        not value
        or len(value) > 254
        or contains_control(value)
        or any(character.isspace() for character in value)
        or value.count("@") != 1
    ):
        return False

    local, domain = value.rsplit("@", 1)

    if (
        not local
        or len(local) > 64
        or local.startswith(".")
        or local.endswith(".")
        or ".." in local
    ):
        return False

    allowed_ascii = "!#$%&'*+-/=?^_`{|}~."

    if any(
        not character.isalnum()
        and character not in allowed_ascii
        for character in local
    ):
        return False

    try:
        ascii_domain = domain.encode("idna").decode("ascii")
    except UnicodeError:
        return False

    if not ascii_domain or len(ascii_domain) > 253:
        return False

    labels = ascii_domain.split(".")

    return all(
        re.fullmatch(
            r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?",
            label,
        )
        is not None
        for label in labels
    )


@dataclass(frozen=True, slots=True)
class Persona:
    id: str
    nome: str
    cognome: str
    indirizzo: str
    telefono: str
    eta: int | None
    email: str = ""

    def __post_init__(self) -> None:
        canonical_uuid(self.id)
        errors: dict[str, str] = {}

        for name in (
            "nome",
            "cognome",
            "indirizzo",
            "telefono",
            "email",
        ):
            value = getattr(self, name)

            if not isinstance(value, str):
                errors[name] = "Il valore deve essere una stringa."
            elif value != value.strip():
                errors[name] = "Rimuovere gli spazi iniziali e finali."
            elif contains_control(value):
                errors[name] = "Non sono ammessi caratteri di controllo."

        for name in ("nome", "cognome", "telefono"):
            value = getattr(self, name)
            if isinstance(value, str) and not value:
                errors[name] = "Campo obbligatorio."

        if (
            isinstance(self.telefono, str)
            and self.telefono
            and not valid_phone(self.telefono)
        ):
            errors["telefono"] = (
                "Inserire un telefono con 3-20 cifre. "
                "Sono ammessi + iniziale, spazi, punti, trattini "
                "e parentesi bilanciate."
            )

        if self.eta is not None and (
            type(self.eta) is not int
            or not 0 <= self.eta <= 130
        ):
            errors["eta"] = (
                "Lasciare vuoto oppure inserire un intero tra 0 e 130."
            )

        if (
            isinstance(self.email, str)
            and self.email
            and not valid_email(self.email)
        ):
            errors["email"] = (
                "Inserire un indirizzo email valido, "
                "ad esempio nome@example.com, oppure lasciare vuoto."
            )

        if errors:
            raise ValidationError(errors)

    def record(self) -> list[str]:
        return [
            self.nome,
            self.cognome,
            self.indirizzo,
            self.telefono,
            "" if self.eta is None else str(self.eta),
            self.email,
        ]


def make_person(
    values: Mapping[str, str],
    person_id: str | None = None,
) -> Persona:
    errors: dict[str, str] = {}
    cleaned: dict[str, str] = {}

    for name in FIELDS:
        value = values.get(name, "")

        if not isinstance(value, str):
            errors[name] = "Valore non valido."
            cleaned[name] = ""
        else:
            cleaned[name] = value.strip()

    for name in ("nome", "cognome", "telefono"):
        if not cleaned[name]:
            errors[name] = "Campo obbligatorio."

    for name in (
        "nome",
        "cognome",
        "indirizzo",
        "telefono",
        "email",
    ):
        if contains_control(cleaned[name]):
            errors[name] = "Non sono ammessi caratteri di controllo."

    if cleaned["telefono"] and not valid_phone(cleaned["telefono"]):
        errors["telefono"] = (
            "Inserire un telefono con 3-20 cifre. "
            "Sono ammessi + iniziale, spazi, punti, trattini "
            "e parentesi bilanciate."
        )

    age: int | None = None
    age_text = cleaned["eta"]

    if age_text:
        if not re.fullmatch(r"[0-9]{1,3}", age_text):
            errors["eta"] = (
                "Lasciare vuoto oppure inserire un intero tra 0 e 130."
            )
        else:
            age = int(age_text)
            if not 0 <= age <= 130:
                errors["eta"] = "L'età deve essere compresa tra 0 e 130."

    if cleaned["email"] and not valid_email(cleaned["email"]):
        errors["email"] = (
            "Inserire un indirizzo email valido, "
            "ad esempio nome@example.com, oppure lasciare vuoto."
        )

    if errors:
        raise ValidationError(errors)

    return Persona(
        id=person_id or new_id(),
        nome=cleaned["nome"],
        cognome=cleaned["cognome"],
        indirizzo=cleaned["indirizzo"],
        telefono=cleaned["telefono"],
        eta=age,
        email=cleaned["email"],
    )


@dataclass(frozen=True, slots=True)
class Utente:
    id: str
    username: str
    salt: str = field(repr=False)
    password_hash: str = field(repr=False)
    n: int = field(repr=False)
    r: int = field(repr=False)
    p: int = field(repr=False)
    dklen: int = field(repr=False)

    def __post_init__(self) -> None:
        canonical_uuid(self.id)