"""Site photos on Cloudinary: delivery URLs and signed uploads, standard library only."""

import base64
import hashlib
import json
import time
from pathlib import PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import urlopen

from django.conf import settings


class CloudinaryError(Exception):
    """The upload failed; the message never contains the API secret."""


def public_id(static_path):
    """"catalog/products/a.webp" -> "PC ZONE/products/a"."""
    path = PurePosixPath(static_path).relative_to("catalog").with_suffix("")
    return f"{settings.CLOUDINARY_FOLDER}/{path}"


def delivery_url(static_path):
    """Cloud address of a photo, or "" when the site is not connected to a cloud."""
    if not settings.CLOUDINARY_CLOUD_NAME:
        return ""
    return (
        f"https://res.cloudinary.com/{settings.CLOUDINARY_CLOUD_NAME}"
        f"/image/upload/f_auto,q_auto/{quote(public_id(static_path))}"
    )


def sign(params, secret):
    text = "&".join(f"{key}={params[key]}" for key in sorted(params))
    return hashlib.sha1((text + secret).encode()).hexdigest()


def upload(static_path, content):
    """Upload one photo, replacing an earlier version, and return its address."""
    name = public_id(static_path)
    params = {
        "asset_folder": name.rsplit("/", 1)[0],  # where the Media Library shows it
        "invalidate": "true",
        "public_id": name,
        "timestamp": str(int(time.time())),
    }
    body = {
        **params,
        "api_key": settings.CLOUDINARY_API_KEY,
        "signature": sign(params, settings.CLOUDINARY_API_SECRET),
        "file": "data:application/octet-stream;base64," + base64.b64encode(content).decode(),
    }
    url = f"https://api.cloudinary.com/v1_1/{settings.CLOUDINARY_CLOUD_NAME}/image/upload"
    try:
        with urlopen(url, data=urlencode(body).encode(), timeout=60) as response:
            return json.load(response)["secure_url"]
    except HTTPError as error:
        raise CloudinaryError(_reason(error)) from None
    except (URLError, TimeoutError) as error:
        raise CloudinaryError(f"Không kết nối được Cloudinary ({error}).") from None


def _reason(error):
    try:
        message = json.load(error)["error"]["message"]
    except (ValueError, KeyError, TypeError):
        message = ""
    return f"Cloudinary trả lỗi {error.code}. {message}".strip()
