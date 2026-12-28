from pathlib import Path

import pytest

from finance_overview import local_model_client, price_client
from finance_overview.storage import keys
from finance_overview.storage.errors import KeyringUnavailable


class MemoryKeyStore:
    """Stands in for the operating system keyring."""

    def __init__(self) -> None:
        self.entries: dict[str, str] = {}
        self.reads: list[str] = []
        self.tokens: dict[str, str] = {}
        self.passphrases: dict[str, str] = {}
        self.price_keys: dict[str, str] = {}
        # Set to make every access fail, as with a locked or missing keyring.
        self.unavailable = False

    def read(self, service: str) -> str | None:
        self.reads.append(service)
        return self.entries.get(service)

    def write(self, service: str, key: str) -> None:
        self.entries[service] = key

    def read_token(self, service: str) -> str | None:
        return self.tokens.get(service)

    def write_token(self, service: str, token: str) -> None:
        self.tokens[service] = token

    def delete_token(self, service: str) -> None:
        self.tokens.pop(service, None)

    def read_passphrase(self, service: str) -> str | None:
        self._check()
        return self.passphrases.get(service)

    def write_passphrase(self, service: str, passphrase: str) -> None:
        self._check()
        self.passphrases[service] = passphrase

    def delete_passphrase(self, service: str) -> None:
        self._check()
        self.passphrases.pop(service, None)

    def read_price_key(self, service: str) -> str | None:
        self._check()
        return self.price_keys.get(service)

    def write_price_key(self, service: str, key: str) -> None:
        self._check()
        self.price_keys[service] = key

    def delete_price_key(self, service: str) -> None:
        self._check()
        self.price_keys.pop(service, None)

    def _check(self) -> None:
        if self.unavailable:
            raise KeyringUnavailable


@pytest.fixture(autouse=True)
def data_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # No test may ever reach the owner's data directory.
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_DATA_HOME", str(home / "data"))
    return home / "data"


@pytest.fixture(autouse=True)
def no_price_service(monkeypatch: pytest.MonkeyPatch) -> None:
    # No test may ever reach the real price service.
    def refuse() -> None:
        raise AssertionError("A test tried to reach the price service")

    monkeypatch.setattr(price_client, "connect", refuse)


@pytest.fixture(autouse=True)
def no_local_model(monkeypatch: pytest.MonkeyPatch) -> None:
    # No test may ever reach the owner's Ollama.
    def refuse(timeout: float) -> None:
        raise AssertionError("A test tried to reach the local model")

    monkeypatch.setattr(local_model_client, "connect", refuse)


@pytest.fixture(autouse=True)
def key_store(monkeypatch: pytest.MonkeyPatch) -> MemoryKeyStore:
    # No test may ever reach the owner's keyring.
    store = MemoryKeyStore()
    monkeypatch.setattr(keys, "SystemKeyStore", lambda: store)
    return store
