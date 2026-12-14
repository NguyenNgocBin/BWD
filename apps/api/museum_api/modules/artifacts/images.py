import hashlib
import re

from . import repository


MAX_IMAGE_BYTES = 5 * 1024 * 1024
IMAGE_ROUTE = "/api/v1/artifacts/images/"
IMAGE_NAME = re.compile(r"[a-f0-9]{64}\.(?:jpg|png|webp|gif)")
MEDIA_TYPES = {
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


def image_exists(filename):
    return repository.image_exists(filename)


def get_published_image(filename):
    return repository.find_published_image(filename, IMAGE_ROUTE + filename)


def save_image(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        suffix = ".png"
    elif data.startswith(b"\xff\xd8\xff"):
        suffix = ".jpg"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        suffix = ".webp"
    elif data.startswith((b"GIF87a", b"GIF89a")):
        suffix = ".gif"
    else:
        raise ValueError("Chỉ chấp nhận ảnh JPG, PNG, WebP hoặc GIF.")

    filename = hashlib.sha256(data).hexdigest() + suffix
    repository.insert_image(filename, MEDIA_TYPES[suffix], bytes(data))
    return IMAGE_ROUTE + filename
