"""Reading ZIP archives in memory, with bounded sizes."""

import io
import struct
import zipfile
import zlib
from collections.abc import Callable, Iterator

from finance_overview.config import ImportLimits
from finance_overview.statements import Location, Problem, StatementFileError

COMPRESSIONS = (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
ENCRYPTED_FLAG = 0x1
# What zipfile raises for broken input.
DAMAGE_ERRORS = (
    zipfile.BadZipFile,
    zlib.error,
    struct.error,
    EOFError,
    OSError,
    ValueError,
)


def is_archive(data: bytes) -> bool:
    return data.startswith(b"PK")


def read_members(
    data: bytes, suffix: str, limits: ImportLimits
) -> Iterator[tuple[int, bytes]]:
    """Yield the number and content of every file in the archive.

    All files must have the given suffix: nothing is left out silently. The whole
    directory is checked before the first file is unpacked.
    """
    if len(data) > limits.max_archive_bytes:
        raise StatementFileError(Problem.ARCHIVE_TOO_LARGE)
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except NotImplementedError:
        raise StatementFileError(Problem.UNSUPPORTED_ARCHIVE) from None
    except DAMAGE_ERRORS:
        raise StatementFileError(Problem.DAMAGED_ARCHIVE) from None
    with archive:
        for number, member in enumerate(_checked(archive, suffix, limits), start=1):
            yield number, _unpack(archive, member, number, limits)


def read_named(
    data: bytes, wanted: Callable[[str], bool], limits: ImportLimits
) -> dict[str, bytes]:
    """The content of the files with a wanted name; nothing is written to disk.

    The whole directory is checked, so that nothing hides among the other files.
    """
    if len(data) > limits.max_archive_bytes:
        raise StatementFileError(Problem.ARCHIVE_TOO_LARGE)
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except NotImplementedError:
        raise StatementFileError(Problem.UNSUPPORTED_ARCHIVE) from None
    except DAMAGE_ERRORS:
        raise StatementFileError(Problem.DAMAGED_ARCHIVE) from None
    with archive:
        checked = _checked(archive, "", limits)
        return {
            member.filename: _unpack(archive, member, number, limits)
            for number, member in enumerate(checked, start=1)
            if wanted(member.filename)
        }


def _checked(
    archive: zipfile.ZipFile, suffix: str, limits: ImportLimits
) -> list[zipfile.ZipInfo]:
    members = archive.infolist()
    if len(members) > limits.max_archive_members:
        raise StatementFileError(Problem.TOO_MANY_FILES)
    files = [m for m in members if not (m.is_dir() and m.file_size == 0)]
    if not files:
        raise StatementFileError(Problem.EMPTY_ARCHIVE)

    total = 0
    for number, member in enumerate(files, start=1):
        total += member.file_size
        if member.flag_bits & ENCRYPTED_FLAG:
            problem = Problem.ENCRYPTED_ARCHIVE
        elif (
            not member.filename.lower().endswith(suffix)
            or member.compress_type not in COMPRESSIONS
        ):
            problem = Problem.UNSUPPORTED_ARCHIVE
        elif member.file_size > limits.max_file_bytes:
            problem = Problem.FILE_TOO_LARGE
        elif total > limits.max_unpacked_bytes:
            problem = Problem.ARCHIVE_TOO_LARGE
        else:
            continue
        raise StatementFileError(problem, Location(file=number))
    return files


def _unpack(
    archive: zipfile.ZipFile,
    member: zipfile.ZipInfo,
    number: int,
    limits: ImportLimits,
) -> bytes:
    location = Location(file=number)
    try:
        with archive.open(member) as content:
            # zipfile stops at the size stated in the directory, which is checked
            # above, and fails if the checksum then does not match.
            return content.read(limits.max_file_bytes + 1)
    except NotImplementedError:
        raise StatementFileError(Problem.UNSUPPORTED_ARCHIVE, location) from None
    # The local header can demand a password although the directory did not.
    except RuntimeError:
        raise StatementFileError(Problem.ENCRYPTED_ARCHIVE, location) from None
    except DAMAGE_ERRORS:
        raise StatementFileError(Problem.DAMAGED_ARCHIVE, location) from None
