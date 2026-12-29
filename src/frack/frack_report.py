"""Apa Bahayanya? — the privacy risk report from a stalker's point of view.

Turns a metadata inventory into: "if a bad person gets this file, what can
they learn about you?" with a 0-100 risk score. (Levels stay Indonesian on
purpose — AMAN / WASPADA / BAHAYA is part of the tool's identity.)
"""
import re
from dataclasses import dataclass, field

from .frack_exif import Metadata


@dataclass
class Preman:
    score: int = 0                      # 0..100
    level: str = "AMAN"                 # AMAN / WASPADA / BAHAYA
    findings: list = field(default_factory=list)  # (icon, title, detail)
    summary: str = ""

    def add(self, icon: str, title: str, detail: str, points: int = 0) -> None:
        self.findings.append((icon, title, detail))
        self.score = min(100, self.score + points)


# Hour-of-day patterns that feel "personal" to a stranger
CURIOUS_HOURS = list(range(1, 6))       # 01:00-05:59 — late-night pattern
WORK_HOURS = list(range(9, 17))         # routine signals


def build_report(meta: Metadata, is_ai: bool = False) -> Preman:
    r = Preman()

    # 1. GPS — the big one
    if meta.gps_dec:
        lat, lon = meta.gps_dec
        r.add("🔴", "DEVICE LOCATION DETECTED",
              f"Coordinates: {lat:.6f}, {lon:.6f} (typically ±5-20 m accurate). "
              f"Open on a map: {meta.map_link}", 50)
        r.add("🔴", "LOCATION MAPPING OVER TIME",
              "If you share photos from the same spot repeatedly, people can "
              "infer that spot is your home or workplace.", 10)
    else:
        r.add("🟢", "No GPS data", "This file carries no location coordinates.", 0)

    # 2. Timestamp
    if meta.datetime_taken:
        m = re.search(r"(\d{4}[:-]\d{2}[:-]\d{2}) (\d{2}):(\d{2})", meta.datetime_taken)
        if m:
            date, hh, mm = m.group(1), int(m.group(2)), int(m.group(3))
            if hh in CURIOUS_HOURS:
                r.add("🟡", "LATE-NIGHT PATTERN",
                      f"Taken {date} at {hh:02d}:{mm:02d}. If this is a habit, "
                      "strangers know you're active at these hours.", 10)
            elif hh in WORK_HOURS:
                r.add("🟡", "TIMESTAMP TRAIL",
                      f"Taken {date} at {hh:02d}:{mm:02d} — general working "
                      "hours. Useful for guessing where you are, when.", 8)
            else:
                r.add("🟡", "TIMESTAMP TRAIL",
                      f"Taken {date} at {hh:02d}:{mm:02d}.", 6)
    else:
        r.add("🟢", "No timestamp", "No capture date/time in this file.", 0)

    # 3. Device
    if meta.camera:
        r.add("🟡", "DEVICE IDENTIFIED",
              f"Camera/device: {meta.camera}. Reveals income bracket and "
              "gadget habits.", 10)

    # 4. Software
    if meta.software:
        r.add("🟡", "SOFTWARE FINGERPRINT",
              f"Editor/software: {meta.software}. Can reveal profession or "
              "editing habits.", 6)

    # 5. Camera serial — linkage evidence
    if meta.serial:
        r.add("🟠", "CAMERA SERIAL NUMBER",
              f"Serial: {meta.serial}. Every photo from this camera can be "
              "linked together by anyone collecting them.", 8)

    # 6. AI disclosure
    if is_ai:
        r.add("🟠", "NOT A REAL PHOTO",
              "This image carries AI-generation signals. If someone reuses "
              "it, the face/subject is probably not real — watch for misuse.",
              5)

    # 7. Already clean?
    if meta.count <= 2:
        r.add("🟢", "File is already clean (or was scrubbed)",
              "Almost no metadata. Either the destination platform already "
              "stripped it, or exiftool passed through here.", 0)

    # Level & summary
    if r.score >= 60:
        r.level = "BAHAYA"
        r.summary = "Do NOT share as-is — clean it first with `frack clean`."
    elif r.score >= 30:
        r.level = "WASPADA"
        r.summary = "Real leaks here — consider `frack clean` before sharing."
    else:
        r.level = "AMAN"
        r.summary = "Relatively safe to share."
    return r
