"""Settings that several modules share."""

from dataclasses import dataclass

# Deliberately not configurable: the app must never be reachable from a network.
HOST = "127.0.0.1"
# The names under which a browser on this computer may address the app.
LOCAL_HOST_NAMES = (HOST, "localhost")
DEFAULT_PORT = 8000
# A port of its own, so that a running demo is never taken for the real app.
DEMO_PORT = 8001
PORT_VARIABLE = "FINANCE_OVERVIEW_PORT"


@dataclass(frozen=True)
class ImportLimits:
    """Bounds for imported files, which are untrusted."""

    # One statement file, also inside an archive.
    max_file_bytes: int = 10 * 1024 * 1024
    max_archive_bytes: int = 10 * 1024 * 1024
    # All files of one archive together, unpacked.
    max_unpacked_bytes: int = 50 * 1024 * 1024
    max_archive_members: int = 1000
    # Many tiny XML elements need far more memory than their bytes.
    max_elements: int = 500_000
    max_depth: int = 50
    max_csv_rows: int = 100_000
    max_csv_columns: int = 200

    @property
    def max_request_bytes(self) -> int:
        """The largest request body: the largest upload as base64, and decisions."""
        encoded = 4 * ((max(self.max_file_bytes, self.max_archive_bytes) + 2) // 3)
        return encoded + 1024 * 1024


# How far apart the booking dates of the two sides of a transfer may be. Banks
# book on different days, and weekends and holidays add more.
TRANSFER_WINDOW_DAYS = 5
