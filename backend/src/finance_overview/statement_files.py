"""Read an uploaded file with the parser of its format."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from finance_overview.parsers.camt052 import parse_camt052
from finance_overview.parsers.csv_profile import CsvProfile
from finance_overview.parsers.csv_statement import header_matches, parse_csv
from finance_overview.statements import ParseResult, Problem, StatementFileError

CSV_SUFFIX = ".csv"


class SourceFormat(StrEnum):
    CAMT052 = "camt.052"
    CSV = "csv"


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
    source_format: SourceFormat
    result: ParseResult
    # The CSV profile that read the file.
    profile_id: int | None = None
    profile: CsvProfile | None = None


def read_statement_file(
    file_name: str,
    content: bytes,
    profiles: Mapping[int, CsvProfile],
    profile_id: int | None = None,
) -> ReadFile:
    """A file named ".csv" is read with a profile, every other one as camt.052.

    Without a chosen profile exactly one has to have the header of the file.
    """
    if not file_name.lower().endswith(CSV_SUFFIX):
        return ReadFile(SourceFormat.CAMT052, parse_camt052(content))
    if not content.strip():
        raise StatementFileError(Problem.EMPTY_FILE)
    if profile_id is None:
        matching = [
            id_ for id_, one in profiles.items() if header_matches(content, one)
        ]
        if len(matching) != 1:
            problem = ProfileProblem.SEVERAL if matching else ProfileProblem.REQUIRED
            raise ProfileUnresolved(problem)
        (profile_id,) = matching
    profile = profiles.get(profile_id)
    if profile is None:
        raise ProfileUnresolved(ProfileProblem.NOT_FOUND)
    result = parse_csv(content, profile)
    return ReadFile(SourceFormat.CSV, result, profile_id, profile)
