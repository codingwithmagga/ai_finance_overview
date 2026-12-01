"""The database key and the keyring that holds it."""

import re
import secrets
from typing import Protocol

from keyring.backend import KeyringBackend
from keyring.backends import SecretService

from finance_overview.storage.errors import KeyringUnavailable

KEY_BYTES = 32
KEY_PATTERN = re.compile(f"[0-9a-f]{{{2 * KEY_BYTES}}}")
ENTRY_NAME = "database-key"


class KeyStore(Protocol):
    def read(self, service: str) -> str | None: ...

    def write(self, service: str, key: str) -> None: ...


def generate_key() -> str:
    return secrets.token_hex(KEY_BYTES)


class SystemKeyStore:
    """The Secret Service keyring of the desktop, such as GNOME Keyring."""

    def __init__(self, backend: KeyringBackend | None = None) -> None:
        # Chosen explicitly: keyring's automatic choice can be redirected to a
        # backend that stores the key unencrypted.
        self.backend = backend or SecretService.Keyring()

    def read(self, service: str) -> str | None:
        try:
            return self.backend.get_password(service, ENTRY_NAME)
        # The D-Bus libraries raise errors that keyring does not wrap.
        except Exception as error:
            raise KeyringUnavailable from error

    def write(self, service: str, key: str) -> None:
        try:
            self.backend.set_password(service, ENTRY_NAME, key)
        except Exception as error:
            raise KeyringUnavailable from error
