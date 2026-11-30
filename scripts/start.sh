#!/usr/bin/env bash
# Build the frontend if it is outdated, start the app, and open the browser.
# Used by the desktop entry that install_launcher.sh creates.
set -eo pipefail

repository="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"

# Keep the terminal window open so that an error can be read.
report_failure() {
  status=$?
  # 130: stopped with Ctrl+C.
  if [ "$status" -ne 0 ] && [ "$status" -ne 130 ]; then
    echo >&2
    echo "Der Start ist fehlgeschlagen (Fehlercode $status)." >&2
    if [ -t 0 ]; then
      read -r -p "Zum Schließen die Eingabetaste drücken. " || true
    fi
  fi
}
trap report_failure EXIT

# Desktop launchers do not read the shell profile, so find the tools here.
export PATH="$HOME/.local/bin:$PATH"
nvm_script="${NVM_DIR:-$HOME/.nvm}/nvm.sh"
if [ -s "$nvm_script" ]; then
  # nvm.sh may return a non-zero status although it loaded correctly.
  . "$nvm_script" || true
fi
set -u

for tool in uv npm; do
  if ! command -v "$tool" >/dev/null; then
    echo "'$tool' wurde nicht gefunden. Siehe README, Abschnitt Requirements." >&2
    exit 127
  fi
done

cd "$repository/frontend"

installed=node_modules/.package-lock.json
if [ ! -f "$installed" ] || [ package-lock.json -nt "$installed" ]; then
  echo "Installiere Frontend-Pakete …"
  npm ci
fi

# Everything the build reads. Directories reveal deleted files.
sources=(src index.html package.json package-lock.json)
for config in vite.config.ts tsconfig*.json; do
  if [ -e "$config" ]; then sources+=("$config"); fi
done
if [ ! -f dist/index.html ] ||
  [ -n "$(find "${sources[@]}" "$installed" -newer dist/index.html -print -quit)" ]; then
  echo "Baue die Oberfläche …"
  npm run build
fi

cd "$repository/backend"
echo "Starte die Finanzübersicht. Zum Beenden dieses Fenster schließen."
uv run --locked finance-overview --open-browser
