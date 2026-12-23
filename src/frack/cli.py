"""Frack CLI — Foto tRACKer.

Urutan output (sesuai desain):
  1. Deteksi gambar AI  → "bukan AI" atau "AI + bukti EXIF/prompt AI-nya"
  2. Laporan Preman     → laporan risiko privasi dari sudut pandang stalker
  3. EXIF lengkap       → inventaris metadata lengkap
  4. `frack clean`      → pembersih (command terpisah, dengan verifikasi)
"""
import json as jsonlib
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.rule import Rule
from rich.table import Table

from . import __version__
from .frack_ai import analyze as analyze_ai
from .frack_clean import clean_file
from .frack_exif import read_metadata
from .frack_report import build_report

app = typer.Typer(
    name="frack",
    help="Frack (Foto tRACKer) — apa yang bocor dari fotomu? Deteksi gambar AI, "
         "Laporan Preman, EXIF lengkap, dan pembersih terverifikasi.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()

LEVEL_STYLE = {
    "AMAN": "green",
    "WASPADA": "yellow",
    "BAHAYA": "bold red",
}


def section(title: str) -> None:
    console.print(Rule(f"[bold cyan]{title}[/bold cyan]", style="dim"))


@app.command()
def scan(
    file: Path = typer.Argument(..., exists=True, help="File gambar (JPEG/PNG)"),
    json_out: bool = typer.Option(False, "--json", help="Output mesin-terbaca (JSON)"),
    no_exif: bool = typer.Option(False, "--no-exif", help="Lewati bagian 3 (EXIF lengkap)"),
):
    """Analisis gambar: 1) deteksi AI  2) Laporan Preman  3) EXIF lengkap."""
    console.print(Rule(f"[bold]Frack — Foto tRACKer[/bold] · {file.name}"))
    console.print(f"[dim]file: {file} · ukuran: {file.stat().st_size:,} bytes[/dim]\n")

    meta = read_metadata(file)
    ai = analyze_ai(file)
    preman = build_report(meta, is_ai=ai.is_ai)

    if json_out:
        payload = {
            "file": str(file), "format": meta.fmt,
            "ai": {
                "is_ai": ai.is_ai, "keyakinan": ai.confidence,
                "generator": ai.generator, "prompt": ai.prompt,
                "negative_prompt": ai.negative_prompt, "bukti": ai.evidence,
                "c2pa": ai.c2pa,
            },
            "preman": {
                "skor": preman.score, "level": preman.level,
                "ringkasan": preman.summary,
                "temuan": [{"ikon": i, "judul": t, "detail": d}
                           for i, t, d in preman.findings],
            },
            "metadata": {
                "jumlah": meta.count, "gps": meta.gps_dec, "tautan_peta": meta.map_link,
                "waktu_ambil": meta.datetime_taken, "kamera": meta.camera,
                "software": meta.software, "nomor_seri": meta.serial,
                "item": meta.items,
            },
        }
        console.print_json(jsonlib.dumps(payload, indent=2, ensure_ascii=False, default=str))
        return

    # ---- 1. DETEKSI GAMBAR AI ----
    section("1 · DETEKSI GAMBAR AI")
    t = Table(show_header=False, box=None)
    t.add_column(width=24)
    t.add_column(overflow="fold")
    if ai.is_ai:
        t.add_row("[bold red]🔴 GAMBAR INI AI[/bold red]",
                  f"Generator (dugaan): [bold]{ai.generator or 'tidak diketahui'}[/bold] "
                  f"(keyakinan: {ai.confidence})")
        for ev in ai.evidence:
            t.add_row("  📌 Bukti", ev)
        if ai.prompt:
            t.add_row("  💬 Prompt AI", ai.prompt)
        if ai.negative_prompt:
            t.add_row("  🚫 Negative prompt", ai.negative_prompt)
        if ai.c2pa:
            t.add_row("  🪪", "C2PA Content Credentials ada di file ini")
    else:
        t.add_row("[bold green]🟢 GAMBAR INI BUKAN AI[/bold green]",
                  "Tidak ada sinyal metadata AI (prompt generator, C2PA, "
                  "keyword tools generatif).")
    for n in ai.notes:
        t.add_row("[dim]ℹ[/dim]", f"[dim]{n}[/dim]")
    console.print(t)

    # ---- 2. LAPORAN PREMAN ----
    section("2 · LAPORAN PREMAN — apa yang bisa dilihat orang jahat")
    if preman.findings:
        for icon, title, detail in preman.findings:
            console.print(f"  {icon}  [bold]{title}[/bold]")
            console.print(f"      {detail}\n")
    style = LEVEL_STYLE.get(preman.level, "white")
    console.print(f"  [bold]Skor risiko privasi: {preman.score}/100 — "
                  f"[{style}]{preman.level}[/{style}][/bold]")
    console.print(f"  [dim]{preman.summary}[/dim]\n")

    # ---- 3. EXIF LENGKAP ----
    if not no_exif:
        section("3 · METADATA LENGKAP")
        if meta.count == 0:
            console.print("[dim]Tidak ada metadata terbaca di file ini.[/dim]")
        else:
            t = Table(show_header=True, header_style="bold", box=None)
            t.add_column("Grup", style="bold", width=6)
            t.add_column("Tag", style="bold")
            t.add_column("Nilai", overflow="fold")
            for item in meta.items:
                val = str(item["value"])
                if len(val) > 300:
                    val = val[:300] + "…"
                t.add_row(item["group"], item["tag"], val)
            console.print(t)
        console.print(f"\n[dim]{meta.count} item metadata · "
                      f"GPS: {'ADA' if meta.gps_dec else 'tidak ada'} · "
                      f"kamera: {meta.camera or '-'} · "
                      f"software: {meta.software or '-'}[/dim]")

    console.print(f"\n[dim]Bersihkan metadata → [bold]frack clean \"{file}\" -o clean.jpg[/bold]"
                  f" · frack {__version__}[/dim]")


@app.command()
def clean(
    file: Path = typer.Argument(..., exists=True, help="File gambar (JPEG/PNG)"),
    out: Path = typer.Option(None, "--out", "-o", help="Lokasi output (bawaan: <nama>_clean.<ext>)"),
):
    """Hapus metadata dan verifikasi hasilnya (perbandingan sebelum/sesudah)."""
    if out is None:
        out = file.with_name(f"{file.stem}_clean{file.suffix}")
    console.print(Rule(f"[bold]Frack clean[/bold] · {file.name}"))

    res = clean_file(file, out)

    t = Table(show_header=False, box=None)
    t.add_column(width=22)
    t.add_column()
    t.add_row("Output", str(res.out))
    t.add_row("Metadata sebelum", str(res.items_before))
    t.add_row("Metadata sesudah", str(res.items_after))
    t.add_row("GPS sebelum", "🔴 ada" if res.gps_before else "🟢 tidak ada")
    t.add_row("GPS sesudah", "🔴 MASIH ADA ⚠" if res.gps_after else "🟢 hilang")
    t.add_row("Verifikasi",
              "[bold green]✓ bersih[/bold green]" if res.verified
              else "[yellow]periksa catatan[/yellow]")
    for n in res.notes:
        t.add_row("⚠ Catatan", n)
    console.print(t)
    console.print("[dim]File asli tidak diubah — hasil bersih ditulis ke file baru.[/dim]")


@app.command()
def version():
    """Tampilkan versi."""
    console.print(f"frack {__version__}")


if __name__ == "__main__":
    app()
