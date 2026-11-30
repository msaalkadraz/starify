#!/usr/bin/env python3
"""Interactive PyQt5 GUI for tuning contour depth and saving starfield photos (JPG/PNG)."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from PIL import Image
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QImage, QPixmap
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from starify import _load_rgb_flattened, generate_star_image, save_star_image


def pil_to_pixmap(img: Image.Image) -> QPixmap:
    """Convert an RGB PIL Image cleanly to a QPixmap."""
    rgb = img.convert("RGB")
    data = rgb.tobytes("raw", "RGB")
    qimg = QImage(data, rgb.width, rgb.height, rgb.width * 3, QImage.Format_RGB888)
    return QPixmap.fromImage(qimg.copy())


class SliderControl(QWidget):
    """Labeled horizontal slider with live formatted value readout."""

    def __init__(
        self,
        title: str,
        min_val: int,
        max_val: int,
        default_val: int,
        scale: float = 1.0,
        fmt: str = "{:.2f}",
        hint: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.scale = scale
        self.fmt = fmt

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(3)

        top = QHBoxLayout()
        lbl_title = QLabel(title)
        lbl_title.setFont(QFont("Sans", 9, QFont.Bold))
        lbl_title.setStyleSheet("color: #E2E8F0;")

        self.lbl_val = QLabel()
        self.lbl_val.setFont(QFont("Monospace", 9, QFont.Bold))
        self.lbl_val.setStyleSheet("color: #38BDF8;")

        top.addWidget(lbl_title)
        top.addStretch(1)
        top.addWidget(self.lbl_val)
        layout.addLayout(top)

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(min_val, max_val)
        self.slider.setValue(default_val)
        self.slider.valueChanged.connect(self._update_label)
        layout.addWidget(self.slider)

        if hint:
            lbl_hint = QLabel(hint)
            lbl_hint.setFont(QFont("Sans", 8))
            lbl_hint.setStyleSheet("color: #64748B;")
            lbl_hint.setWordWrap(True)
            layout.addWidget(lbl_hint)

        self._update_label(default_val)

    def _update_label(self, raw_val: int) -> None:
        self.lbl_val.setText(self.fmt.format(raw_val * self.scale))

    def value(self) -> float:
        return self.slider.value() * self.scale

    def set_raw(self, raw_val: int) -> None:
        self.slider.setValue(raw_val)


class StarifyWindow(QMainWindow):
    """GUI studio to adjust contour depth and save JPG/PNG starfield images."""

    def __init__(self, initial_path: Path | None = None) -> None:
        super().__init__()
        self.setWindowTitle("Starify Studio — Contour & Starfield Photo Converter")
        self.setAcceptDrops(True)
        self.setStyleSheet("background-color: #05070B; color: #E2E8F0;")

        self.current_path: Path | None = None
        self.source_full: Image.Image | None = None
        self.source_preview: Image.Image | None = None
        self.rendered_preview: Image.Image | None = None
        self.orig_pixmap: QPixmap | None = None
        self.star_pixmap: QPixmap | None = None

        self.debounce_timer = QTimer(self)
        self.debounce_timer.setSingleShot(True)
        self.debounce_timer.timeout.connect(self._render_preview)

        self._build_ui()

        if initial_path is not None and initial_path.is_file():
            self.load_photo(initial_path)
        else:
            default_sample = Path("a.jpg")
            if default_sample.is_file():
                self.load_photo(default_sample)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(12)

        # Left preview area (supports side-by-side compare)
        preview_box = QFrame()
        preview_box.setStyleSheet(
            "QFrame { background-color: #020308; border: 1px solid #1E293B; border-radius: 8px; }"
        )
        pv_layout = QHBoxLayout(preview_box)
        pv_layout.setContentsMargins(8, 8, 8, 8)
        pv_layout.setSpacing(8)

        self.lbl_orig = QLabel("Original Photo")
        self.lbl_orig.setAlignment(Qt.AlignCenter)
        self.lbl_orig.setMinimumSize(320, 420)
        self.lbl_orig.setVisible(False)

        self.lbl_star = QLabel("Open a JPG or PNG photo\n(or drag & drop one here)")
        self.lbl_star.setAlignment(Qt.AlignCenter)
        self.lbl_star.setFont(QFont("Sans", 12))
        self.lbl_star.setStyleSheet("color: #64748B; border: none;")
        self.lbl_star.setMinimumSize(620, 480)

        pv_layout.addWidget(self.lbl_orig, stretch=1)
        pv_layout.addWidget(self.lbl_star, stretch=1)
        root.addWidget(preview_box, stretch=3)

        # Right control panel
        side = QFrame()
        side.setFixedWidth(330)
        side.setStyleSheet(
            "QFrame { background-color: #0B0F17; border: 1px solid #1E293B; border-radius: 8px; }"
            "QLabel { border: none; background: transparent; }"
            "QPushButton { background-color: #111827; border: 1px solid #334155; "
            "border-radius: 6px; padding: 8px 10px; color: #F8FAFC; font-weight: bold; }"
            "QPushButton:hover { background-color: #1E293B; border-color: #38BDF8; }"
            "QPushButton:disabled { color: #475569; border-color: #1E293B; }"
            "QCheckBox { color: #E2E8F0; spacing: 6px; }"
        )
        sv = QVBoxLayout(side)
        sv.setContentsMargins(14, 14, 14, 14)
        sv.setSpacing(10)

        header = QLabel("STARIFY CONTOUR STUDIO")
        header.setFont(QFont("Monospace", 11, QFont.Bold))
        header.setStyleSheet("color: #FACC15;")
        sv.addWidget(header)

        # Open / Save buttons
        file_row = QHBoxLayout()
        self.btn_open = QPushButton("Open JPG / PNG")
        self.btn_open.clicked.connect(self._open_dialog)
        self.btn_save = QPushButton("Save Result...")
        self.btn_save.setEnabled(False)
        self.btn_save.setStyleSheet(
            "QPushButton { background-color: #0E7490; border-color: #22D3EE; }"
            "QPushButton:hover { background-color: #0891B2; }"
            "QPushButton:disabled { background-color: #111827; border-color: #1E293B; color: #475569; }"
        )
        self.btn_save.clicked.connect(self._save_dialog)
        file_row.addWidget(self.btn_open)
        file_row.addWidget(self.btn_save)
        sv.addLayout(file_row)

        self.lbl_file = QLabel("No photo loaded")
        self.lbl_file.setFont(QFont("Monospace", 8))
        self.lbl_file.setStyleSheet("color: #94A3B8;")
        self.lbl_file.setWordWrap(True)
        sv.addWidget(self.lbl_file)

        # Sliders
        self.ctrl_contour = SliderControl(
            "Contour Depth",
            min_val=0,
            max_val=150,
            default_val=65,
            scale=0.01,
            hint="Controls how strongly edges, facial lines, and silhouettes form star outlines.",
        )
        self.ctrl_density = SliderControl(
            "Star Density",
            min_val=25,
            max_val=180,
            default_val=100,
            scale=0.01,
            hint="Overall number of white dot stars across the image.",
        )
        self.ctrl_cell = SliderControl(
            "Dot Spacing (Detail)",
            min_val=3,
            max_val=9,
            default_val=4,
            scale=1.0,
            fmt="{:.0f} px",
            hint="Smaller spacing captures finer shapes; larger gives sparser stars.",
        )
        self.ctrl_glow = SliderControl(
            "Star Glow",
            min_val=0,
            max_val=120,
            default_val=42,
            scale=0.01,
        )
        self.ctrl_dust = SliderControl(
            "Background Star Dust",
            min_val=0,
            max_val=60,
            default_val=15,
            scale=0.001,
            fmt="{:.3f}",
        )

        for ctrl in (
            self.ctrl_contour,
            self.ctrl_density,
            self.ctrl_cell,
            self.ctrl_glow,
            self.ctrl_dust,
        ):
            ctrl.slider.valueChanged.connect(self._schedule_render)
            sv.addWidget(ctrl)

        self.chk_twinkle = QCheckBox("4-Point Star Twinkle Flares")
        self.chk_twinkle.setChecked(True)
        self.chk_twinkle.toggled.connect(self._schedule_render)
        sv.addWidget(self.chk_twinkle)

        self.chk_compare = QCheckBox("Show Original Side-by-Side")
        self.chk_compare.setChecked(False)
        self.chk_compare.toggled.connect(self._toggle_compare)
        sv.addWidget(self.chk_compare)

        btn_reset = QPushButton("Reset Sliders")
        btn_reset.clicked.connect(self._reset_sliders)
        sv.addWidget(btn_reset)

        sv.addStretch(1)
        root.addWidget(side)

    def _schedule_render(self) -> None:
        if self.source_preview is not None:
            self.debounce_timer.start(90)

    def _toggle_compare(self, checked: bool) -> None:
        self.lbl_orig.setVisible(checked)
        self._refresh_pixmaps()

    def _reset_sliders(self) -> None:
        self.ctrl_contour.set_raw(65)
        self.ctrl_density.set_raw(100)
        self.ctrl_cell.set_raw(4)
        self.ctrl_glow.set_raw(42)
        self.ctrl_dust.set_raw(15)
        self.chk_twinkle.setChecked(True)
        self._schedule_render()

    def load_photo(self, path: Path) -> None:
        try:
            full = _load_rgb_flattened(path)
        except Exception as exc:
            QMessageBox.critical(self, "Failed to Open Image", f"Could not open {path}:\n{exc}")
            return

        self.current_path = path
        self.source_full = full

        # Keep fast preview copy up to 960px wide so slider changes feel instant
        if full.width > 960:
            ratio = 960.0 / float(full.width)
            self.source_preview = full.resize(
                (960, max(1, int(full.height * ratio))), Image.Resampling.LANCZOS
            )
        else:
            self.source_preview = full

        self.orig_pixmap = pil_to_pixmap(self.source_preview)
        self.btn_save.setEnabled(True)
        self.lbl_file.setText(f"{path.name} ({full.width}x{full.height})")
        self._render_preview()

    def _current_params(self) -> dict:
        return {
            "cell_size": int(self.ctrl_cell.value()),
            "density": float(self.ctrl_density.value()),
            "edge_weight": float(self.ctrl_contour.value()),
            "bg_stars": float(self.ctrl_dust.value()),
            "glow": float(self.ctrl_glow.value()),
            "twinkle": self.chk_twinkle.isChecked(),
        }

    def _render_preview(self) -> None:
        if self.source_preview is None:
            return
        params = self._current_params()
        self.rendered_preview = generate_star_image(
            self.source_preview,
            max_width=0,
            seed=42,
            **params,
        )
        self.star_pixmap = pil_to_pixmap(self.rendered_preview)
        self._refresh_pixmaps()
        self.statusBar().showMessage(
            f"Contour Depth: {params['edge_weight']:.2f} | Density: {params['density']:.2f}",
            2000,
        )

    def _refresh_pixmaps(self) -> None:
        if self.star_pixmap is not None:
            scaled = self.star_pixmap.scaled(
                self.lbl_star.size(),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation,
            )
            self.lbl_star.setPixmap(scaled)
        if self.orig_pixmap is not None and self.lbl_orig.isVisible():
            scaled_o = self.orig_pixmap.scaled(
                self.lbl_orig.size(),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation,
            )
            self.lbl_orig.setPixmap(scaled_o)

    def _open_dialog(self) -> None:
        start_dir = str(self.current_path.parent) if self.current_path else str(Path.cwd())
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Open Photo (JPG / PNG)",
            start_dir,
            "Images (*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff);;All Files (*)",
        )
        if file_path:
            self.load_photo(Path(file_path))

    def _save_dialog(self) -> None:
        if self.source_full is None or self.current_path is None:
            return

        suggested = self.current_path.with_name(f"{self.current_path.stem}_stars.png")
        out_str, selected_filter = QFileDialog.getSaveFileName(
            self,
            "Save Starfield Image (PNG or JPG)",
            str(suggested),
            "PNG Image (*.png);;JPEG Image (*.jpg *.jpeg)",
        )
        if not out_str:
            return

        out_path = Path(out_str)
        if out_path.suffix.lower() not in (".png", ".jpg", ".jpeg"):
            ext = ".jpg" if "JPEG" in selected_filter else ".png"
            out_path = out_path.with_suffix(ext)

        # Render at full resolution (up to 1600px wide) using exact tuned slider settings
        params = self._current_params()
        full_star_img = generate_star_image(
            self.source_full,
            max_width=1600,
            seed=42,
            **params,
        )
        save_star_image(full_star_img, out_path)
        self.statusBar().showMessage(f"Saved: {out_path}", 4000)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._refresh_pixmaps()

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        for url in event.mimeData().urls():
            local = Path(url.toLocalFile())
            if local.is_file():
                self.load_photo(local)
                break


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Interactive Starify Contour GUI")
    parser.add_argument("photo", nargs="?", type=Path, default=None, help="Optional photo to open")
    args = parser.parse_args(argv)

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Starify Studio")
    app.setDesktopFileName("starify")
    win = StarifyWindow(initial_path=args.photo)
    win.resize(1180, 680)
    win.show()
    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
