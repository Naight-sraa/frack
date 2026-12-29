"""Frack CLI — Foto tRACKer.

Output order (as designed):
  1. AI detection        → "not AI" or "AI + its AI EXIF/prompt evidence"
  2. Apa Bahayanya?      → privacy risk report from a stalker's point of view
  3. Full metadata       → complete inventory
  4. `frack clean`       → the cleaner (separate command, with verification)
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
    help="Frack (Foto tRACKer) — what does your photo leak? AI-image detection, "
         "the Apa Bahayanya? risk report, full metadata, and a verified cleaner.",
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
    file: Path = typer.Argument(..., exists=True, help="Image file (JPEG/PNG)"),
    json_out: bool = typer.Option(False, "--json", help="Machine-readable output"),
    no_exif: bool = typer.Option(False, "--no-exif", help="Skip section 3 (full metadata)"),
):
    """Analyze an image: 1) AI check  2) Apa Bahayanya?  3) full metadata."""
    console.print(Rule(f"[bold]Frack — Foto tRACKer[/bold] · {file.name}"))
    console.print(f"[dim]file: {file} · size: {file.stat().st_size:,} bytes[/dim]\n")

    meta = read_metadata(file)
    ai = analyze_ai(file)
    preman = build_report(meta, is_ai=bool(ai.is_ai))

    if json_out:
        payload = {
            "file": str(file), "format": meta.fmt,
            "ai": {
                "is_ai": ai.is_ai, "confidence": ai.confidence,
                "generator": ai.generator, "prompt": ai.prompt,
                "negative_prompt": ai.negative_prompt, "evidence": ai.evidence,
                "c2pa": ai.c2pa,
            },
            "apa_bahayanya": {
                "score": preman.score, "level": preman.level,
                "summary": preman.summary,
                "findings": [{"icon": i, "title": t, "detail": d}
                             for i, t, d in preman.findings],
            },
            "metadata": {
                "count": meta.count, "gps": meta.gps_dec, "map_link": meta.map_link,
                "datetime_taken": meta.datetime_taken, "camera": meta.camera,
                "software": meta.software, "serial": meta.serial,
                "items": meta.items,
            },
        }
        console.print_json(jsonlib.dumps(payload, indent=2, ensure_ascii=False, default=str))
        return

    # ---- 1. AI DETECTION ----
    section("1 · AI IMAGE DETECTION")
    t = Table(show_header=False, box=None)
    t.add_column(width=24)
    t.add_column(overflow="fold")
    if ai.is_ai:
        t.add_row("[bold red]🔴 THIS IMAGE IS AI[/bold red]",
                  f"Generator (guess): [bold]{ai.generator or 'unknown'}[/bold] "
                  f"(confidence: {ai.confidence})")
        for ev in ai.evidence:
            t.add_row("  📌 Evidence", ev)
        if ai.prompt:
            t.add_row("  💬 AI prompt", ai.prompt)
        if ai.negative_prompt:
            t.add_row("  🚫 Negative prompt", ai.negative_prompt)
        if ai.c2pa:
            t.add_row("  🪪", "C2PA Content Credentials present in this file")
    else:
        t.add_row("[bold green]🟢 THIS IMAGE IS NOT AI[/bold green]",
                  "No AI metadata signals (generator prompts, C2PA, "
                  "generative-tool keywords).")
    for n in ai.notes:
        t.add_row("[dim]ℹ[/dim]", f"[dim]{n}[/dim]")
    console.print(t)

    # ---- 2. APA BAHAYANYA? ----
    section("2 · APA BAHAYANYA? — what a stranger could learn from this file")
    if preman.findings:
        for icon, title, detail in preman.findings:
            console.print(f"  {icon}  [bold]{title}[/bold]")
            console.print(f"      {detail}\n")
    style = LEVEL_STYLE.get(preman.level, "white")
    console.print(f"  [bold]Privacy risk score: {preman.score}/100 — "
                  f"[{style}]{preman.level}[/{style}][/bold]")
    console.print(f"  [dim]{preman.summary}[/dim]\n")

    # ---- 3. FULL METADATA ----
    if not no_exif:
        section("3 · FULL METADATA")
        if meta.count == 0:
            console.print("[dim]No metadata readable in this file.[/dim]")
        else:
            t = Table(show_header=True, header_style="bold", box=None)
            t.add_column("Group", style="bold", width=6)
            t.add_column("Tag", style="bold")
            t.add_column("Value", overflow="fold")
            for item in meta.items:
                val = str(item["value"])
                if len(val) > 300:
                    val = val[:300] + "…"
                t.add_row(item["group"], item["tag"], val)
            console.print(t)
        console.print(f"\n[dim]{meta.count} metadata items · "
                      f"GPS: {'PRESENT' if meta.gps_dec else 'none'} · "
                      f"camera: {meta.camera or '-'} · "
                      f"software: {meta.software or '-'}[/dim]")

    console.print(f"\n[dim]Strip the metadata → [bold]frack clean \"{file}\" -o clean.jpg[/bold]"
                  f" · frack {__version__}[/dim]")


@app.command()
def clean(
    file: Path = typer.Argument(..., exists=True, help="Image file (JPEG/PNG)"),
    out: Path = typer.Option(None, "--out", "-o", help="Output path (default: <name>_clean.<ext>)"),
):
    """Remove metadata and verify the result (before/after comparison)."""
    if out is None:
        out = file.with_name(f"{file.stem}_clean{file.suffix}")
    console.print(Rule(f"[bold]Frack clean[/bold] · {file.name}"))

    res = clean_file(file, out)

    t = Table(show_header=False, box=None)
    t.add_column(width=22)
    t.add_column()
    t.add_row("Output", str(res.out))
    t.add_row("Metadata before", str(res.items_before))
    t.add_row("Metadata after", str(res.items_after))
    t.add_row("GPS before", "🔴 present" if res.gps_before else "🟢 none")
    t.add_row("GPS after", "🔴 STILL PRESENT ⚠" if res.gps_after else "🟢 gone")
    t.add_row("Verification",
              "[bold green]✓ clean[/bold green]" if res.verified
              else "[yellow]see notes[/yellow]")
    for n in res.notes:
        t.add_row("⚠ Note", n)
    console.print(t)
    console.print("[dim]Original file untouched — the clean copy is written to a new file.[/dim]")


@app.command()
def version():
    """Print version."""
    console.print(f"frack {__version__}")


if __name__ == "__main__":
    app()
