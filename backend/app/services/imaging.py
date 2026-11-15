import io

from PIL import Image

Image.MAX_IMAGE_PIXELS = 50_000_000  # ~50MP; blocks decompression bomb attacks


def resize_image(data: bytes, max_size: int) -> tuple[bytes, int, int]:
    """Resize longest edge to max_size, return WebP bytes + dimensions."""
    img = Image.open(io.BytesIO(data))
    img = img.convert("RGB")
    img.thumbnail((max_size, max_size), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="WEBP", quality=85)
    return buf.getvalue(), img.width, img.height


def make_thumbnail(data: bytes, width: int) -> bytes:
    """Resize to width px wide, return WebP bytes."""
    img = Image.open(io.BytesIO(data))
    img = img.convert("RGB")
    ratio = width / img.width
    new_height = int(img.height * ratio)
    img = img.resize((width, new_height), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="WEBP", quality=80)
    return buf.getvalue()
