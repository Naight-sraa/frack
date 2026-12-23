"""Laporan Preman — the privacy risk report from a stalker's point of view.

Turns a metadata inventory into: "if a bad person gets this file, what can
they learn about you?" with a 0-100 risk score.
"""
from dataclasses import dataclass, field
from typing import List, Optional

import re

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
CURIOUS_HOURS = list(range(1, 6))       # 01:00-05:59 — "begadang" pattern
WORK_HOURS = list(range(9, 17))         # routine signals


def build_report(meta: Metadata, is_ai: Optional[bool] = None) -> Preman:
    r = Preman()

    # 1. GPS — the big one
    if meta.gps_dec:
        lat, lon = meta.gps_dec
        r.add("🔴", "LOKASI PERANGKAT TERDETEKSI",
              f"Koordinat: {lat:.6f}, {lon:.6f} (akurasi biasanya ±5-20 m). "
              f"Buka di peta: {meta.map_link}", 50)
        # Home-work inference hint: repeated GPS in one area = rumah/kantor
        r.add("🔴", "PEMETAAN LOKASI BERTAHAP",
              "Kalau kamu sering share foto dari satu titik yang sama, orang "
              "bisa menyimpulkan itu rumah atau kantor kamu.", 10)
    else:
        r.add("🟢", "Tidak ada GPS", "Koordinat lokasi tidak dibawa file ini.", 0)

    # 2. Waktu
    if meta.datetime_taken:
        m = re.search(r"(\d{4}[:-]\d{2}[:-]\d{2}) (\d{2}):(\d{2})", meta.datetime_taken)
        if m:
            date, hh, mm = m.group(1), int(m.group(2)), int(m.group(3))
            if hh in CURIOUS_HOURS:
                r.add("🟡", "POLA JAM BEGADANG",
                      f"Foto diambil {date} pukul {hh:02d}:{mm:02d}. Kalau ini "
                      "kebiasaanmu, orang tahu kamu masih aktif jam segini.", 10)
            elif hh in WORK_HOURS:
                r.add("🟡", "JEJAK WAKTU",
                      f"Foto diambil {date} pukul {hh:02d}:{mm:02d} — jam kerja "
                      "umum. Bisa dipakai untuk menebak kapan kamu di mana.", 8)
            else:
                r.add("🟡", "JEJAK WAKTU", f"Foto diambil {date} pukul {hh:02d}:{mm:02d}.", 6)
    else:
        r.add("🟢", "Tidak ada jejak waktu", "Tanggal/jam pengambilan tidak dibawa file.", 0)

    # 3. Perangkat
    if meta.camera:
        r.add("🟡", "PERANGKAT TERIDENTIFIKASI",
              f"Kamera/perangkat: {meta.camera}. Mengungkap status ekonomi & "
              "kebiasaan gadget kamu.", 10)

    # 4. Software
    if meta.software:
        r.add("🟡", "SOFTWARE PENGGUNA",
              f"Editor/software: {meta.software}. Bisa mengungkap profesi atau "
              "kebiasaan editing.", 6)

    # 5. Nomor seri kamera — bukti kepenggunaan
    if meta.serial:
        r.add("🟠", "NOMOR SERI KAMERA",
              f"Serial: {meta.serial}. Semua foto dari kamera ini bisa "
              "saling dihubungkan oleh orang yang mengoleksinya.", 8)

    # 6. AI disclosure
    if is_ai:
        r.add("🟠", "GAMBAR BUKAN FOTO ASLI",
              "Gambar ini ber-sinyal AI-generated. Kalau dipakai orang lain, "
              "wajah/objeknya kemungkinan bukan nyata — waspadai penyalahgunaan.",
              5)

    # 7. File already clean?
    if meta.count <= 2:
        r.add("🟢", "File sudah bersih (atau sengaja dihapus)",
              "Sangat sedikit metadata. Bisa jadi platform tujuan sudah "
              "memangkasnya, atau exiftool pernah lewat di sini.", 0)

    # Level & summary
    if r.score >= 60:
        r.level = "BAHAYA"
        r.summary = "JANGAN dibagikan apa adanya — bersihkan dulu dengan `frack clean`."
    elif r.score >= 30:
        r.level = "WASPADA"
        r.summary = "Ada kebocoran yang layak disayangkan — pertimbangkan `frack clean`."
    else:
        r.level = "AMAN"
        r.summary = "Relatif aman untuk dibagikan."
    return r
