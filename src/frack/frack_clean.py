"""Metadata cleaner: produce a scrubbed copy, then verify before/after."""
from dataclasses import dataclass, field
from pathlib import Path

from .frack_exif import read_metadata


@dataclass
class CleanResult:
    src: str = ""
    out: str = ""
    items_before: int = 0
    items_after: int = 0
    gps_before: bool = False
    gps_after: bool = False
    verified: bool = False
    notes: list = field(default_factory=list)


def _strip_jpeg_app1(raw: bytes) -> bytes:
    """Losslessly remove all APP1 segments (EXIF & XMP) from JPEG bytes.

    Walks the segment chain: SOI, then length-prefixed markers, skipping
    every APP1 (0xFFE1). Everything else (DQT, SOF, SOS, image data) is
    copied byte-for-byte — no recompression, no quality loss.
    """
    if raw[:2] != b"\xff\xd8":
        return raw
    out = bytearray(raw[:2])
    i = 2
    while i + 4 <= len(raw):
        if raw[i] != 0xFF:
            break
        marker = raw[i + 1]
        if marker == 0xD9:            # EOI
            out += raw[i:]
            return bytes(out)
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            out += raw[i:i + 2]
            i += 2
            continue
        seg_len = int.from_bytes(raw[i + 2:i + 4], "big")
        if seg_len < 2 or i + 2 + seg_len > len(raw):
            break
        if marker == 0xE1:            # APP1: EXIF / XMP — drop it
            i += 2 + seg_len
            continue
        out += raw[i:i + 2 + seg_len]
        i += 2 + seg_len
    out += raw[i:]
    return bytes(out)


def clean_file(src: Path, out: Path) -> CleanResult:
    """Write a metadata-stripped copy to `out`.

    JPEG: APP1 segments (EXIF/XMP) are cut from the segment chain —
    lossless, no recompression. PNG: re-saved without text chunks.
    """
    from PIL import Image
    res = CleanResult(src=str(src), out=str(out))

    before = read_metadata(src)
    res.items_before = before.count
    res.gps_before = before.gps_dec is not None

    out.parent.mkdir(parents=True, exist_ok=True)
    img = Image.open(src)
    fmt = (img.format or "").upper()

    if fmt == "JPEG":
        img.close()
        out.write_bytes(_strip_jpeg_app1(src.read_bytes()))
        _verify(res)
        return res

    if fmt == "PNG":
        img.save(out, "PNG")
    else:
        img.convert("RGB").save(out, fmt, quality=95)
    img.close()

    _verify(res)
    return res


def _verify(res: CleanResult) -> None:
    after = read_metadata(Path(res.out))
    res.items_after = after.count
    res.gps_after = after.gps_dec is not None
    res.verified = after.gps_dec is None and after.count <= 2
    if not res.verified:
        res.notes.append(
            "verifikasi: masih ada metadata tersisa — beberapa format menyimpan "
            "data di tempat yang tidak bisa dipangkas pustaka ini"
        )
