#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PREFIX="${PREFIX:-$HOME/.local}"
WITH_GUI=1

for arg in "$@"; do
  case "$arg" in
    --prefix=*) PREFIX="${arg#*=}" ;;
    --cli-only) WITH_GUI=0 ;;
    -h|--help)
      cat <<'EOF'
Usage: ./install.sh [OPTIONS]

Install Starify CLI (`starify`) and Studio GUI (`starify-gui`) into an
isolated virtual environment and expose launchers in ~/.local/bin.

Options:
  --prefix=PATH   Install prefix (default: ~/.local)
  --cli-only      Install CLI only (Pillow without PyQt5)
  -h, --help      Show this help
EOF
      exit 0
      ;;
    *) echo "Unknown option: $arg" >&2; exit 1 ;;
  esac
done

command -v python3 >/dev/null 2>&1 || {
  echo "Error: python3 is required." >&2
  exit 1
}

VENV_DIR="$PREFIX/share/starify-venv"
BIN_DIR="$PREFIX/bin"
APP_DIR="$PREFIX/share/applications"
ICON_DIR="$PREFIX/share/icons/hicolor/scalable/apps"

echo "==> Creating virtual environment in $VENV_DIR..."
mkdir -p "$PREFIX/share" "$BIN_DIR"
python3 -m venv "$VENV_DIR"
"$VENV_DIR/bin/pip" install --upgrade pip >/dev/null

if [[ "$WITH_GUI" -eq 1 ]]; then
  echo "==> Installing starify[gui] (Pillow + PyQt5)..."
  "$VENV_DIR/bin/pip" install -q "$SCRIPT_DIR[gui]"
else
  echo "==> Installing starify CLI (Pillow)..."
  "$VENV_DIR/bin/pip" install -q "$SCRIPT_DIR"
fi

ln -sf "$VENV_DIR/bin/starify" "$BIN_DIR/starify"

if [[ "$WITH_GUI" -eq 1 ]]; then
  ln -sf "$VENV_DIR/bin/starify-gui" "$BIN_DIR/starify-gui"
  mkdir -p "$APP_DIR" "$ICON_DIR"
  cp "$SCRIPT_DIR/starify.svg" "$ICON_DIR/starify.svg"
  sed "s|@BINDIR@|$BIN_DIR|g" "$SCRIPT_DIR/starify.desktop.in" > "$APP_DIR/starify.desktop"
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q "$APP_DIR" || true
  command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t -f "$PREFIX/share/icons/hicolor" || true
fi

cat <<EOF

Starify installed successfully!
  CLI: $BIN_DIR/starify
EOF
if [[ "$WITH_GUI" -eq 1 ]]; then
  echo "  GUI: $BIN_DIR/starify-gui"
  echo "  App: $APP_DIR/starify.desktop"
fi
echo ""
echo "Make sure $BIN_DIR is in your PATH."
