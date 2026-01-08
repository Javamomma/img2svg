"""Flask web application for img2svg."""

import base64
import logging
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from ..converter import convert_bytes
from ..preprocessor import SUPPORTED_FORMATS

logger = logging.getLogger(__name__)


def create_app() -> Flask:
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        template_folder=str(Path(__file__).parent / "templates"),
        static_folder=str(Path(__file__).parent / "static"),
    )
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16MB max

    @app.route("/")
    def index():
        """Render the main page."""
        return render_template("index.html", formats=sorted(SUPPORTED_FORMATS))

    @app.route("/convert", methods=["POST"])
    def convert_image():
        """Convert uploaded image to SVG."""
        if "file" not in request.files:
            return jsonify({"error": "No file uploaded"}), 400

        file = request.files["file"]
        if file.filename == "":
            return jsonify({"error": "No file selected"}), 400

        # Get options
        colors_str = request.form.get("colors", "")
        colors = int(colors_str) if colors_str and colors_str != "auto" else None
        bw = request.form.get("bw") == "true"
        threshold = int(request.form.get("threshold", 128))
        smoothing = float(request.form.get("smoothing", 1.0))

        # Check format
        filename = file.filename or "image.png"
        suffix = Path(filename).suffix.lower()
        if suffix not in SUPPORTED_FORMATS:
            return jsonify({
                "error": f"Unsupported format: {suffix}. Supported: {', '.join(sorted(SUPPORTED_FORMATS))}"
            }), 400

        try:
            image_data = file.read()
            svg_content = convert_bytes(
                image_data,
                filename=filename,
                colors=colors,
                bw=bw,
                threshold=threshold,
                smoothing=smoothing,
            )

            # Also return base64 of original for preview
            original_b64 = base64.b64encode(image_data).decode("utf-8")
            mime_type = {
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".gif": "image/gif",
                ".bmp": "image/bmp",
                ".webp": "image/webp",
                ".tiff": "image/tiff",
                ".tif": "image/tiff",
            }.get(suffix, "image/png")

            return jsonify({
                "svg": svg_content,
                "original": f"data:{mime_type};base64,{original_b64}",
                "filename": Path(filename).stem + ".svg",
            })

        except Exception as e:
            logger.exception("Conversion failed")
            return jsonify({"error": str(e)}), 500

    return app
