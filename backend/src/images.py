"""Deck covers are private, immutable and addressed by the normalized bytes."""

import base64
import hashlib
import io

from fastapi import HTTPException
from PIL import Image, ImageOps


def normalize(encoded: str) -> bytes:
    try:
        data = base64.b64decode(encoded, validate=True)
        if len(data) > 5 * 1024 * 1024:
            raise HTTPException(413, "Image must be under 5 MB")
        with Image.open(io.BytesIO(data), formats=["PNG", "JPEG", "WEBP"]) as image:
            if image.width * image.height > 20000000:
                raise ValueError
            image.thumbnail((768, 768))
            clean = ImageOps.exif_transpose(image).convert("RGBA")
            clean.info.clear()
            output = io.BytesIO()
            clean.save(output, "WEBP", quality=85)
            return output.getvalue()
    except (
        ValueError,
        OSError,
        Image.DecompressionBombError,
        SyntaxError,
        OverflowError,
    ):
        raise HTTPException(
            422, "Choose a PNG, JPEG or WebP up to 20 megapixels"
        ) from None


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def store(data: bytes) -> dict[str, str]:
    return {"image_key": digest(data), "image_data": base64.b64encode(data).decode()}


def read(key: str, encoded: str | None) -> bytes:
    if not encoded:
        raise HTTPException(404, "Image missing")
    data = base64.b64decode(encoded, validate=True)
    if digest(data) != key:
        raise HTTPException(500, "Image verification failed")
    return data
