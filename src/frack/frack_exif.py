"""Metadata reader: full inventory for JPEG (EXIF) and PNG (text chunks)."""
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class Metadata:
    path: str
    fmt: str = ""
    items: list = field(default_factory=list)   # [{"group","tag","value"}]
    gps_dec: Optional[tuple] = None             # (lat, lon) decimal, or None
    gps_raw: str = ""
    datetime_taken: str = ""
    camera: str = ""
    software: str = ""
    serial: str = ""
    map_link: str = ""

    @property
    def count(self) -> int:
        return len(self.items)


def _bytes_to_str(val) -> str:
    if isinstance(val, bytes):
        for enc in ("utf-8", "utf-16-le", "latin-1"):
            try:
                s = val.decode(enc)
                if s.isprintable() or s.strip():
                    return s.strip().replace("\x00", "")
            except (UnicodeDecodeError, AttributeError):
                continue
        return repr(val)[:80]
    return str(val)


def _dms_to_dec(ratios, ref: str) -> float:
    d, m, s = [float(r[0]) / float(r[1]) if r[1] else 0.0 for r in ratios]
    dec = d + m / 60 + s / 3600
    return -dec if ref in ("S", "W") else dec


def read_metadata(path: Path) -> Metadata:
    """Full metadata inventory. JPEG via piexif; PNG via Pillow text chunks."""
    from PIL import Image
    meta = Metadata(path=str(path))

    try:
        img = Image.open(path)
        meta.fmt = (img.format or "").upper()
        img.close()
    except Exception:
        return meta

    if meta.fmt == "JPEG":
        _read_jpeg(path, meta)
    elif meta.fmt == "PNG":
        _read_png(path, meta)
    else:
        # Best-effort: generic Pillow info for other formats
        try:
            img = Image.open(path)
            for k, v in (img.info or {}).items():
                meta.items.append({"group": "info", "tag": str(k),
                                   "value": _bytes_to_str(v)[:200]})
            img.close()
        except Exception:
            pass

    if meta.gps_dec:
        lat, lon = meta.gps_dec
        meta.map_link = f"https://www.google.com/maps?q={lat:.6f},{lon:.6f}"
    return meta


def _read_jpeg(path: Path, meta: Metadata) -> None:
    import piexif

    try:
        exif = piexif.load(str(path))
    except Exception:
        return

    # piexif.TAGS is a dict per IFD-group; GPS names live in GPSIFD class attrs
    gps_names = {v: k for k, v in vars(piexif.GPSIFD).items()
                 if isinstance(v, int) and not k.startswith("_")}
    group_names = {
        "0th": {tid: d["name"] for tid, d in piexif.TAGS.get("Image", {}).items()},
        "Exif": {tid: d["name"] for tid, d in piexif.TAGS.get("Exif", {}).items()},
        "1st": {tid: d["name"] for tid, d in piexif.TAGS.get("1st", {}).items()},
        "GPS": gps_names,
    }

    for group in ("0th", "Exif", "GPS", "1st"):
        names = group_names.get(group, {})
        for tag_id, val in exif.get(group, {}).items():
            name = names.get(tag_id, f"tag_{tag_id}")
            value = _bytes_to_str(val) if isinstance(val, bytes) else val
            meta.items.append({"group": group, "tag": name, "value": str(value)})

            if group == "GPS":
                if tag_id == 1:   # LatitudeRef
                    meta.gps_raw += f"lat_ref={value} "
                if tag_id == 2:   # Latitude
                    meta.gps_raw += f"lat={value} "
                if tag_id == 3:   # LongitudeRef
                    meta.gps_raw += f"lon_ref={value} "
                if tag_id == 4:   # Longitude
                    meta.gps_raw += f"lon={value} "
            elif name == "DateTimeOriginal":
                meta.datetime_taken = str(value)
            elif name == "Make" and not meta.camera:
                meta.camera = str(value)
            elif name == "Model":
                meta.camera = f"{meta.camera} {value}".strip()
            elif name == "Software":
                meta.software = str(value)
            elif name == "BodySerialNumber" or name == "CameraSerialNumber":
                meta.serial = str(value)

    # assemble GPS decimal
    try:
        gps = exif.get("GPS", {})
        if 2 in gps and 4 in gps:
            lat = _dms_to_dec(gps[2], gps.get(1, b"N").decode())
            lon = _dms_to_dec(gps[4], gps.get(3, b"E").decode())
            meta.gps_dec = (lat, lon)
    except Exception:
        pass


def _read_png(path: Path, meta: Metadata) -> None:
    from PIL import Image
    try:
        img = Image.open(path)
        info = dict(img.info or {})
        img.close()
    except Exception:
        return
    for k, v in info.items():
        vs = _bytes_to_str(v)
        meta.items.append({"group": "text", "tag": str(k), "value": vs[:300]})
        low_k = k.lower()
        if low_k in ("software", "generator"):
            meta.software = vs
        elif low_k in ("date", "creation time", "create date"):
            meta.datetime_taken = vs
