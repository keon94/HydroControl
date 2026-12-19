from enum import StrEnum


class ChangedEventTopicsItem(StrEnum):
    BATTERY = "battery"
    DESK = "desk"
    DOCK = "dock"
    FANS = "fans"
    LIGHTING = "lighting"
    PERFORMANCE = "performance"
    SYSTEM = "system"

    def __str__(self) -> str:
        return str(self.value)
