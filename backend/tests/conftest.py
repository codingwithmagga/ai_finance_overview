from pathlib import Path

import pytest

from finance_overview.storage import keys


class MemoryKeyStore:
    """Stands in for the operating system keyring."""

    def __init__(self) -> None:
        self.entries: dict[str, str] = {}
        self.reads: list[str] = []
        self.tokens: dict[str, str] = {}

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


@pytest.fixture(autouse=True)
def data_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # No test may ever reach the owner's data directory.
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_DATA_HOME", str(home / "data"))
    return home / "data"


@pytest.fixture(autouse=True)
def key_store(monkeypatch: pytest.MonkeyPatch) -> MemoryKeyStore:
    # No test may ever reach the owner's keyring.
    store = MemoryKeyStore()
    monkeypatch.setattr(keys, "SystemKeyStore", lambda: store)
    return store
