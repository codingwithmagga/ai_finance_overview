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
