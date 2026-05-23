"""
QR Generator — Flask Backend
Generates QR codes and triggers an AWS Lambda function to log to S3.
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import qrcode
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.moduledrawers import RoundedModuleDrawer
from qrcode.image.styles.colormasks import SolidFillColorMask
from PIL import ImageColor
from PIL import Image
import io
import base64
import datetime
import os
import logging
import requests

app = Flask(__name__)
CORS(app)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

# ── AWS config (set via environment variables) ──────────────────────────
LAMBDA_FUNCTION_URL = os.getenv("LAMBDA_FUNCTION_URL", "https://xi2vreekgtf2tdzngdowzipmae0jjije.lambda-url.ap-south-1.on.aws/")   # Lambda Function URL
S3_BUCKET_NAME      = os.getenv("S3_BUCKET_NAME", "new-logs-for-qr")


# ── Routes ──────────────────────────────────────────────────────────────

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "qr-generator-backend"})


@app.route("/", methods=["POST", "GET"])
def generate():
    # ── NEW: accept both JSON (legacy) and multipart/form-data (new, with logo) ──
    content_type = request.content_type or ""
    if "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
        url      = (request.form.get("url") or "").strip()
        fg_color = request.form.get("fg_color", "#0d1820").strip() or "#0d1820"
        bg_color = request.form.get("bg_color", "#ffffff").strip()  or "#ffffff"
        logo_file = request.files.get("logo")           # may be None
    else:
        body     = request.get_json(silent=True) or {}
        url      = (body.get("url") or "").strip()
        fg_color = body.get("fg_color", "#0d1820") or "#0d1820"
        bg_color = body.get("bg_color", "#ffffff")  or "#ffffff"
        logo_file = None

    if not url:
        return jsonify({"error": "url is required"}), 400

    # ── Build QR code (core logic unchanged) ────────────────────────
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=12,
        border=2,
    )
    qr.add_data(url)
    qr.make(fit=True)

    # convert hex → RGB tuples (the only format StyledPilImage accepts via SolidFillColorMask)
    fg_rgb = ImageColor.getrgb(fg_color)
    bg_rgb = ImageColor.getrgb(bg_color)

    qr_img = qr.make_image(
        image_factory=StyledPilImage,
        module_drawer=RoundedModuleDrawer(),
        color_mask=SolidFillColorMask(front_color=fg_rgb, back_color=bg_rgb),
    ).convert("RGBA")

    # ── NEW: embed logo in center if provided ───────────────────────
    if logo_file:
        logo_bytes = logo_file.read()
        logo = Image.open(io.BytesIO(logo_bytes)).convert("RGBA")

        qr_w, qr_h = qr_img.size
        logo_max   = qr_w // 4
        logo.thumbnail((logo_max, logo_max), Image.LANCZOS)
        lw, lh = logo.size

        pad     = 8
        pad_img = Image.new("RGBA", (lw + pad * 2, lh + pad * 2), bg_rgb + (255,) if len(bg_rgb) == 3 else bg_rgb)
        px      = (qr_w - pad_img.width)  // 2
        py      = (qr_h - pad_img.height) // 2
        qr_img.paste(pad_img, (px, py))
        qr_img.paste(logo, (px + pad, py + pad), logo)

    # Render to PNG bytes (unchanged)
    buf = io.BytesIO()
    qr_img.save(buf, format="PNG")
    buf.seek(0)
    img_b64 = base64.b64encode(buf.getvalue()).decode()

    # ── Trigger Lambda to log (unchanged) ───────────────────────────
    log_payload = {
        "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
        "url":       url,
        "s3_bucket": S3_BUCKET_NAME,
    }
    lambda_result = _call_lambda(log_payload)
    log.info("Lambda result: %s", lambda_result)

    return jsonify({"success": True, "image": img_b64, "lambda_status": lambda_result})


def _call_lambda(payload: dict) -> dict:
    if not LAMBDA_FUNCTION_URL:
        log.warning("LAMBDA_FUNCTION_URL not set — skipping Lambda call.")
        return {"status": "skipped", "reason": "LAMBDA_FUNCTION_URL not configured"}
    try:
        resp = requests.post(
            LAMBDA_FUNCTION_URL,
            json=payload,
            timeout=6,
            headers={"Content-Type": "application/json"},
        )
        return resp.json()
    except Exception as exc:
        log.error("Lambda call failed: %s", exc)
        return {"status": "error", "message": str(exc)}


# ── Entry point ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", debug=True, port=port)