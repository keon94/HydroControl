from enum import StrEnum


class PresetChoiceVia(StrEnum):
    APP = "app"
    TRAY = "tray"

    def __str__(self) -> str:
        return str(self.value)
