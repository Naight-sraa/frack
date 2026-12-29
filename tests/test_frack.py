"""Tests for Frack core logic — offline, generates its own test images."""
import io
from pathlib import Path

import pytest
from PIL import Image

from frack.frack_ai import AiResult, _classify_text, _keyword_hits, _extract_prompt
from frack.frack_exif import read_metadata, _dms_to_dec
from frack.frack_report import build_report
from frack.frack_clean import clean_file


def make_jpeg(tmp_path, gps=None, software=None, datetime_original=None,
              model=None, serial=None, user_comment=None) -> Path:
    img = Image.new("RGB", (24, 24), (10, 60, 200))
    p = tmp_path / "t.jpg"
    img.save(p, "JPEG")
    exif_dict = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}}
    if software:
        exif_dict["0th"][0x0131] = software
    if model:
        exif_dict["0th"][0x0110] = model
    if datetime_original:
        exif_dict["Exif"][0x9003] = datetime_original
    if serial:
        exif_dict["Exif"][0xA431] = serial
    if user_comment:
        exif_dict["Exif"][0x9286] = b"UNICODE\x00" + user_comment.encode("utf-16-le")
    if gps:
        lat_ref, lat, lon_ref, lon = gps
        exif_dict["GPS"][1] = lat_ref
        exif_dict["GPS"][2] = tuple((int(v * 100), 100) for v in lat)
        exif_dict["GPS"][3] = lon_ref
        exif_dict["GPS"][4] = tuple((int(v * 100), 100) for v in lon)
    if any(exif_dict.values()):
        import piexif
        img.save(p, "JPEG", exif=piexif.dump(exif_dict))
    return p


def make_png_with_prompt(tmp_path, prompt_text: str) -> Path:
    from PIL import PngImagePlugin
    img = Image.new("RGB", (24, 24), (200, 10, 10))
    info = PngImagePlugin.PngInfo()
    info.add_text("prompt", prompt_text)
    info.add_text("software", "Automatic1111")
    p = tmp_path / "t.png"
    img.save(p, "PNG", pnginfo=info)
    return p


# ---------------- AI classification ----------------

def test_keyword_hits_basic():
    hits = _keyword_hits("made with Stable Diffusion XL via ComfyUI")
    assert "stable diffusion" in hits
    assert "comfyui" in hits


def test_classify_text_prompt_extraction():
    blob = ("a cat in space\n"
            "Negative prompt: blurry\n"
            "Steps: 20, Sampler: DPM++ 2M, Model: sdxl")
    hits, prompt, neg = _classify_text(blob)
    assert prompt == "a cat in space"
    assert neg == "blurry"
    assert "sdxl" in hits


def test_ai_detected_on_png_prompt(tmp_path):
    from frack.frack_ai import analyze
    p = make_png_with_prompt(tmp_path, "beautiful landscape, masterpiece\n"
                                       "Negative prompt: bad\nSteps: 30")
    res = analyze(p)
    assert res.is_ai is True
    assert "beautiful landscape" in res.prompt


def test_normal_photo_is_not_ai(tmp_path):
    from frack.frack_ai import analyze
    p = make_jpeg(tmp_path, model="Canon EOS R6")
    res = analyze(p)
    assert res.is_ai is False


# ---------------- EXIF reader ----------------

def test_read_metadata_camera_and_software(tmp_path):
    p = make_jpeg(tmp_path, software="Lightroom", model="iPhone 15")
    meta = read_metadata(p)
    assert "Lightroom" in meta.software
    assert "iPhone 15" in meta.camera
    assert meta.count > 0


def test_gps_parsed_to_decimal_and_map_link(tmp_path):
    p = make_jpeg(tmp_path, gps=(b"N", (6.0, 12.0, 0.0), b"W", (106.0, 48.0, 0.0)))
    meta = read_metadata(p)
    assert meta.gps_dec is not None
    lat, lon = meta.gps_dec
    assert lat == pytest.approx(6.2, abs=1e-6)
    assert lon == pytest.approx(-106.8, abs=1e-6)
    assert "google.com/maps" in meta.map_link


def test_dms_negative_refs():
    assert _dms_to_dec([(1, 1), (0, 1), (0, 1)], "S") == -1.0
    assert _dms_to_dec([(1, 1), (0, 1), (0, 1)], "N") == 1.0


def test_png_text_chunks_listed(tmp_path):
    p = make_png_with_prompt(tmp_path, "hello")
    meta = read_metadata(p)
    tags = [i["tag"] for i in meta.items]
    assert "prompt" in tags


# ---------------- Laporan Preman ----------------

def test_preman_bahaya_when_gps(tmp_path):
    p = make_jpeg(tmp_path, gps=(b"N", (6.0, 12.0, 0.0), b"E", (106.0, 48.0, 0.0)),
                  datetime_original="2026:12:23 02:15:00")
    meta = read_metadata(p)
    r = build_report(meta)
    assert r.level == "BAHAYA"
    titles = [t for _, t, _ in r.findings]
    assert any("LOCATION" in t for t in titles)
    assert any("LATE-NIGHT" in t for t in titles)


def test_preman_aman_when_clean(tmp_path):
    p = make_jpeg(tmp_path)
    r = build_report(read_metadata(p))
    assert r.level == "AMAN"
    assert r.score < 30


def test_preman_ai_note(tmp_path):
    p = make_jpeg(tmp_path)
    r = build_report(read_metadata(p), is_ai=True)
    assert any("NOT A REAL PHOTO" in t for _, t, _ in r.findings)


# ---------------- Cleaner ----------------

def test_clean_jpeg_removes_gps_and_exif(tmp_path):
    src = make_jpeg(tmp_path, gps=(b"N", (6.0, 12.0, 0.0), b"E", (106.0, 48.0, 0.0)),
                    software="Lightroom", datetime_original="2026:12:23 10:00:00")
    out = tmp_path / "clean.jpg"
    res = clean_file(src, out)
    assert res.gps_before is True
    assert res.gps_after is False
    assert res.verified is True
    assert res.items_after <= 2


def test_clean_png_drops_text_chunks(tmp_path):
    src = make_png_with_prompt(tmp_path, "secret prompt")
    out = tmp_path / "clean.png"
    res = clean_file(src, out)
    assert res.items_before >= 2
    assert res.items_after <= 2
    assert res.verified is True


def test_clean_original_untouched(tmp_path):
    src = make_jpeg(tmp_path, software="Lightroom")
    out = tmp_path / "clean.jpg"
    clean_file(src, out)
    assert read_metadata(src).software == "Lightroom"  # src intact
