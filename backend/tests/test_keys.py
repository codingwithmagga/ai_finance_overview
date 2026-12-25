import pytest
from keyring.errors import KeyringLocked, NoKeyringError

from finance_overview.storage import errors, keys

# Captured before the test suite replaces it with an in-memory stand-in.
SystemKeyStore = keys.SystemKeyStore


class Backend:
    def __init__(self, failure: Exception | None = None) -> None:
        self.failure = failure
        self.entries: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, username: str) -> str | None:
        if self.failure:
            raise self.failure
        return self.entries.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        if self.failure:
            raise self.failure
        self.entries[service, username] = password

    def delete_password(self, service: str, username: str) -> None:
        if self.failure:
            raise self.failure
        del self.entries[service, username]


def test_key_is_kept_under_the_documented_entry() -> None:
    backend = Backend()
    store = SystemKeyStore(backend)

    store.write("invented-service", "invented")

    assert backend.entries == {("invented-service", "database-key"): "invented"}
    assert store.read("invented-service") == "invented"


def test_paperless_token_is_kept_next_to_the_database_key() -> None:
    backend = Backend()
    store = SystemKeyStore(backend)
    store.write("invented-service", "invented-key")

    store.write_token("invented-service", "invented-token")

    assert backend.entries == {
        ("invented-service", "database-key"): "invented-key",
        ("invented-service", "paperless-token"): "invented-token",
    }
    assert store.read_token("invented-service") == "invented-token"
    store.delete_token("invented-service")
    assert store.read_token("invented-service") is None
    assert store.read("invented-service") == "invented-key"


def test_backup_passphrase_is_kept_next_to_the_database_key() -> None:
    backend = Backend()
    store = SystemKeyStore(backend)
    store.write("invented-service", "invented-key")

    store.write_passphrase("invented-service", "invented passphrase")

    assert backend.entries == {
        ("invented-service", "database-key"): "invented-key",
        ("invented-service", "backup-passphrase"): "invented passphrase",
    }
    assert store.read_passphrase("invented-service") == "invented passphrase"
    store.delete_passphrase("invented-service")
    store.delete_passphrase("invented-service")
    assert store.read_passphrase("invented-service") is None
    assert store.read("invented-service") == "invented-key"


def test_price_service_key_is_kept_next_to_the_database_key() -> None:
    backend = Backend()
    store = SystemKeyStore(backend)
    store.write("invented-service", "invented-key")

    store.write_price_key("invented-service", "invented-price-key")

    assert backend.entries == {
        ("invented-service", "database-key"): "invented-key",
        ("invented-service", "market-price-key"): "invented-price-key",
    }
    assert store.read_price_key("invented-service") == "invented-price-key"
    store.delete_price_key("invented-service")
    assert store.read_price_key("invented-service") is None
    assert store.read("invented-service") == "invented-key"


def test_deleting_a_missing_token_is_no_error() -> None:
    store = SystemKeyStore(Backend())

    store.delete_token("invented-service")

    assert store.read_token("invented-service") is None


# The last one stands for errors that the D-Bus libraries do not wrap.
@pytest.mark.parametrize(
    "failure", [NoKeyringError(), KeyringLocked(), RuntimeError("invented")]
)
def test_keyring_failures_become_one_clear_error(failure: Exception) -> None:
    store = SystemKeyStore(Backend(failure))

    with pytest.raises(errors.KeyringUnavailable):
        store.read("invented-service")
    with pytest.raises(errors.KeyringUnavailable):
        store.write("invented-service", "invented")
    with pytest.raises(errors.KeyringUnavailable):
        store.read_token("invented-service")
    with pytest.raises(errors.KeyringUnavailable):
        store.write_token("invented-service", "invented")
    with pytest.raises(errors.KeyringUnavailable):
        store.delete_token("invented-service")
    with pytest.raises(errors.KeyringUnavailable):
        store.read_passphrase("invented-service")
    with pytest.raises(errors.KeyringUnavailable):
        store.write_passphrase("invented-service", "invented")
    with pytest.raises(errors.KeyringUnavailable):
        store.delete_passphrase("invented-service")


def test_only_the_operating_system_keyring_is_used(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # An environment variable must not redirect the key to a plain text file.
    monkeypatch.setenv("PYTHON_KEYRING_BACKEND", "keyrings.alt.file.PlaintextKeyring")

    backend = SystemKeyStore().backend

    assert type(backend).__module__ == "keyring.backends.SecretService"
