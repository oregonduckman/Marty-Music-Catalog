#!/usr/bin/env python3
# build_catalog_from_ytdlp_json.py
# Convert yt-dlp JSON output into a clean entries[] JSON and generate a sectioned PDF catalog.
# Version: NO duration column (fast + works great with --flat-playlist)

import argparse
import json
import re
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas


def norm(t: str) -> str:
    return (t or "").strip().casefold()


def get_url(e: Dict[str, Any]) -> str:
    return e.get("url") or e.get("webpage_url") or ""


# Sectioning heuristics (same idea as your final PDF builds)
song_kw = re.compile(r"\b(lesson|tutorial)\b", re.I)
riff_kw = re.compile(r"\b(riff|breakdown)\b", re.I)
theory_kw = re.compile(r"\b(theory|fretboard|caged|triad|mode|modes|arpeggio)\b", re.I)
tech_kw = re.compile(r"\b(lick|technique|tip|practice|scale|pentatonic|blues)\b", re.I)
story_kw = re.compile(r"\b(q&a|qa|story|interview|podcast|live)\b", re.I)

SECTION_ORDER = [
    "Song lessons",
    "Techniques and licks",
    "Riffs and breakdowns",
    "Theory and fretboard",
    "Stories and community",
    "Other",
]


def classify(entries: List[Dict[str, Any]]):
    sections = {k: [] for k in SECTION_ORDER}
    for e in entries:
        t = e.get("title", "") or ""
        d = e.get("description", "") or ""
        txt = t + "\n" + d

        if song_kw.search(t):
            sec = "Song lessons"
        elif riff_kw.search(txt):
            sec = "Riffs and breakdowns"
        elif theory_kw.search(txt):
            sec = "Theory and fretboard"
        elif tech_kw.search(txt):
            sec = "Techniques and licks"
        elif story_kw.search(txt):
            sec = "Stories and community"
        else:
            sec = "Other"
        sections[sec].append(e)

    for k in sections:
        sections[k].sort(key=lambda x: norm(x.get("title", "")))
    return sections


def extract_entries(raw: Any) -> List[Dict[str, Any]]:
    # yt-dlp output shapes vary: usually dict with "entries"
    if isinstance(raw, dict):
        raw_entries = raw.get("entries") or raw.get("items") or []
    elif isinstance(raw, list):
        raw_entries = raw
    else:
        raw_entries = []

    entries: List[Dict[str, Any]] = []
    for it in raw_entries:
        if not isinstance(it, dict):
            continue

        vid = it.get("id") or ""
        title = it.get("title") or it.get("fulltitle") or ""
        desc = it.get("description") or ""

        # yt-dlp sometimes puts a relative URL in "url" for flat entries; normalize to full watch URL when possible
        url = it.get("webpage_url") or it.get("url") or ""
        if url and isinstance(url, str) and url.startswith("http") is False and vid:
            url = f"https://www.youtube.com/watch?v={vid}"
        if not url and vid:
            url = f"https://www.youtube.com/watch?v={vid}"

        entries.append(
            {
                "id": vid,
                "title": title,
                "description": desc,
                "url": url,
            }
        )
    return entries


def build_pdf(entries: List[Dict[str, Any]], out_pdf: str):
    sections = classify(entries)

    ROWS = 36  # more rows since duration column is gone
    c = canvas.Canvas(out_pdf, pagesize=landscape(letter))
    W, H = landscape(letter)
    LEFT = 0.6 * inch
    RIGHT = 10.7 * inch
    TOP = H - 0.6 * inch

    LINK_BLUE = colors.HexColor("#0645AD")

    def draw_link(x: float, y: float, text: str, size: int = 10) -> float:
        # standard internet link style: blue + underline
        c.setFont("Helvetica", size)
        c.setFillColor(LINK_BLUE)
        c.drawString(x, y, text)
        tw = c.stringWidth(text, "Helvetica", size)
        c.setStrokeColor(LINK_BLUE)
        c.setLineWidth(0.5)
        c.line(x, y - 1.5, x + tw, y - 1.5)
        c.setStrokeColor(colors.black)
        c.setFillColor(colors.black)
        return tw

    # Cover (no subscriber/videos/source line)
    c.setFont("Helvetica-Bold", 18)
    c.setFillColor(colors.black)
    c.drawString(LEFT, TOP, "Marty Music - Comprehensive Video Catalog")

    y = TOP - 40
    c.setFont("Helvetica", 10)
    c.drawString(LEFT, y, "How to use this PDF:")
    y -= 16
    c.drawString(LEFT, y, "1) Click any video title to open it on YouTube.")
    y -= 14
    c.drawString(LEFT, y, "2) Use the Table of Contents to jump to a section.")
    y -= 14
    c.drawString(LEFT, y, "3) Use the 'Table of Contents' link in each section header to return to the Table of Contents.")
    y -= 22
    c.setFont("Helvetica-Bold", 10)
    c.drawString(LEFT, y, "Section counts")
    y -= 14
    c.setFont("Helvetica", 10)
    for k in SECTION_ORDER:
        c.drawString(LEFT, y, f"{k}: {len(sections[k])} videos")
        y -= 14
    c.showPage()

    # TOC
    c.bookmarkPage("TOC")
    c.setFont("Helvetica-Bold", 16)
    c.drawString(LEFT, TOP, "Table of Contents")
    y = TOP - 40
    c.setFont("Helvetica", 10)  # user wanted TOC font "same as before" i.e., Helvetica 10
    for k in SECTION_ORDER:
        label = f"{k} ({len(sections[k])})"
        tw = draw_link(LEFT, y, label, 10)
        c.linkRect("", f"SEC_{k}", (LEFT, y - 2, LEFT + tw, y + 10), relative=0, thickness=0)
        y -= 18
    c.showPage()

    # Sections (no duration column)
    for k in SECTION_ORDER:
        c.bookmarkPage(f"SEC_{k}")
        items = sections[k]
        i = 0
        while i < len(items):
            c.setFont("Helvetica-Bold", 16)
            c.setFillColor(colors.black)
            c.drawString(LEFT, TOP, k)

            toc_label = "Table of Contents"
            lw = c.stringWidth(toc_label, "Helvetica", 10)
            x0 = RIGHT - lw
            tw = draw_link(x0, TOP, toc_label, 10)
            c.linkRect("", "TOC", (x0, TOP - 2, x0 + tw, TOP + 12), relative=0, thickness=0)

            y = TOP - 30
            c.setFont("Helvetica-Bold", 9)
            c.drawString(LEFT, y, "#")
            c.drawString(LEFT + 0.6 * inch, y, "Title")
            y -= 14
            c.setFont("Helvetica", 9)

            for _ in range(ROWS):
                if i >= len(items):
                    break
                e = items[i]
                title = (e.get("title", "") or "")[:120]
                url = get_url(e)

                c.setFillColor(colors.black)
                c.drawString(LEFT, y, str(i + 1))

                c.setFillColor(LINK_BLUE)
                c.drawString(LEFT + 0.6 * inch, y, title)
                ttw = c.stringWidth(title, "Helvetica", 9)
                c.setStrokeColor(LINK_BLUE)
                c.setLineWidth(0.5)
                c.line(LEFT + 0.6 * inch, y - 1.5, LEFT + 0.6 * inch + ttw, y - 1.5)

                c.setStrokeColor(colors.black)
                c.setFillColor(colors.black)

                if url:
                    c.linkURL(url, (LEFT + 0.6 * inch, y - 2, LEFT + 0.6 * inch + ttw, y + 10), relative=0)

                y -= 14
                i += 1

            c.showPage()

    c.save()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True, help="Input yt-dlp JSON file (e.g., martymusic_raw.json)")
    ap.add_argument("--out-json", required=True, help="Output normalized JSON (entries[])")
    ap.add_argument("--out-pdf", required=True, help="Output PDF catalog")
    args = ap.parse_args()

    with open(args.inp, "r", encoding="utf-8") as f:
        raw = json.load(f)

    entries = extract_entries(raw)

    with open(args.out_json, "w", encoding="utf-8") as f:
        json.dump({"entries": entries}, f, indent=2, ensure_ascii=False)

    build_pdf(entries, args.out_pdf)


if __name__ == "__main__":
    main()
