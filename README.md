# Starify

Convert any photo (or folder of photos) into a recognizable white-dot starfield pattern, with both a fast CLI (`starify`) and an interactive PyQt5 GUI (`starify-gui`) for tuning contour depth, star density, spacing, glow, and twinkle flares.

## Features

- **Contour-preserving star placement**: Balances luminance and edge maps so faces, hairlines, and silhouettes stay recognizable.
- **Interactive Studio GUI (`starify-gui`)**: Live sliders, drag-and-drop image loading, side-by-side original comparison, and full-resolution PNG/JPEG export.
- **Batch CLI (`starify`)**: Process single images or entire folders from the terminal.

---

## Install (Recommended — Any Linux Distro)

```bash
git clone https://github.com/msaalkadraz/starify.git
cd starify
chmod +x install.sh uninstall.sh
./install.sh
```

This creates an isolated virtual environment at `~/.local/share/starify-venv`, links `starify` and `starify-gui` into `~/.local/bin`, and installs a desktop launcher (`Starify Studio`).

Options:
- `./install.sh --cli-only` — install only the CLI (`Pillow`, no `PyQt5`)
- `./install.sh --prefix=/usr/local` — install into a custom prefix

### Alternative: `pipx`

```bash
pipx install ".[gui]"
```

### Alternative: Direct `pip` (inside your own virtualenv)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install ".[gui]"
```

---

## Usage

### Studio GUI

```bash
starify        # opens GUI when run with no arguments
# or:
starify-gui
# or open a photo directly:
starify-gui photo.jpg
```

### Command Line

```bash
# Convert a single photo (writes photo_stars.png)
starify photo.jpg

# Specify output path
starify input.jpg -o output_stars.png

# Batch convert a folder
starify path/to/photos/

# Tune parameters
starify portrait.jpg --edge-weight 0.85 --density 1.2 --glow 0.5
```

## Uninstall

```bash
./uninstall.sh
```
