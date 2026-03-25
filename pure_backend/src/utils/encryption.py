from __future__ import annotations

from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.types import String, TypeDecorator

from src.config import settings


class EncryptionManager:
    def __init__(self, key: str) -> None:
        self.fernet = Fernet(key.encode("utf-8"))

    def encrypt(self, value: str) -> str:
        token = self.fernet.encrypt(value.encode("utf-8"))
        return token.decode("utf-8")

    def decrypt(self, value: str) -> str:
        try:
            plain = self.fernet.decrypt(value.encode("utf-8"))
            return plain.decode("utf-8")
        except InvalidToken as exc:
            raise ValueError("Invalid encrypted value") from exc


encryption_manager = EncryptionManager(settings.encryption_key)


class EncryptedString(TypeDecorator):
    impl = String
    cache_ok = True

    def process_bind_param(self, value: Any, dialect) -> str | None:
        if value is None:
            return None
        return encryption_manager.encrypt(str(value))

    def process_result_value(self, value: Any, dialect) -> str | None:
        if value is None:
            return None
        return encryption_manager.decrypt(str(value))
