import os
import subprocess
import time
from pathlib import Path
from shutil import copy

import pytest

REPOSITORY = Path(__file__).resolve().parents[2]


class Checkout:
    """A copy of the launcher scripts with stand-ins for npm and uv."""

    def __init__(self, root: Path) -> None:
        self.root = root / "check out"
        self.home = root / "home"
        self.log = root / "calls.log"
        for directory in ("scripts", "backend", "frontend/src"):
            (self.root / directory).mkdir(parents=True)
        for name in ("package.json", "package-lock.json", "index.html", "src/a.ts"):
            (self.root / "frontend" / name).write_text("invented")
        copy(REPOSITORY / "scripts" / "start.sh", self.root / "scripts")
        tools = self.home / ".local" / "bin"
        tools.mkdir(parents=True)
        self.tool(
            tools / "npm",
            """
            case "$*" in
              ci) mkdir -p node_modules && touch node_modules/.package-lock.json ;;
              "run build") mkdir -p dist && touch dist/index.html ;;
            esac
            """,
        )
        self.tool(tools / "uv", 'exit "${UV_EXIT:-0}"')

    def tool(self, path: Path, body: str) -> None:
        path.write_text(f'#!/bin/sh\necho "{path.name} $*" >> "{self.log}"\n{body}\n')
        path.chmod(0o755)

    def start(self, **environment: str) -> subprocess.CompletedProcess[str]:
        self.log.write_text("")
        return subprocess.run(
            ["bash", str(self.root / "scripts" / "start.sh")],
            env={"HOME": str(self.home), "PATH": "/usr/bin:/bin"} | environment,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def calls(self) -> list[str]:
        return self.log.read_text().splitlines()

    def change(self, name: str) -> None:
        later = time.time() + 60
        os.utime(self.root / "frontend" / name, (later, later))


LAUNCH = "uv run --locked finance-overview --open-browser"


@pytest.fixture
def checkout(tmp_path: Path) -> Checkout:
    return Checkout(tmp_path)


def test_first_start_installs_builds_and_launches(checkout: Checkout) -> None:
    result = checkout.start()

    assert result.returncode == 0, result.stderr
    assert checkout.calls() == ["npm ci", "npm run build", LAUNCH]


def test_unchanged_checkout_only_launches(checkout: Checkout) -> None:
    checkout.start()

    checkout.start()

    assert checkout.calls() == [LAUNCH]


def test_changed_source_rebuilds(checkout: Checkout) -> None:
    checkout.start()
    checkout.change("src/a.ts")

    checkout.start()

    assert checkout.calls() == ["npm run build", LAUNCH]


def test_changed_dependencies_are_installed(checkout: Checkout) -> None:
    checkout.start()
    checkout.change("package-lock.json")

    checkout.start()

    assert checkout.calls() == ["npm ci", "npm run build", LAUNCH]


def test_failed_build_does_not_launch(checkout: Checkout) -> None:
    checkout.tool(checkout.home / ".local" / "bin" / "npm", "exit 3")

    result = checkout.start()

    assert result.returncode == 3
    assert LAUNCH not in checkout.calls()
    assert "fehlgeschlagen" in result.stderr


def test_failure_of_the_app_is_reported(checkout: Checkout) -> None:
    result = checkout.start(UV_EXIT="1")

    assert result.returncode == 1
    assert "fehlgeschlagen" in result.stderr


def test_missing_tool_is_named(checkout: Checkout) -> None:
    (checkout.home / ".local" / "bin" / "uv").unlink()

    result = checkout.start()

    assert result.returncode != 0
    assert "uv" in result.stderr
    assert checkout.calls() == []


def test_loads_node_from_nvm(checkout: Checkout, tmp_path: Path) -> None:
    # Desktop launchers do not read the shell profile that normally loads nvm.
    nvm_bin = tmp_path / "nvm-bin"
    nvm_bin.mkdir()
    (checkout.home / ".local" / "bin" / "npm").rename(nvm_bin / "npm")
    (checkout.home / ".nvm").mkdir()
    (checkout.home / ".nvm" / "nvm.sh").write_text(f'PATH="{nvm_bin}:$PATH"\n')

    result = checkout.start()

    assert result.returncode == 0, result.stderr
    assert LAUNCH in checkout.calls()


def test_installer_creates_menu_and_desktop_entries(tmp_path: Path) -> None:
    home = tmp_path / "home"
    (home / "Desktop").mkdir(parents=True)

    result = subprocess.run(
        ["bash", str(REPOSITORY / "scripts" / "install_launcher.sh")],
        env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode == 0, result.stderr
    menu = home / ".local/share/applications/finanzen-uebersicht.desktop"
    desktop = home / "Desktop" / menu.name
    for entry in (menu, desktop):
        lines = entry.read_text().splitlines()
        assert "Name=Finanzübersicht" in lines
        assert "Terminal=true" in lines
        assert f'Exec="{REPOSITORY / "scripts" / "start.sh"}"' in lines
    assert os.access(desktop, os.X_OK)
