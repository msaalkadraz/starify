#!/usr/bin/env python3
"""Convert any photo into a recognizable white-dot starfield pattern.

Usage:
    python3 starify.py photo.jpg
    python3 starify.py photo1.jpg photo2.png
    python3 starify.py path/to/photos_folder/
    python3 starify.py input.jpg -o output_stars.png
"""

from __future__ import annotations

import argparse
from pathlib import Path
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif"}


def _load_rgb_flattened(src_path: Path) -> Image.Image:
    """Load any photo, fix EXIF phone orientation, and flatten transparency onto black."""
    with Image.open(src_path) as raw:
        img = ImageOps.exif_transpose(raw)
        if img.mode in ("RGBA", "LA") or ("transparency" in img.info):
            rgba = img.convert("RGBA")
            bg = Image.new("RGBA", rgba.size, (0, 0, 0, 255))
            return Image.alpha_composite(bg, rgba).convert("RGB")
        return img.convert("RGB")


def generate_star_image(
    input_path: str | Path | Image.Image,
    cell_size: int | None = None,
    density: float = 1.0,
    edge_weight: float = 0.65,
    bg_stars: float = 0.015,
    glow: float = 0.42,
    twinkle: bool = True,
    max_width: int = 1600,
    seed: int = 42,
) -> Image.Image:
    """Render any photo into an in-memory white-dot starfield RGB PIL Image."""
    rng = random.Random(seed)

    if isinstance(input_path, Image.Image):
        img = input_path.convert("RGB")
    else:
        img = _load_rgb_flattened(Path(input_path))
    if max_width > 0 and img.width > max_width:
        ratio = max_width / float(img.width)
        img = img.resize((max_width, max(1, int(img.height * ratio))), Image.Resampling.LANCZOS)

    w, h = img.size

    # Auto-scale cell size so small avatars and wide photos both stay detailed
    if cell_size is None:
        step = max(3, min(5, round(max(w, h) / 260.0)))
    else:
        step = max(3, int(cell_size))

    # Luminance map with gentle autocontrast so tonal gradients stay distinct
    gray = ImageOps.autocontrast(img.convert("L"), cutoff=1)

    # Edge map captures fine outlines (eyes, hair strands, silhouettes) even in dark areas
    edges = gray.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.GaussianBlur(radius=0.6))
    edges = ImageOps.autocontrast(edges, cutoff=1)
    edge_draw = ImageDraw.Draw(edges)
    edge_draw.rectangle((0, 0, w - 1, h - 1), outline=0, width=2)

    l_bytes = gray.tobytes()
    e_bytes = edges.tobytes()

    core = Image.new("L", (w, h), 0)
    spikes = Image.new("L", (w, h), 0)
    draw_core = ImageDraw.Draw(core)
    draw_spikes = ImageDraw.Draw(spikes)

    placed_twinkles: list[tuple[float, float]] = []
    min_twinkle_dist_sq = float((step * 9) ** 2)

    for cy in range(0, h, step):
        y_end = min(h, cy + step)
        for cx in range(0, w, step):
            x_end = min(w, cx + step)

            best_score = -1.0
            best_x = cx
            best_y = cy
            sum_l = 0.0
            count = 0

            for py in range(cy, y_end):
                row_off = py * w
                for px in range(cx, x_end):
                    idx = row_off + px
                    lv = l_bytes[idx] / 255.0
                    ev = e_bytes[idx] / 255.0
                    sum_l += lv
                    count += 1
                    local_score = 0.35 * lv + edge_weight * ev
                    if local_score > best_score:
                        best_score = local_score
                        best_x = px
                        best_y = py

            avg_l = sum_l / max(1, count)
            peak_e = e_bytes[best_y * w + best_x] / 255.0

            tone = avg_l ** 1.65
            edge_signal = peak_e * edge_weight
            importance = min(1.0, max(tone * 0.88, edge_signal) + 0.18 * tone * peak_e)

            prob = min(0.86, importance * 0.78 * density + bg_stars)
            if rng.random() > prob:
                continue

            if peak_e > 0.28:
                sx = best_x + rng.uniform(-0.6, 0.6)
                sy = best_y + rng.uniform(-0.6, 0.6)
            else:
                margin = min(0.9, step * 0.18)
                x0 = cx + margin
                x1 = max(x0 + 0.1, x_end - margin)
                y0 = cy + margin
                y1 = max(y0 + 0.1, y_end - margin)
                sx = rng.uniform(x0, x1)
                sy = rng.uniform(y0, y1)

            sx = max(0.0, min(w - 1.0, sx))
            sy = max(0.0, min(h - 1.0, sy))

            if importance < 0.12:
                brightness = rng.randint(60, 145)
                radius = rng.uniform(0.45, 0.75)
            else:
                b_raw = 0.38 + 0.62 * importance + rng.uniform(-0.12, 0.14)
                brightness = int(max(70, min(255, b_raw * 255)))
                radius = 0.50 + 0.85 * (importance ** 1.3) + rng.uniform(-0.12, 0.18)
                radius = max(0.45, min(1.38, radius))

            if radius < 0.82:
                ix, iy = int(sx), int(sy)
                cur = core.getpixel((ix, iy))
                if brightness > cur:
                    core.putpixel((ix, iy), brightness)
            else:
                draw_core.ellipse(
                    (sx - radius, sy - radius, sx + radius, sy + radius),
                    fill=brightness,
                )

            if twinkle and importance > 0.68 and brightness > 215 and rng.random() < 0.16:
                too_close = False
                for tx, ty in placed_twinkles[-60:]:
                    if (sx - tx) ** 2 + (sy - ty) ** 2 < min_twinkle_dist_sq:
                        too_close = True
                        break
                if not too_close:
                    placed_twinkles.append((sx, sy))
                    arm = radius * rng.uniform(3.4, 5.4)
                    draw_spikes.line((sx - arm, sy, sx + arm, sy), fill=200, width=1)
                    draw_spikes.line((sx, sy - arm, sx, sy + arm), fill=200, width=1)

    combined = core
    if twinkle:
        soft_spikes = spikes.filter(ImageFilter.GaussianBlur(radius=0.5))
        combined = ImageChops.lighter(combined, soft_spikes)

    if glow > 0.0:
        halo_tight = core.filter(ImageFilter.GaussianBlur(radius=1.2))
        halo_wide = core.filter(ImageFilter.GaussianBlur(radius=3.5))
        halo_tight = halo_tight.point(lambda v: min(255, int(v * 0.55 * glow)))
        halo_wide = halo_wide.point(lambda v: min(255, int(v * 0.25 * glow)))
        combined = ImageChops.add(combined, halo_tight)
        combined = ImageChops.add(combined, halo_wide)

    r_ch = combined.point(lambda v: max(2, v))
    g_ch = combined.point(lambda v: max(3, v))
    b_ch = combined.point(lambda v: max(8, min(255, int(v * 1.03))))
    return Image.merge("RGB", (r_ch, g_ch, b_ch))


def save_star_image(image: Image.Image, output_path: str | Path) -> Path:
    """Save a rendered star image as PNG, JPEG, or other supported format."""
    out_path = Path(output_path)
    ext = out_path.suffix.lower()
    if ext in (".jpg", ".jpeg"):
        image.convert("RGB").save(out_path, format="JPEG", quality=95, subsampling=0)
    else:
        image.save(out_path)
    return out_path


def render_star_photo(
    input_path: str | Path,
    output_path: str | Path | None = None,
    cell_size: int | None = None,
    density: float = 1.0,
    edge_weight: float = 0.65,
    bg_stars: float = 0.015,
    glow: float = 0.42,
    twinkle: bool = True,
    max_width: int = 1600,
    seed: int = 42,
) -> Path:
    """Transform any photo into a white-dot star pattern preserving its shape."""
    src_path = Path(input_path)
    if output_path is None:
        out_path = src_path.with_name(f"{src_path.stem}_stars.png")
    else:
        out_path = Path(output_path)

    out_img = generate_star_image(
        input_path=src_path,
        cell_size=cell_size,
        density=density,
        edge_weight=edge_weight,
        bg_stars=bg_stars,
        glow=glow,
        twinkle=twinkle,
        max_width=max_width,
        seed=seed,
    )
    return save_star_image(out_img, out_path)


def _collect_inputs(inputs: list[Path]) -> list[Path]:
    files: list[Path] = []
    for item in inputs:
        if item.is_dir():
            for child in sorted(item.iterdir()):
                if (
                    child.is_file()
                    and child.suffix.lower() in IMAGE_EXTENSIONS
                    and not child.stem.endswith("_stars")
                ):
                    files.append(child)
        elif item.is_file():
            files.append(item)
        else:
            raise FileNotFoundError(f"Input path not found: {item}")
    return files


def main(argv: list[str] | None = None) -> int:
    effective_argv = sys.argv[1:] if argv is None else argv
    if not effective_argv:
        try:
            from starify_gui import main as gui_main
        except ImportError as exc:
            print(
                f"GUI unavailable ({exc}). Pass input image path(s) to use CLI, or run 'starify --help'.",
                file=sys.stderr,
            )
            return 1
        return gui_main([])

    parser = argparse.ArgumentParser(
        description="Turn any photo (or folder of photos) into a white-dot starfield pattern."
    )
    parser.add_argument(
        "inputs",
        nargs="+",
        type=Path,
        help="Input photo path(s) or folder containing photos",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Output image path (when converting a single photo)",
    )
    parser.add_argument(
        "--cell-size",
        type=int,
        default=None,
        help="Sampling grid size in px (default: auto based on photo resolution)",
    )
    parser.add_argument(
        "--density",
        type=float,
        default=1.0,
        help="Star density multiplier (default: 1.0)",
    )
    parser.add_argument(
        "--edge-weight",
        type=float,
        default=0.65,
        help="Contour preservation strength (default: 0.65)",
    )
    parser.add_argument(
        "--glow",
        type=float,
        default=0.42,
        help="Soft white star glow intensity (default: 0.42)",
    )
    parser.add_argument(
        "--no-twinkle",
        action="store_true",
        help="Disable 4-point star flares on brightest stars",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    args = parser.parse_args(argv)

    files = _collect_inputs(args.inputs)
    if args.output is not None and len(files) > 1:
        parser.error("--output (-o) can only be used with a single input photo.")

    for src in files:
        out = render_star_photo(
            input_path=src,
            output_path=args.output,
            cell_size=args.cell_size,
            density=args.density,
            edge_weight=args.edge_weight,
            glow=args.glow,
            twinkle=not args.no_twinkle,
            seed=args.seed,
        )
        print(f"Saved star pattern image to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
