# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Make smaller copies of images. It needs Pillow, which is only installed by those who want it."""

import warnings
from importlib.util import find_spec
from io import BytesIO

from ssss.common.io.image_size import ON_ITS_SIDE

KINDS = {b"\xff\xd8": "JPEG", b"\x89PNG": "PNG", b"RIFF": "WEBP"}
ENDINGS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
HOW_TO_SAVE = {
    "JPEG": {"quality": 82, "optimize": True, "progressive": True},
    "PNG": {},
    "WEBP": {"quality": 80},
}
FULL_COLOURS = ("L", "LA", "RGB", "RGBA", "CMYK")
FEW_COLOURS = ("P", "1")
MOST_COLOURS_IN_A_PALETTE = 256


def can_make_smaller_images() -> bool:
    """Tell if Pillow is installed.

    Returns:
        True if it is.
    """
    return find_spec("PIL") is not None


def ending_of_smaller(content) -> str:
    """Tell how the name of a smaller copy ends.

    Args:
        content: The image, as bytes.

    Returns:
        The ending, such as ``.jpg``. Empty for other kinds than JPEG, PNG and WebP, which get no copies.
    """
    return ENDINGS.get(_kind(content), "")


def smaller_image(content, width) -> bytes | None:
    """Make a smaller copy of an image, in the same format.

    What a camera has written about the photo, such as the place, isn't in the copy. Its colours are the same.

    Args:
        content: The image, as bytes. It must be a JPEG, PNG or WebP.
        width: The width of the copy when it is shown, in pixels. It must be less than that of the image.

    Returns:
        The copy. ``None`` for an animated image, and for one with colours that can't be mixed, such as 16 bits of grey.

    Raises:
        ValueError: If the image is broken, or so large that it may be an attack.
    """
    from PIL import Image

    kind = _kind(content)
    try:
        with warnings.catch_warnings(action="ignore"), Image.open(BytesIO(content), formats=[kind]) as image:
            if _is_animated(image, kind) or image.mode not in (*FULL_COLOURS, *FEW_COLOURS):
                return None
            return _smaller(image, width, kind)
    except (OSError, SyntaxError, Image.DecompressionBombError) as e:
        raise ValueError(str(e)) from e


def _kind(content) -> str:
    """Tell which kind of image it is.

    Args:
        content: The image, as bytes.

    Returns:
        The name that Pillow has for it. Empty for other kinds.
    """
    return next((kind for start, kind in KINDS.items() if content.startswith(start)), "")


def _is_animated(image, kind) -> bool:
    """Tell if an image moves.

    Args:
        image: The image, from Pillow.
        kind: The name of its kind. Phones save more pictures after the photo in a JPEG, but browsers only show the first.

    Returns:
        True if it does.
    """
    return kind != "JPEG" and getattr(image, "is_animated", False)


def _smaller(image, width, kind) -> bytes:
    """Make a smaller copy of an open image.

    Args:
        image: The image, from Pillow.
        width: The width of the copy when it is shown.
        kind: The name of its kind.

    Returns:
        The copy.
    """
    from PIL import ExifTags, ImageOps

    is_on_its_side = image.getexif().get(ExifTags.Base.Orientation) in ON_ITS_SIDE
    colours = image.info.get("icc_profile")
    copy = _with_full_colours(image)
    copy.thumbnail((image.width, width) if is_on_its_side else (width, image.height))
    copy = ImageOps.exif_transpose(copy)
    if image.mode in FEW_COLOURS:
        copy = copy.quantize(MOST_COLOURS_IN_A_PALETTE)
    saved = BytesIO()
    copy.save(saved, kind, icc_profile=colours, exif=b"", **HOW_TO_SAVE[kind])
    return saved.getvalue()


def _with_full_colours(image) -> object:
    """Give an image colours that can be mixed, since a smaller image has mixes of the colours in the large one.

    Args:
        image: The image, from Pillow.

    Returns:
        The same image, or one with full colours if it has a palette, or one colour that is transparent.
    """
    if "transparency" in image.info:
        return image.convert("RGBA")
    return image.convert("RGB") if image.mode in FEW_COLOURS else image
