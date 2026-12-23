"""AI-image detection via metadata signals (passive, no pixel analysis).

Verdict is honest about its limits: we can only detect AI images that LEFT
metadata traces. A stripped AI image looks identical to a stripped camera
photo from metadata alone — and we say so instead of guessing.
"""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

# Generators / tools that leave recognizable metadata strings
AI_KEYWORDS = [
    "stable diffusion", "stable-diffusion", "stablediffusion",
    "midjourney", "dall-e", "dalle", "dall·e",
    "comfyui", "automatic1111", "invokeai", "fooocus", "forge",
    "novelai", "sdxl", "sd1.5", "sd3", "flux.1", "flux1",
    "adobe firefly", "firefly", "generative", "genai",
    "latent diffusion", "openai", "imagen", "grok", "krea", "ideogram",
    "kohya", "animatediff", "controlnet", "lora",
]

# C2PA / IPTC digital-source-type signals (raw byte markers)
C2PA_MARKERS = [
    b"c2pa", b"jumb", b"trainedAlgorithmicMedia",
    b"digitalSourceType", b"ContentCredentials",
]

# PNG text-chunk keys that carry generation parameters
PROMPT_KEYS = ("prompt", "parameters", "negative_prompt", "workflow", "Description")


@dataclass
class AiResult:
    path: str
    is_ai: Optional[bool] = None      # True / False / None (no signal at all)
    confidence: str = "none"          # high / medium / none
    generator: str = ""
    prompt: str = ""
    negative_prompt: str = ""
    evidence: List[str] = field(default_factory=list)
    c2pa: bool = False                # content credentials present
    notes: List[str] = field(default_factory=list)


def _keyword_hits(text: str) -> List[str]:
    low = text.lower()
    return sorted({k for k in AI_KEYWORDS if k in low})


def _extract_prompt(text: str) -> str:
    """Automatic1111 'parameters' blobs: first line is the prompt."""
    m = re.search(r"^(.{5,600}?)(?:\nNegative prompt:|\nSteps:)", text, re.M | re.S)
    if m:
        return m.group(1).strip()
    return text.strip()[:400]


def _classify_text(text: str) -> tuple:
    hits = _keyword_hits(text)
    prompt = ""
    neg = ""
    if "negative prompt" in text.lower() or re.search(r"\nSteps: \d", text):
        prompt = _extract_prompt(text)
        m = re.search(r"Negative prompt:\s*(.+?)(?:\nSteps:|$)", text, re.S)
        neg = m.group(1).strip()[:300] if m else ""
    return hits, prompt, neg


def read_text_signals(path: Path) -> str:
    """Collect every text-ish metadata payload from the file."""
    from PIL import Image
    chunks: List[str] = []

    # PNG tEXt/iTXt chunks (Automatic1111, NovelAI, ComfyUI workflows)
    try:
        img = Image.open(path)
        for k, v in (img.info or {}).items():
            if isinstance(v, str):
                chunks.append(f"{k}: {v}")
        img.close()
    except Exception:
        pass

    # JPEG EXIF text fields + raw byte scan (XMP, APP segments, JSON blobs)
    try:
        raw = path.read_bytes()[:2 * 1024 * 1024]
        try:
            import piexif
            exif = piexif.load(str(path))
            for group in ("0th", "Exif", "1st"):
                for tag_id, val in exif.get(group, {}).items():
                    if isinstance(val, bytes):
                        try:
                            chunks.append(val.decode("utf-16-le", errors="ignore"))
                            chunks.append(val.decode("utf-8", errors="ignore"))
                        except Exception:
                            pass
                    elif isinstance(val, str):
                        chunks.append(val)
        except Exception:
            pass
        chunks.append(raw.decode("latin-1", errors="ignore"))
    except Exception:
        pass

    return "\n".join(c for c in chunks if c)


def analyze(path: Path) -> AiResult:
    from PIL import Image
    res = AiResult(path=str(path))
    try:
        fmt = (Image.open(path).format or "").upper()
    except Exception:
        res.notes.append("file tidak bisa dibuka sebagai gambar")
        return res

    text = read_text_signals(path)
    low = text.lower()

    # 1. C2PA / content credentials (raw byte markers)
    res.c2pa = any(m in text.encode("latin-1", errors="ignore") for m in C2PA_MARKERS)
    if res.c2pa:
        res.evidence.append("C2PA Content Credentials terdeteksi di file")

    # 2. Keyword hits in text metadata
    hits, prompt, neg = _classify_text(text)
    if hits:
        res.evidence.append(f"keyword AI di metadata: {', '.join(hits[:6])}")

    # 3. PNG generation-parameter chunks
    if fmt == "PNG":
        info = {}
        try:
            img = Image.open(path)
            info = dict(img.info or {})
            img.close()
        except Exception:
            pass
        for key in PROMPT_KEYS:
            if key in info and isinstance(info[key], str):
                p_hits, p_prompt, p_neg = _classify_text(info[key])
                if p_hits or key.lower() in ("prompt", "parameters", "workflow"):
                    res.evidence.append(f"chunk PNG '{key}' memuat parameter generasi")
                    if not prompt and p_prompt:
                        prompt = p_prompt
                    if not neg and p_neg:
                        neg = p_neg

    res.prompt = prompt[:400]
    res.negative_prompt = neg[:300]

    # Verdict: only claim AI when we actually saw signals
    if res.c2pa and hits:
        res.is_ai, res.confidence = True, "high"
    elif res.c2pa or hits or res.prompt:
        res.is_ai, res.confidence = True, "medium"
    else:
        res.is_ai, res.confidence = False, "none"

    if res.is_ai:
        gen = hits[0] if hits else ("C2PA-signed" if res.c2pa else "unknown")
        res.generator = gen.title()

    res.notes.append(
        "Deteksi berbasis metadata: gambar AI yang sudah di-strip tetap tidak "
        "terdeteksi — ini keterbatasan yang jujur, bukan klaim forensik piksel."
    )
    return res
