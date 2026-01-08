# img2svg Design Document

**Date:** 2026-01-08
**Purpose:** Convert raster images (PNG, JPG, etc.) to SVG for logo/icon vectorization and print/design workflows.

## Requirements

- **Primary use case:** Simple graphics (logos, icons, line art) with solid colors and clean edges
- **Interfaces:** CLI tool + Flask-based drag-and-drop web UI
- **Batch processing:** Nice to have, not essential
- **Color handling:** Auto-detect with configurable override

## Architecture

```
img2svg/
├── img2svg/
│   ├── __init__.py
│   ├── cli.py          # Typer CLI entry point
│   ├── converter.py    # Core conversion logic (Potrace wrapper)
│   ├── preprocessor.py # Image preprocessing (color reduction, thresholding)
│   └── web/
│       ├── app.py      # Flask app
│       ├── templates/
│       │   └── index.html  # Drag-and-drop UI
│       └── static/
├── requirements.txt
├── pyproject.toml      # Modern packaging with CLI entry points
└── README.md
```

## Dependencies

| Package | Purpose |
|---------|---------|
| pypotrace | Python bindings for Potrace vectorization engine |
| Pillow | Image loading and preprocessing |
| numpy | Image array manipulation for color handling |
| typer | CLI framework |
| flask | Web UI |

## Core Converter

**Conversion pipeline:**

1. Load image with Pillow
2. If colors specified: quantize to N colors; if None: auto-detect (grayscale vs color)
3. For each color layer:
   - Create binary mask
   - Trace with Potrace → get SVG paths
4. Combine layers into single SVG with colored paths
5. Write to output path

**Color handling:**
- B&W images: Single Potrace pass, clean output
- Color images: Quantize to N colors (default: auto-detect up to 8), trace each color as separate layer, composite into one SVG

## CLI Interface

```bash
# Basic usage
img2svg logo.png                     # → logo.svg (same directory)
img2svg logo.png -o vector.svg       # → specified output

# Color control
img2svg logo.png --colors 4          # Force 4-color quantization
img2svg logo.png --bw                # Force black & white

# Batch
img2svg ./icons/                     # Convert all images in folder
img2svg ./icons/ -o ./vectors/       # With output directory

# Quality tuning
img2svg logo.png --threshold 128     # B&W threshold (0-255)
img2svg logo.png --smoothing 1.0     # Path smoothing factor

# Web UI
img2svg --web                        # Launch web interface
```

**Entry points (pyproject.toml):**
```toml
[project.scripts]
img2svg = "img2svg.cli:app"
```

## Web UI

Flask app running at `localhost:5001`:

- Drag-and-drop or click to upload
- Instant preview (original vs SVG side-by-side)
- One-click download
- Optional color/B&W controls
- Errors displayed inline

Launch via `img2svg --web`.

## Supported Formats

**Input:** PNG, JPG/JPEG, BMP, GIF, TIFF, WEBP (anything Pillow can read)
**Output:** SVG

## Error Handling

- Invalid/corrupt image → Clear error message with file path
- Unsupported format → List supported formats in error
- Potrace failure → Fallback message suggesting `--bw` or different threshold
- Web UI: Errors displayed inline, no page refresh

## Logging

- Use Python `logging` module
- CLI: Errors to stderr, quiet by default, `--verbose` for debug
- Web: Logs to console/file

## Testing (V2)

- Pytest with sample test images (small PNG/JPG fixtures)
- Mock Potrace for unit tests, real Potrace for integration tests
- Test CLI with `typer.testing.CliRunner`
