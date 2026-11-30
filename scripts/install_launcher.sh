#!/usr/bin/env bash
# Add "Finanzübersicht" to the application menu and the desktop of this user.
# Run it again after moving the repository.
set -euo pipefail

repository="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
start="$repository/scripts/start.sh"
name=finanzen-uebersicht.desktop

# These characters would need escaping in the Exec line of a desktop entry.
case "$start" in
  *[\"\`\$\\%]*)
    echo "The repository path contains a character that is not supported:" >&2
    echo "  $repository" >&2
    exit 1
    ;;
esac

write_entry() {
  mkdir -p "$(dirname "$1")"
  cat >"$1" <<ENTRY
[Desktop Entry]
Type=Application
Name=Finanzübersicht
Comment=Lokale Finanzübersicht starten
Exec="$start"
Icon=x-office-spreadsheet
Terminal=true
Categories=Office;Finance;
ENTRY
  chmod 755 "$1"
  echo "Created $1"
}

write_entry "${XDG_DATA_HOME:-$HOME/.local/share}/applications/$name"

desktop="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
# xdg-user-dir answers with the home directory if there is no desktop folder.
if [ -d "$desktop" ] && [ "$desktop" != "$HOME" ]; then
  write_entry "$desktop/$name"
  # GNOME only starts desktop files that are marked as trusted.
  if ! gio set "$desktop/$name" metadata::trusted true 2>/dev/null; then
    echo "Right-click the desktop icon once and choose 'Allow Launching'."
  fi
fi
