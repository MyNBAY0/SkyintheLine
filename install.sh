#!/usr/bin/env bash
# Skyline installer: copies the app to ~/.local/share/skyline, adds the
# `skyline` command and a desktop entry. No dependencies beyond Python 3.9+.
set -euo pipefail

REPO="MyNBAY0/SkyintheLine"
BRANCH="main"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
APP_DIR="$DATA_HOME/skyline"
BIN_DIR="$HOME/.local/bin"
DESKTOP_DIR="$DATA_HOME/applications"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

if ! command -v python3 >/dev/null 2>&1; then
  echo "Errore: python3 non trovato. Su Fedora: sudo dnf install python3" >&2
  exit 1
fi

# Local checkout when run from inside the repo, GitHub tarball otherwise.
SRC=""
if [[ -n "${BASH_SOURCE[0]:-}" && -f "$(dirname "${BASH_SOURCE[0]}")/skyline.py" ]]; then
  SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi
if [[ -n "$SRC" ]]; then
  mkdir -p "$TMP/app"
  cp -a "$SRC/." "$TMP/app/"
  rm -rf "$TMP/app/.git"
else
  echo "Scarico Skyline da GitHub..."
  curl -fsSL "https://github.com/$REPO/archive/refs/heads/$BRANCH.tar.gz" | tar -xz -C "$TMP"
  mv "$TMP"/SkyintheLine-* "$TMP/app"
fi

mkdir -p "$APP_DIR" "$BIN_DIR" "$DESKTOP_DIR"
cp -a "$TMP/app/." "$APP_DIR/"

cat > "$BIN_DIR/skyline" <<EOF
#!/usr/bin/env bash
exec python3 "$APP_DIR/skyline.py" "\$@"
EOF
chmod +x "$BIN_DIR/skyline"

cat > "$DESKTOP_DIR/skyline.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Skyline
Comment=Mod manager per Cities: Skylines II su Linux
Exec=$BIN_DIR/skyline
Icon=$APP_DIR/assets/icon.svg
Terminal=false
Categories=Game;Utility;
EOF

echo
echo "Skyline installato in: $APP_DIR"
echo "Comando: $BIN_DIR/skyline"
case ":$PATH:" in
  *":$BIN_DIR:"*) echo "Avvia con: skyline" ;;
  *) echo "Nota: $BIN_DIR non è nel PATH; aggiungilo o avvia con: $BIN_DIR/skyline" ;;
esac
echo "Prova la UI senza il gioco: skyline --demo"
