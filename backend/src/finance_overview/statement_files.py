"""Read an uploaded file with the parser of its format."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from finance_overview.parsers import broker_csv, csv_statement, xlsx_statement
from finance_overview.parsers.camt052 import parse_camt052
from finance_overview.parsers.csv_profile import CsvProfile
from finance_overview.statements import ParseResult, Problem, StatementFileError

CSV_SUFFIX = ".csv"
SPREADSHEET_SUFFIX = xlsx_statement.SPREADSHEET_SUFFIX


class SourceFormat(StrEnum):
    CAMT052 = "camt.052"
    CSV = "csv"
    XLSX = "xlsx"


class ProfileProblem(StrEnum):
    # No saved profile has the header of the file.
    REQUIRED = "profile_required"
    # More than one does; the user has to choose.
    SEVERAL = "several_profiles"
    NOT_FOUND = "profile_not_found"


class ProfileUnresolved(Exception):
    def __init__(self, problem: ProfileProblem) -> None:
        self.problem = problem
        super().__init__(problem)


@dataclass(frozen=True)
class ReadFile:
    # A SourceFormat, or the key of a broker profile.
    source_format: str
    result: ParseResult
    # The CSV profile that read the file.
    profile_id: int | None = None
    profile: CsvProfile | None = None


def parse_with_profile(content: bytes, profile: CsvProfile) -> ParseResult:
    if profile.is_spreadsheet:
        return xlsx_statement.parse_xlsx(content, profile)
    return csv_statement.parse_csv(content, profile)


def read_statement_file(
    file_name: str,
    content: bytes,
    profiles: Mapping[int, CsvProfile],
    profile_id: int | None = None,
) -> ReadFile:
    """A file named ".csv" or ".xlsx" is read with a profile, every other one as
    camt.052.

    Only profiles of that kind of file count. Without a chosen profile exactly
    one has to have the header of the file.
    """
    name = file_name.lower()
    if name.endswith(SPREADSHEET_SUFFIX):
        source_format, spreadsheet = SourceFormat.XLSX, True
        matches = xlsx_statement.header_matches
    elif name.endswith(CSV_SUFFIX):
        source_format, spreadsheet = SourceFormat.CSV, False
        matches = csv_statement.header_matches
    else:
        return ReadFile(SourceFormat.CAMT052, parse_camt052(content))
    if not content.strip():
        raise StatementFileError(Problem.EMPTY_FILE)
    suitable = {
        id_: one for id_, one in profiles.items() if one.is_spreadsheet == spreadsheet
    }
    if profile_id is None:
        matching = [id_ for id_, one in suitable.items() if matches(content, one)]
        brokers = _matching_brokers(content) if not spreadsheet else []
        # A broker's header and a saved profile never decide between themselves.
        if len(matching) + len(brokers) != 1:
            problem = (
                ProfileProblem.SEVERAL
                if matching or brokers
                else ProfileProblem.REQUIRED
            )
            raise ProfileUnresolved(problem)
        if brokers:
            (broker,) = brokers
            result = broker_csv.parse_broker_csv(content, broker)
            return ReadFile(broker.key, result)
        (profile_id,) = matching
    profile = suitable.get(profile_id)
    if profile is None:
        raise ProfileUnresolved(ProfileProblem.NOT_FOUND)
    result = parse_with_profile(content, profile)
    return ReadFile(source_format, result, profile_id, profile)


def _matching_brokers(content: bytes) -> list[broker_csv.BrokerProfile]:
    return [
        broker
        for broker in broker_csv.BROKER_PROFILES
        if broker_csv.header_matches(content, broker)
    ]


# Exports of trades whose cash moves on another account of the user.
FORMATS_WITH_CASH_ELSEWHERE = frozenset(
    broker.key for broker in broker_csv.BROKER_PROFILES if broker.cash_elsewhere
)


def is_broker_format(source_format: str) -> bool:
    return any(source_format == broker.key for broker in broker_csv.BROKER_PROFILES)
