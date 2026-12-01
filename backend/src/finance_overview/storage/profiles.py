"""The separate sets of data: the real one and the demo."""

import os
from dataclasses import dataclass
from pathlib import Path

# The app runs from a source checkout. Data must never end up inside it.
REPOSITORY = Path(__file__).resolve().parents[4]


@dataclass(frozen=True)
class Profile:
    database: Path
    key_service: str


def user_data_home() -> Path:
    # The XDG specification says to ignore relative paths.
    configured = Path(os.environ.get("XDG_DATA_HOME", ""))
    if configured.is_absolute():
        return configured
    return Path.home() / ".local" / "share"


def real_profile() -> Profile:
    return Profile(
        database=user_data_home() / "finance-overview" / "finance-overview.sqlite3",
        key_service="finance-overview",
    )


def demo_profile() -> Profile:
    return Profile(
        database=user_data_home() / "finance-overview-demo" / "demo.sqlite3",
        key_service="finance-overview-demo",
    )
