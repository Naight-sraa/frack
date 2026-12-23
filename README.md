# Frack

> **F**oto t**RACK**er — apa yang *bocor* dari fotomu?

**Frack** adalah penganalisis privasi foto dengan empat tahap, dalam satu command:

1. **Deteksi gambar AI** — apakah gambar ini dibuat AI? Kalau ya, tools menampilkan buktinya: dugaan generator dan, kalau ada, **prompt generasi aslinya** yang tertinggal di metadata (Automatic1111/ComfyUI/NovelAI/C2PA Content Credentials).
2. **Laporan Preman** — apa yang bisa dipelajari orang jahat dari file ini, dalam bahasa awam, dengan skor risiko privasi 0–100.
3. **Inventaris metadata lengkap** — semua tag EXIF/text, dikelompokkan dan mudah dibaca.
4. **`frack clean`** — bersihkan metadata, *lalu verifikasi* file hasilnya benar-benar bersih (perbandingan sebelum/sesudah, cek GPS).

```
🔴 GAMBAR INI AI      generator: Stable Diffusion      prompt: "beautiful landscape..."
🔴 LOKASI PERANGKAT   -6.28, 106.81 — ±5 m — buka di peta
🟡 POLA JAM BEGADANG  foto diambil 02:14 — orang tahu kamu aktif jam segini
Skor risiko privasi: 82/100 — BAHAYA
```

## Kenapa Frack?

Kebanyakan tools EXIF cuma menampilkan tag mentah. Kebanyakan cleaner bilang "selesai" tanpa bukti. Frack melakukan tiga hal berbeda:

1. **Menerjemahkan metadata menjadi ancaman.** `GPSLatitude: 6°12'0"` tidak berarti apa-apa bagi kebanyakan orang. *"Orang asing bisa tahu titik ±5m dari rumahmu"* — berarti segalanya.
2. **Mendeteksi gambar AI lewat forensik metadata** — dan jujur soal batasnya: gambar AI yang *sudah dibersihkan* tidak bisa dideteksi dari metadata saja. Frack mengatakannya apa adanya, bukan berpura-pura bisa.
3. **Cleaner-nya memverifikasi diri sendiri.** Setiap `frack clean` ditutup tabel sebelum/sesudah yang membuktikan GPS benar-benar hilang. Untuk JPEG, pemangkasan **lossless** — segmen APP1 dipotong langsung di level bytes, tanpa re-encode yang menurunkan kualitas.

## Instalasi

```bash
git clone https://github.com/<kamu>/frack.git
cd frack
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Cara pakai

```bash
# Analisis lengkap: 3 tahap sesuai urutan output
frack scan foto.jpg

# Lewati tabel EXIF yang panjang
frack scan foto.jpg --no-exif

# Output mesin-terbaca
frack scan foto.jpg --json

# Tahap 4: bersihkan metadata ke file BARU (file asli utuh) + verifikasi
frack clean foto.jpg -o bersih.jpg
```

Contoh `frack scan` (bagian sesuai urutan):

```
── 1 · DETEKSI GAMBAR AI ──
🔴 GAMBAR INI AI   generator: Automatic1111 (keyakinan: medium)
  📌 Bukti  keyword AI di metadata: automatic1111, sdxl
  💬 Prompt AI  beautiful landscape, golden hour, masterpiece

── 2 · LAPORAN PREMAN ──
  🔴 LOKASI PERANGKAT TERDETEKSI ...
  🟡 POLA JAM BEGADANG ...
  Skor risiko privasi: 82/100 — BAHAYA

── 3 · METADATA LENGKAP ──
  Grup   Tag              Nilai
  0th    Make             Apple
  GPS    GPSLatitude      ...
```

## Cara kerja deteksi AI (dan batas jujurnya)

| Sinyal | Sumber |
|---|---|
| Chunk prompt / parameters | PNG `tEXt` (`prompt`, `parameters`, `workflow`) — Automatic1111, NovelAI, ComfyUI |
| Keyword generator | EXIF `Software`/`UserComment`/`ImageDescription` — "Stable Diffusion", "Midjourney", "Firefly", … |
| C2PA Content Credentials | marker bytes mentah (`c2pa`, `jumb`, `trainedAlgorithmicMedia`) |

**Batas (dinyatakan, bukan disembunyikan):** deteksi berbasis metadata. Kalau seseorang membersihkan metadata-nya, Frack melapor "🟢 GAMBAR INI BUKAN AI (berdasarkan sinyal metadata)" — dia menolak menebak dari piksel, karena deteksi AI berbasis piksel rawan salah tuduh ke foto asli.

## Skor risiko

| Poin | Sinyal |
|---|---|
| +50 | Koordinat GPS ada |
| +10 | GPS + risiko pemetaan "titik yang sama berulang" |
| +6–10 | Timestamp (termasuk pola jam dini hari) |
| +10 | Model kamera/perangkat |
| +6 | Software editing |
| +8 | Nomor seri kamera (menghubungkan semua fotomu) |
| +5 | Pernyataan gambar AI |

| Skor | Level |
|---|---|
| 0–29 | 🟢 AMAN |
| 30–59 | 🟡 WASPADA |
| 60–100 | 🔴 BAHAYA |

## Etika & legal

Frack adalah alat **defensif untuk edukasi privasi**. Dia hanya membaca file yang kamu berikan; tidak pernah mengunggah, memindai perangkat orang lain, atau mengklaim kepastian forensik. Gunakan pada file milikmu sendiri atau file yang kamu beri otorisasi untuk dianalisis. Laporan Preman ada untuk **melindungi** orang — tolong tetap seperti itu.

## Pengembangan

```bash
pip install -e ".[dev]"
pytest -v
```

CI menjalankan tes di Python 3.9/3.11/3.12 (`.github/workflows/ci.yml`). Test suite membuat fixture JPEG/PNG-nya sendiri — tanpa jaringan, tanpa file biner di repo.

## Lisensi

MIT — lihat [LICENSE](LICENSE).
