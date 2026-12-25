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
# The API token of an optional Paperless-ngx instance, under the same service as
# the database key, so that the demo never reads the real one.
TOKEN_ENTRY_NAME = "paperless-token"  # noqa: S105 (the entry name, no token)
# The passphrase of automatic backups, which run without the user.
PASSPHRASE_ENTRY_NAME = "backup-passphrase"  # noqa: S105 (the entry name)
# The key of the optional market price service.
PRICE_KEY_ENTRY_NAME = "market-price-key"


class KeyStore(Protocol):
    def read(self, service: str) -> str | None: ...

    def write(self, service: str, key: str) -> None: ...


class TokenStore(Protocol):
    def read_token(self, service: str) -> str | None: ...

    def write_token(self, service: str, token: str) -> None: ...

    def delete_token(self, service: str) -> None: ...


class PassphraseStore(Protocol):
    def read_passphrase(self, service: str) -> str | None: ...

    def write_passphrase(self, service: str, passphrase: str) -> None: ...

    def delete_passphrase(self, service: str) -> None: ...


class PriceKeyStore(Protocol):
    def read_price_key(self, service: str) -> str | None: ...

    def write_price_key(self, service: str, key: str) -> None: ...

    def delete_price_key(self, service: str) -> None: ...


def generate_key() -> str:
    return secrets.token_hex(KEY_BYTES)


class SystemKeyStore:
    """The Secret Service keyring of the desktop, such as GNOME Keyring."""

    def __init__(self, backend: KeyringBackend | None = None) -> None:
        # Chosen explicitly: keyring's automatic choice can be redirected to a
        # backend that stores the key unencrypted.
        self.backend = backend or SecretService.Keyring()

    def read(self, service: str) -> str | None:
        return self._get(service, ENTRY_NAME)

    def write(self, service: str, key: str) -> None:
        self._set(service, ENTRY_NAME, key)

    def read_token(self, service: str) -> str | None:
        return self._get(service, TOKEN_ENTRY_NAME)

    def write_token(self, service: str, token: str) -> None:
        self._set(service, TOKEN_ENTRY_NAME, token)

    def delete_token(self, service: str) -> None:
        self._delete(service, TOKEN_ENTRY_NAME)

    def read_passphrase(self, service: str) -> str | None:
        return self._get(service, PASSPHRASE_ENTRY_NAME)

    def write_passphrase(self, service: str, passphrase: str) -> None:
        self._set(service, PASSPHRASE_ENTRY_NAME, passphrase)

    def delete_passphrase(self, service: str) -> None:
        self._delete(service, PASSPHRASE_ENTRY_NAME)

    def read_price_key(self, service: str) -> str | None:
        return self._get(service, PRICE_KEY_ENTRY_NAME)

    def write_price_key(self, service: str, key: str) -> None:
        self._set(service, PRICE_KEY_ENTRY_NAME, key)

    def delete_price_key(self, service: str) -> None:
        self._delete(service, PRICE_KEY_ENTRY_NAME)

    def _delete(self, service: str, entry: str) -> None:
        # Deleting a missing entry raises an error, which is no failure here.
        if self._get(service, entry) is None:
            return
        try:
            self.backend.delete_password(service, entry)
        except Exception as error:
            raise KeyringUnavailable from error

    def _get(self, service: str, entry: str) -> str | None:
        try:
            return self.backend.get_password(service, entry)
        # The D-Bus libraries raise errors that keyring does not wrap.
        except Exception as error:
            raise KeyringUnavailable from error

    def _set(self, service: str, entry: str, secret: str) -> None:
        try:
            self.backend.set_password(service, entry, secret)
        except Exception as error:
            raise KeyringUnavailable from error
