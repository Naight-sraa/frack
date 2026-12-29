# Frack

> **F**oto t**RACK**er — what does your photo *leak*?

**Frack** is a privacy-focused photo analyzer with four stages, in one command:

1. **AI-image detection** — is this image AI-generated? If yes, it shows the evidence: the probable generator and, when present, the *actual generation prompt* left in the metadata (Automatic1111/ComfyUI/NovelAI/C2PA Content Credentials).
2. **Apa Bahayanya?** ("what's the danger?") — what a bad actor could learn from this file, in plain language, with a 0–100 privacy risk score.
3. **Full metadata inventory** — every EXIF/text tag, grouped and readable.
4. **`frack clean`** — strip the metadata, *then verify* the output file is actually clean (before/after comparison, GPS check).

```
🔴 THIS IMAGE IS AI      generator: Stable Diffusion    prompt: "beautiful landscape..."
🔴 DEVICE LOCATION       -6.28, 106.81 — ±5 m — open on a map
🟡 LATE-NIGHT PATTERN    taken at 02:14 — strangers know you're active at these hours
Privacy risk score: 82/100 — BAHAYA
```

Risk levels stay in Indonesian on purpose — **AMAN / WASPADA / BAHAYA** — part of the tool's identity.

## Why Frack?

Most EXIF tools show raw tags. Most cleaners say "done" without proof. Frack does three things differently:

1. **It translates metadata into threat.** `GPSLatitude: 6°12'0"` means nothing to most people. *"A stranger can pinpoint a spot ±5 m from your home"* means everything. That's what the **Apa Bahayanya?** report is for.
2. **It detects AI images through metadata forensics** — and is honest about the limit: a *stripped* AI image can't be caught from metadata alone. Frack says so instead of pretending.
3. **Its cleaner verifies itself.** Every `frack clean` ends with a before/after table proving the GPS is really gone. For JPEG it's **lossless**: APP1 segments are cut at the byte level, no re-encoding, no quality loss.

## Install

```bash
git clone https://github.com/<you>/frack.git
cd frack
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Usage

```bash
# The main event: 3-stage analysis in output order
frack scan photo.jpg

# Skip the long metadata table
frack scan photo.jpg --no-exif

# Machine-readable
frack scan photo.jpg --json

# Stage 4: strip metadata to a NEW file (original untouched) + verification
frack clean photo.jpg -o clean.jpg
```

Example `frack scan` (sections in order):

```
── 1 · AI IMAGE DETECTION ──
🔴 THIS IMAGE IS AI   generator: Automatic1111 (confidence: medium)
  📌 Evidence  AI keywords in metadata: automatic1111, sdxl
  💬 AI prompt  beautiful landscape, golden hour, masterpiece

── 2 · APA BAHAYANYA? ──
  🔴 DEVICE LOCATION DETECTED ...
  🟡 LATE-NIGHT PATTERN ...
  Privacy risk score: 82/100 — BAHAYA

── 3 · FULL METADATA ──
  Group   Tag              Value
  0th     Make             Apple
  GPS     GPSLatitude      ...
```

## How AI detection works (and its honest limits)

| Signal | Source |
|---|---|
| Prompt / parameters chunks | PNG `tEXt` (`prompt`, `parameters`, `workflow`) — Automatic1111, NovelAI, ComfyUI |
| Generator keywords | EXIF `Software`/`UserComment`/`ImageDescription` — "Stable Diffusion", "Midjourney", "Firefly", … |
| C2PA Content Credentials | raw byte markers (`c2pa`, `jumb`, `trainedAlgorithmicMedia`) |

**Limit (stated, not hidden):** detection is metadata-based. If someone strips the metadata, Frack reports "🟢 THIS IMAGE IS NOT AI" based on metadata alone — it refuses to guess from pixels, because pixel-based AI detection produces false accusations against real photos.

## The risk score

| Points | Signal |
|---|---|
| +50 | GPS coordinates present |
| +10 | GPS + the "same place over time" mapping risk |
| +6–10 | timestamp (including late-night pattern) |
| +10 | camera/device model |
| +6 | editing software |
| +8 | camera serial number (links all your photos together) |
| +5 | AI-generated disclosure |

| Score | Level |
|---|---|
| 0–29 | 🟢 AMAN |
| 30–59 | 🟡 WASPADA |
| 60–100 | 🔴 BAHAYA |

## Ethics & legal

Frack is a **defensive, privacy-education tool**. It reads only files you give it; it never uploads, scans others' devices, or claims forensic certainty. Use it on your own files or files you're authorized to analyze. The Apa Bahayanya? report exists to *protect* people — please keep it that way.

## Development

```bash
pip install -e ".[dev]"
pytest -v
```

CI runs the suite on Python 3.9/3.11/3.12 (`.github/workflows/ci.yml`). The test suite generates its own JPEG/PNG fixtures — no network, no binary test files in the repo.

## License

MIT — see [LICENSE](LICENSE).
