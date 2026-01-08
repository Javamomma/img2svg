"""Image preprocessing for vectorization."""

import logging
from pathlib import Path

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

SUPPORTED_FORMATS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tiff", ".tif", ".webp"}


def load_image(path: Path) -> Image.Image:
    """Load an image from disk."""
    if not path.exists():
        raise FileNotFoundError(f"Image not found: {path}")

    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Unsupported format: {suffix}. "
            f"Supported: {', '.join(sorted(SUPPORTED_FORMATS))}"
        )

    try:
        img = Image.open(path)
        img.load()  # Force load to catch corrupt images
        return img
    except Exception as e:
        raise ValueError(f"Failed to load image {path}: {e}") from e


def is_grayscale(img: Image.Image) -> bool:
    """Check if image is grayscale or B&W."""
    if img.mode in ("L", "1"):
        return True
    if img.mode == "LA":
        return True
    if img.mode in ("RGB", "RGBA"):
        arr = np.array(img.convert("RGB"))
        return np.allclose(arr[:, :, 0], arr[:, :, 1]) and np.allclose(
            arr[:, :, 1], arr[:, :, 2]
        )
    return False


def auto_detect_colors(img: Image.Image, max_colors: int = 8) -> int:
    """Auto-detect optimal number of colors for quantization."""
    if is_grayscale(img):
        return 2  # B&W for grayscale

    # Count unique colors (sample for large images)
    rgb_img = img.convert("RGB")
    if rgb_img.width * rgb_img.height > 10000:
        rgb_img = rgb_img.resize((100, 100), Image.Resampling.LANCZOS)

    colors = rgb_img.getcolors(maxcolors=256)
    if colors is None:
        return max_colors  # Many colors, use max

    num_colors = len(colors)
    if num_colors <= 2:
        return 2
    elif num_colors <= 4:
        return min(num_colors, 4)
    elif num_colors <= 8:
        return min(num_colors, 8)
    else:
        return max_colors


def quantize_image(img: Image.Image, num_colors: int) -> Image.Image:
    """Reduce image to specified number of colors."""
    rgb_img = img.convert("RGB")
    return rgb_img.quantize(colors=num_colors, method=Image.Quantize.MEDIANCUT)


def to_bitmap(img: Image.Image, threshold: int = 128) -> np.ndarray:
    """Convert image to binary bitmap for Potrace."""
    gray = img.convert("L")
    arr = np.array(gray)
    # Must use bool dtype for potrace to properly detect all curves
    return arr > threshold


def extract_color_layers(
    img: Image.Image, num_colors: int | None = None
) -> list[tuple[tuple[int, int, int], np.ndarray]]:
    """
    Extract color layers from image for multi-color tracing.

    Returns list of (color_rgb, binary_mask) tuples.
    """
    if num_colors is None:
        num_colors = auto_detect_colors(img)

    if num_colors <= 2 and is_grayscale(img):
        # Simple B&W
        bitmap = to_bitmap(img)
        return [((0, 0, 0), bitmap)]

    # Quantize and extract layers
    quantized = quantize_image(img, num_colors)
    palette = quantized.getpalette()
    arr = np.array(quantized)

    layers = []
    for i in range(num_colors):
        # Must use bool dtype for potrace to properly detect all curves
        mask = arr == i
        if mask.sum() == 0:
            continue  # Skip empty layers

        # Get color from palette
        r, g, b = palette[i * 3 : i * 3 + 3]

        # Skip white/near-white backgrounds
        if r > 250 and g > 250 and b > 250:
            continue

        layers.append(((r, g, b), mask))

    logger.debug(f"Extracted {len(layers)} color layers")
    return layers
