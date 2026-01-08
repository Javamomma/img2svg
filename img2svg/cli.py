"""Command-line interface for img2svg."""

import logging
import sys
from pathlib import Path
from typing import Optional

import typer

from . import __version__
from .converter import convert
from .preprocessor import SUPPORTED_FORMATS

app = typer.Typer(
    name="img2svg",
    help="Convert raster images to SVG using Potrace vectorization.",
    add_completion=False,
)


def setup_logging(verbose: bool) -> None:
    """Configure logging based on verbosity."""
    level = logging.DEBUG if verbose else logging.WARNING
    logging.basicConfig(
        level=level,
        format="%(levelname)s: %(message)s",
        stream=sys.stderr,
    )


def version_callback(value: bool) -> None:
    """Print version and exit."""
    if value:
        typer.echo(f"img2svg {__version__}")
        raise typer.Exit()


@app.command()
def main(
    input_path: Path = typer.Argument(
        ...,
        help="Input image file or directory",
        exists=True,
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Output SVG file or directory",
    ),
    colors: Optional[int] = typer.Option(
        None,
        "--colors",
        "-c",
        help="Number of colors (2-16). Auto-detect if not specified.",
        min=2,
        max=16,
    ),
    bw: bool = typer.Option(
        False,
        "--bw",
        help="Force black & white conversion",
    ),
    threshold: int = typer.Option(
        128,
        "--threshold",
        "-t",
        help="B&W threshold (0-255)",
        min=0,
        max=255,
    ),
    smoothing: float = typer.Option(
        1.0,
        "--smoothing",
        "-s",
        help="Path smoothing (0-1.34, higher = smoother)",
        min=0.0,
        max=1.34,
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose",
        "-v",
        help="Enable verbose output",
    ),
    web: bool = typer.Option(
        False,
        "--web",
        help="Launch web UI instead of converting",
    ),
    version: bool = typer.Option(
        False,
        "--version",
        callback=version_callback,
        is_eager=True,
        help="Show version and exit",
    ),
) -> None:
    """
    Convert raster images to SVG.

    Examples:

        img2svg logo.png                  # Convert to logo.svg

        img2svg logo.png -o vector.svg    # Specify output

        img2svg logo.png --colors 4       # Force 4 colors

        img2svg logo.png --bw             # Force black & white

        img2svg ./icons/                  # Convert all in directory
    """
    setup_logging(verbose)

    if web:
        launch_web()
        return

    try:
        if input_path.is_dir():
            # Batch conversion
            convert_directory(input_path, output, colors, bw, threshold, smoothing)
        else:
            # Single file
            result = convert(
                input_path,
                output,
                colors=colors,
                bw=bw,
                threshold=threshold,
                smoothing=smoothing,
            )
            typer.echo(f"Created: {result}")

    except FileNotFoundError as e:
        typer.secho(str(e), fg=typer.colors.RED, err=True)
        raise typer.Exit(1)
    except ValueError as e:
        typer.secho(f"Error: {e}", fg=typer.colors.RED, err=True)
        raise typer.Exit(1)
    except Exception as e:
        typer.secho(f"Conversion failed: {e}", fg=typer.colors.RED, err=True)
        if verbose:
            import traceback
            traceback.print_exc()
        raise typer.Exit(1)


def convert_directory(
    input_dir: Path,
    output_dir: Optional[Path],
    colors: Optional[int],
    bw: bool,
    threshold: int,
    smoothing: float,
) -> None:
    """Convert all supported images in a directory."""
    if output_dir is None:
        output_dir = input_dir

    output_dir.mkdir(parents=True, exist_ok=True)

    # Find all supported images
    images = []
    for fmt in SUPPORTED_FORMATS:
        images.extend(input_dir.glob(f"*{fmt}"))
        images.extend(input_dir.glob(f"*{fmt.upper()}"))

    if not images:
        typer.secho(
            f"No supported images found in {input_dir}",
            fg=typer.colors.YELLOW,
            err=True,
        )
        raise typer.Exit(0)

    typer.echo(f"Converting {len(images)} images...")

    success = 0
    failed = 0

    for img_path in sorted(images):
        out_path = output_dir / img_path.with_suffix(".svg").name
        try:
            convert(
                img_path,
                out_path,
                colors=colors,
                bw=bw,
                threshold=threshold,
                smoothing=smoothing,
            )
            typer.echo(f"  {img_path.name} -> {out_path.name}")
            success += 1
        except Exception as e:
            typer.secho(f"  {img_path.name}: {e}", fg=typer.colors.RED, err=True)
            failed += 1

    typer.echo(f"\nDone: {success} converted, {failed} failed")


def launch_web() -> None:
    """Launch the web UI."""
    typer.echo("Starting web UI at http://localhost:5001")
    typer.echo("Press Ctrl+C to stop\n")

    from .web.app import create_app

    app = create_app()
    app.run(host="127.0.0.1", port=5001, debug=False)


if __name__ == "__main__":
    app()
