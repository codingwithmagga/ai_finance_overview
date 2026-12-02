"""The CSV profiles that the database holds."""

import sqlalchemy as sa
from sqlalchemy.orm import Session

from finance_overview.parsers.csv_profile import CsvProfile
from finance_overview.storage.models import CsvProfileRecord


def read_profile(record: CsvProfileRecord) -> CsvProfile:
    return CsvProfile.model_validate_json(record.definition)


def load_profiles(session: Session) -> dict[int, CsvProfile]:
    """All saved profiles by ID."""
    records = session.scalars(sa.select(CsvProfileRecord))
    return {record.id: read_profile(record) for record in records}
