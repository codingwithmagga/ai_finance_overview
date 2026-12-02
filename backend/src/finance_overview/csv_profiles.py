"""Set up, list, and delete the profiles of CSV exports."""

from collections.abc import Iterable
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Path, Response
from pydantic import BaseModel, ConfigDict

from finance_overview.accounts import MAX_ID, AccountName, DatabaseSession
from finance_overview.parsers import csv_statement, xlsx_statement
from finance_overview.parsers.csv_profile import CsvProfile, Delimiter, Encoding
from finance_overview.profile_store import read_profile
from finance_overview.statement_files import parse_with_profile
from finance_overview.storage.models import CsvProfileRecord
from finance_overview.uploads import FileContent, invalid_file_errors

ProfileId = Annotated[int, Path(ge=1, le=MAX_ID)]


class ProfileCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: AccountName
    profile: CsvProfile
    # The file that the profile was set up with. It has to be readable with it.
    content: FileContent


class ProfileView(BaseModel):
    id: int
    name: str
    profile: CsvProfile


class InspectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: FileContent
    # Left out to get a suggestion.
    encoding: Encoding | None = None
    delimiter: Delimiter | None = None
    # A spreadsheet: the sheet to show. Left out for the first one.
    sheet: str | None = None


class SampleRow(BaseModel):
    line: int
    fields: list[str]


class Inspection(BaseModel):
    # Both are null for a spreadsheet, which names its sheets instead.
    encoding: Encoding | None
    delimiter: Delimiter | None
    sheets: list[str]
    sheet: str | None
    rows: list[SampleRow]


router = APIRouter(prefix="/csv")


@router.get("/profiles")
def list_profiles(session: DatabaseSession) -> list[ProfileView]:
    """In the order of their creation."""
    query = sa.select(CsvProfileRecord).order_by(CsvProfileRecord.id)
    return [_view(record) for record in session.scalars(query)]


@router.post("/profiles", status_code=201)
def create_profile(data: ProfileCreate, session: DatabaseSession) -> ProfileView:
    with invalid_file_errors():
        parse_with_profile(data.content, data.profile)
    record = CsvProfileRecord(name=data.name, definition=data.profile.model_dump_json())
    session.add(record)
    session.commit()
    return _view(record)


@router.delete("/profiles/{profile_id}", status_code=204)
def delete_profile(profile_id: ProfileId, session: DatabaseSession) -> Response:
    """Imports do not refer to profiles, so they stay as they are."""
    record = session.get(CsvProfileRecord, profile_id)
    if record is None:
        raise HTTPException(404, "profile_not_found")
    session.delete(record)
    session.commit()
    return Response(status_code=204)


@router.post("/inspect")
def inspect_file(data: InspectRequest) -> Inspection:
    with invalid_file_errors():
        if xlsx_statement.is_spreadsheet(data.content):
            return _inspect_spreadsheet(data)
        found = csv_statement.sample(data.content, data.encoding, data.delimiter)
    return Inspection(
        encoding=found.encoding,
        delimiter=found.delimiter,
        sheets=[],
        sheet=None,
        rows=_sample_rows(found.rows),
    )


def _inspect_spreadsheet(data: InspectRequest) -> Inspection:
    found = xlsx_statement.sample(data.content, data.sheet)
    return Inspection(
        encoding=None,
        delimiter=None,
        sheets=list(found.sheets),
        sheet=found.sheet,
        rows=_sample_rows(found.rows),
    )


def _sample_rows(rows: Iterable[csv_statement.Row]) -> list[SampleRow]:
    return [SampleRow(line=row.line, fields=list(row.fields)) for row in rows]


def _view(record: CsvProfileRecord) -> ProfileView:
    return ProfileView(id=record.id, name=record.name, profile=read_profile(record))
