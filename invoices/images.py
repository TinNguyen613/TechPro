"""Uploaded pictures are decoded and written again, so only pixels are ever stored."""

import base64
import binascii
from io import BytesIO

from PIL import Image

MAX_BYTES = 1_000_000
MAX_SIDE = 2000
PREFIX = "data:image/png;base64,"


class ImageError(Exception):
    pass


def clean_png(content, box):
    """Return `content` as a new PNG that fits in `box`, or raise ImageError."""
    if len(content) > MAX_BYTES:
        raise ImageError("Ảnh quá lớn (tối đa 1 MB).")
    try:
        with Image.open(BytesIO(content), formats=["PNG", "JPEG", "WEBP"]) as image:
            if max(image.size) > MAX_SIDE:
                raise ImageError(f"Ảnh quá lớn (tối đa {MAX_SIDE} x {MAX_SIDE} điểm ảnh).")
            picture = image.convert("RGBA")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise ImageError("Tệp không phải là ảnh hợp lệ.") from None
    picture.thumbnail(box)
    output = BytesIO()
    picture.save(output, "PNG", optimize=True)
    return output.getvalue()


def signature_from_data_url(text):
    """PNG drawn on the signature pad; b"" when nothing was drawn."""
    if not text:
        return b""
    if not text.startswith(PREFIX):
        raise ImageError("Chữ ký không hợp lệ.")
    try:
        content = base64.b64decode(text[len(PREFIX):], validate=True)
    except binascii.Error:
        raise ImageError("Chữ ký không hợp lệ.") from None
    return clean_png(content, (600, 240))


def data_url(png):
    return PREFIX + base64.b64encode(bytes(png)).decode() if png else ""
