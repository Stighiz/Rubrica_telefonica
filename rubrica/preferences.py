from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from rubrica.storage import StorageError, read_json, write_json


@dataclass(frozen=True, slots=True)
class Preferences:
    theme: str = "dark"
    geometry: dict[str, int] | None = None
    details_visible: bool = True
    font_family: str | None = None
    text_size: int = 14


class PreferenceRepository:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> Preferences:
        if not self.path.exists() and not self.path.is_symlink():
            return Preferences()

        data = read_json(self.path, maximum_bytes=50_000)

        required_keys = {
            "version",
            "theme",
            "geometry",
            "details_visible",
        }
        allowed_keys = required_keys | {"font_family", "text_size"}

        if (
            type(data) is not dict
            or not required_keys.issubset(data)
            or not set(data).issubset(allowed_keys)
            or type(data["version"]) is not int
            or data["version"] != 1
            or data["theme"] not in {
                "light",
                "dark",
                "colorful",
                "colorful2",
                "colorful3",
            }
            or type(data["details_visible"]) is not bool
        ):
            raise StorageError(
                "Il file preferenze contiene impostazioni non valide."
            )

        geometry = data["geometry"]

        if geometry is not None:
            if (
                type(geometry) is not dict
                or set(geometry) != {"x", "y", "width", "height"}
                or any(
                    type(value) is not int
                    for value in geometry.values()
                )
                or not 640 <= geometry["width"] <= 30_000
                or not 480 <= geometry["height"] <= 30_000
                or abs(geometry["x"]) > 100_000
                or abs(geometry["y"]) > 100_000
            ):
                raise StorageError(
                    "La geometria salvata non è valida."
                )

        font_family = data.get("font_family")

        if font_family is not None:
            if (
                not isinstance(font_family, str)
                or not font_family.strip()
                or len(font_family) > 256
                or any(
                    ord(character) < 32
                    or ord(character) == 127
                    for character in font_family
                )
            ):
                raise StorageError(
                    "Il font salvato nelle preferenze non è valido."
                )
        text_size = data.get("text_size", 14)

        if type(text_size) is not int or text_size not in {12, 14, 16, 18}:
            raise StorageError(
                "La dimensione del testo nelle preferenze non è valida."
            )

        return Preferences(
            theme=data["theme"],
            geometry=dict(geometry) if geometry is not None else None,
            details_visible=data["details_visible"],
            font_family=font_family,
            text_size=text_size,
        )

    def save(self, preferences: Preferences) -> None:
        write_json(
            self.path,
            {
                "version": 1,
                "theme": preferences.theme,
                "geometry": preferences.geometry,
                "details_visible": preferences.details_visible,
                "font_family": preferences.font_family,
                "text_size": preferences.text_size,
            },
        )


@dataclass
class PreferenceService:
    repository: PreferenceRepository
    value: Preferences = field(default_factory=Preferences)
    warning: str | None = None
    _writable: bool = True

    def load(self) -> None:
        self.warning = None
        self._writable = True

        try:
            self.value = self.repository.load()
        except StorageError:
            self.value = Preferences()
            self._writable = False
            self.warning = (
                "Preferenze danneggiate: vengono usati i valori iniziali. "
                "Il file originale non sarà sovrascritto. "
                "Ripristinarlo o rinominarlo a programma chiuso."
            )

    def save(self, preferences: Preferences) -> None:
        if not self._writable:
            raise StorageError(
                "Le preferenze originali sono danneggiate "
                "e non vengono sovrascritte."
            )

        self.repository.save(preferences)
        self.value = preferences