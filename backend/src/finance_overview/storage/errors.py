"""Reasons why the database cannot be used.

The messages are shown to the user in the terminal. They never contain a key or
stored data.
"""


class StorageError(Exception):
    message = "Die Datenbank konnte nicht geöffnet werden."

    def __init__(self) -> None:
        super().__init__(self.message)


class KeyringUnavailable(StorageError):
    message = (
        "Der Schlüsselbund des Betriebssystems ist nicht verfügbar. "
        "Bitte anmelden bzw. den Schlüsselbund entsperren und erneut starten."
    )


class KeyMissing(StorageError):
    message = (
        "Die Datenbank ist vorhanden, aber ihr Schlüssel fehlt im Schlüsselbund. "
        "Schlüssel wiederherstellen: siehe docs/development.md."
    )


class KeyInvalid(StorageError):
    message = (
        "Der Schlüssel im Schlüsselbund hat ein ungültiges Format. "
        "Schlüssel wiederherstellen: siehe docs/development.md."
    )


class DatabaseUnreadable(StorageError):
    message = (
        "Die Datenbank lässt sich nicht entschlüsseln: Der Schlüssel ist falsch "
        "oder die Datei ist beschädigt. Es wurde nichts verändert."
    )


class UnsafeLocation(StorageError):
    message = (
        "Der Datenordner wird nicht verwendet: Er liegt im Repository, ist eine "
        "Verknüpfung oder gehört einem anderen Benutzer."
    )


class SchemaTooNew(StorageError):
    message = (
        "Die Datenbank stammt von einer neueren Version der App. "
        "Bitte die App aktualisieren. Es wurde nichts verändert."
    )


class MigrationFailed(StorageError):
    message = (
        "Die Datenbank ließ sich nicht auf den neuen Stand bringen. "
        "Es wurde nichts verändert."
    )
