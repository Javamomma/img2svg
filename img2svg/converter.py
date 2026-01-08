"""Core SVG conversion using Potrace."""

import logging
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import potrace
from PIL import Image

from .preprocessor import (
    extract_color_layers,
    is_grayscale,
    load_image,
    to_bitmap,
)

logger = logging.getLogger(__name__)


def trace_bitmap(bitmap: np.ndarray, smoothing: float = 1.0) -> list[list[tuple]]:
    """
    Trace a binary bitmap using Potrace.

    Returns list of paths, where each path is a list of curve segments.
    """
    height, width = bitmap.shape

    # potrace expects the bitmap with True = black (traced), False = white
    # Our bitmap has True = white (above threshold), False = black, so invert
    inverted = ~bitmap

    # Create bitmap for potrace
    bmp = potrace.Bitmap(inverted)

    # Trace with parameters
    path = bmp.trace(
        turdsize=2,  # Suppress speckles of up to this size
        turnpolicy=potrace.POTRACE_TURNPOLICY_MINORITY,
        alphamax=smoothing,  # Corner threshold
        opticurve=True,  # Optimize curves
        opttolerance=0.2,  # Curve optimization tolerance
    )

    paths = []
    for curve in path:
        start = curve.start_point

        # Skip outer boundary paths (those starting on image edges)
        if start.x <= 0.5 or start.x >= width - 0.5:
            continue
        if start.y <= 0.5 or start.y >= height - 0.5:
            continue

        segments = []
        for segment in curve:
            if segment.is_corner:
                segments.append(("L", segment.c, segment.end_point))
            else:
                segments.append(
                    ("C", segment.c1, segment.c2, segment.end_point)
                )
        paths.append((start, segments))

    return paths


def paths_to_svg_path(paths: list, color: tuple[int, int, int] = (0, 0, 0)) -> str:
    """Convert traced paths to SVG path element string."""
    if not paths:
        return ""

    d_parts = []
    for start, segments in paths:
        d_parts.append(f"M{start.x:.2f},{start.y:.2f}")
        for seg in segments:
            if seg[0] == "L":
                # Line: corner with control point and end
                c, end = seg[1], seg[2]
                d_parts.append(f"L{c.x:.2f},{c.y:.2f}")
                d_parts.append(f"L{end.x:.2f},{end.y:.2f}")
            else:
                # Cubic bezier
                c1, c2, end = seg[1], seg[2], seg[3]
                d_parts.append(
                    f"C{c1.x:.2f},{c1.y:.2f} {c2.x:.2f},{c2.y:.2f} {end.x:.2f},{end.y:.2f}"
                )
        d_parts.append("Z")

    r, g, b = color
    hex_color = f"#{r:02x}{g:02x}{b:02x}"
    d = " ".join(d_parts)

    return f'<path d="{d}" fill="{hex_color}" fill-rule="evenodd"/>'


def create_svg(
    width: int, height: int, path_elements: list[str]
) -> str:
    """Create complete SVG document."""
    paths_str = "\n  ".join(path_elements)
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">
  {paths_str}
</svg>'''


def convert(
    input_path: Path | str,
    output_path: Path | str | None = None,
    colors: int | None = None,
    bw: bool = False,
    threshold: int = 128,
    smoothing: float = 1.0,
) -> Path:
    """
    Convert a raster image to SVG.

    Args:
        input_path: Path to input image
        output_path: Path for output SVG (default: same name with .svg extension)
        colors: Number of colors to quantize to (None = auto-detect)
        bw: Force black & white conversion
        threshold: B&W threshold (0-255) for grayscale conversion
        smoothing: Path smoothing factor (0-1.34, higher = smoother)

    Returns:
        Path to the created SVG file
    """
    input_path = Path(input_path)
    if output_path is None:
        output_path = input_path.with_suffix(".svg")
    else:
        output_path = Path(output_path)

    logger.info(f"Converting {input_path} to {output_path}")

    # Load image
    img = load_image(input_path)
    width, height = img.size

    # Extract layers and trace
    path_elements = []

    if bw or (colors is None and is_grayscale(img)):
        # Simple B&W conversion
        bitmap = to_bitmap(img, threshold)
        paths = trace_bitmap(bitmap, smoothing)
        if paths:
            path_elements.append(paths_to_svg_path(paths, (0, 0, 0)))
    else:
        # Multi-color conversion
        layers = extract_color_layers(img, colors)
        for color, mask in layers:
            paths = trace_bitmap(mask, smoothing)
            if paths:
                path_elements.append(paths_to_svg_path(paths, color))

    # Create SVG
    svg_content = create_svg(width, height, path_elements)

    # Write output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(svg_content)

    logger.info(f"Created {output_path} ({len(path_elements)} paths)")
    return output_path


def convert_bytes(
    image_data: bytes,
    filename: str = "image.png",
    colors: int | None = None,
    bw: bool = False,
    threshold: int = 128,
    smoothing: float = 1.0,
) -> str:
    """
    Convert image bytes to SVG string (for web UI).

    Args:
        image_data: Raw image bytes
        filename: Original filename (for format detection)
        colors: Number of colors (None = auto)
        bw: Force B&W
        threshold: B&W threshold
        smoothing: Path smoothing

    Returns:
        SVG content as string
    """
    img = Image.open(BytesIO(image_data))
    img.load()
    width, height = img.size

    path_elements = []

    if bw or (colors is None and is_grayscale(img)):
        bitmap = to_bitmap(img, threshold)
        paths = trace_bitmap(bitmap, smoothing)
        if paths:
            path_elements.append(paths_to_svg_path(paths, (0, 0, 0)))
    else:
        layers = extract_color_layers(img, colors)
        for color, mask in layers:
            paths = trace_bitmap(mask, smoothing)
            if paths:
                path_elements.append(paths_to_svg_path(paths, color))

    return create_svg(width, height, path_elements)
