import subprocess
import sys
from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parents[2]
GUARD = REPOSITORY / "scripts" / "check_tracked_files.py"

BLOCKED = [
    "statement.csv",
    "export/STATEMENT.CSV",
    "camt052.xml",
    "statement.mt940",
    "statement.sta",
    "statement.pdf",
    "statements.zip",
    "statements.tar.gz",
    "overview.xlsx",
    "overview.ods",
    "finance.db",
    "finance.sqlite3",
    "finance.db-wal",
    "finance.db.bak",
    "ümsätze.csv",
    "backend/tests/statement.csv",
    "frontend/fixtures/statement.csv",
]

ALLOWED = [
    "README.md",
    "backend/src/database.py",
    "frontend/package.json",
    "backend/tests/fixtures/invented.csv",
    "backend/tests/fixtures/camt/invented.xml",
]


def git(repository: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=repository, check=True)


def track(repository: Path, name: str) -> None:
    path = repository / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("invented")
    git(repository, "add", "--force", "--", name)


def run_guard(directory: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(GUARD)], cwd=directory, capture_output=True, text=True
    )


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    git(tmp_path, "init", "--quiet")
    return tmp_path


@pytest.mark.parametrize("name", BLOCKED)
def test_rejects_tracked_private_file(repository: Path, name: str) -> None:
    track(repository, name)

    result = run_guard(repository)

    assert result.returncode == 1
    assert name in result.stderr


@pytest.mark.parametrize("name", ALLOWED)
def test_accepts_code_and_invented_fixtures(repository: Path, name: str) -> None:
    track(repository, name)

    assert run_guard(repository).returncode == 0


def test_checks_the_whole_repository_from_a_subdirectory(repository: Path) -> None:
    track(repository, "statement.csv")
    (repository / "sub").mkdir()

    assert run_guard(repository / "sub").returncode == 1


def test_ignores_untracked_files(repository: Path) -> None:
    (repository / "statement.csv").write_text("invented")

    assert run_guard(repository).returncode == 0


def test_fails_outside_a_repository(tmp_path: Path) -> None:
    assert run_guard(tmp_path).returncode != 0


def is_ignored(name: str) -> bool:
    result = subprocess.run(
        ["git", "check-ignore", "--quiet", "--no-index", "--", name], cwd=REPOSITORY
    )
    assert result.returncode in (0, 1)
    return result.returncode == 0


@pytest.mark.parametrize("name", BLOCKED)
def test_gitignore_covers_everything_the_guard_rejects(name: str) -> None:
    assert is_ignored(name)


@pytest.mark.parametrize("name", ALLOWED)
def test_gitignore_keeps_code_and_invented_fixtures(name: str) -> None:
    assert not is_ignored(name)
