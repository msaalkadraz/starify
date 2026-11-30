#!/usr/bin/env bash
set -euo pipefail

PREFIX="${PREFIX:-$HOME/.local}"

for arg in "$@"; do
  case "$arg" in
    --prefix=*) PREFIX="${arg#*=}" ;;
    -h|--help)
      echo "Usage: ./uninstall.sh [--prefix=PATH]"
      exit 0
      ;;
    *) echo "Unknown option: $arg" >&2; exit 1 ;;
  esac
done

rm -rf "$PREFIX/share/starify-venv"
rm -f \
  "$PREFIX/bin/starify" \
  "$PREFIX/bin/starify-gui" \
  "$PREFIX/share/applications/starify.desktop" \
  "$PREFIX/share/icons/hicolor/scalable/apps/starify.svg"

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q "$PREFIX/share/applications" || true

echo "Uninstalled Starify from $PREFIX."
