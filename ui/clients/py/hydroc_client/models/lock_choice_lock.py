from enum import StrEnum


class LockChoiceLock(StrEnum):
    CAPS = "caps"
    NUM = "num"

    def __str__(self) -> str:
        return str(self.value)
