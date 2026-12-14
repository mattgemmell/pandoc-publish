#!/usr/bin/env python
# Usage: Run this script with the "-h" flag for brief help.
# Optional companion to build-book.py: after building the print PDF,
# use the final page count to size a KDP paperback cover wraparound.
# Licensed under GPL-3.0, the same licence as the rest of pandoc publish.

"""KDP paperback preflight helper: spine width, gutter, cover size, checklist.

Formulas are Amazon KDP's published paperback figures (checked Dec 2026):
spine width = page count x per-page paper thickness, and the inside
(gutter) margin minimum rises in page-count bands. KDP can change its
specs, so verify against KDP Help and Print Previewer before uploading.
This tool is not affiliated with Amazon.
"""

from __future__ import annotations

import argparse
import json
import sys

# Per-page paper thickness in inches, by KDP interior/paper option.
PAPER_THICKNESS_IN = {
    "white": 0.002252,           # black ink, white paper
    "cream": 0.0025,             # black ink, cream paper
    "groundwood": 0.00235,       # black ink, groundwood paper
    "standard-color": 0.002252,  # standard color, white paper
    "premium-color": 0.002347,   # premium color paper
}

MIN_PAGES = 24
MAX_PAGES = 828
BLEED_IN = 0.125
# KDP allows spine text from 79 pages; in practice plan on 80 or more,
# because an odd final count is rounded up and narrow spines drift.
SPINE_TEXT_MIN_PAGES = 79

# (max pages in band, minimum inside/gutter margin in inches)
GUTTER_BANDS = [
    (150, 0.375),
    (300, 0.5),
    (500, 0.625),
    (700, 0.75),
    (828, 0.875),
]


def _validate_pages(pages: int) -> None:
    if not isinstance(pages, int) or isinstance(pages, bool):
        raise ValueError("page count must be a whole number")
    if pages < MIN_PAGES or pages > MAX_PAGES:
        raise ValueError(
            f"KDP paperbacks run {MIN_PAGES} to {MAX_PAGES} pages; got {pages}"
        )


def effective_pages(pages: int) -> int:
    """KDP rounds the page count up to an even number."""
    _validate_pages(pages)
    return pages if pages % 2 == 0 else pages + 1


def spine_width_in(pages: int, paper: str) -> float:
    """Spine width in inches for the final (even-rounded) page count."""
    if paper not in PAPER_THICKNESS_IN:
        raise ValueError(
            f"unknown paper {paper!r}; choose one of {sorted(PAPER_THICKNESS_IN)}"
        )
    return effective_pages(pages) * PAPER_THICKNESS_IN[paper]


def gutter_guidance(pages: int, bleed: bool = False) -> dict:
    """KDP minimum margins for this page count, plus a comfort suggestion.

    The minimums are KDP's. The suggested gutter (minimum + 0.125 in) is
    this tool's readability suggestion, not a KDP rule: pages curve into
    the binding, so text set exactly at the minimum can feel tight.
    """
    eff = effective_pages(pages)
    gutter_min = next(g for limit, g in GUTTER_BANDS if eff <= limit)
    band_start = MIN_PAGES
    for limit, g in GUTTER_BANDS:
        if eff <= limit:
            band = (band_start, limit)
            break
        band_start = limit + 1
    return {
        "pages": pages,
        "effective_pages": eff,
        "page_count_band": list(band),
        "gutter_min_in": gutter_min,
        "gutter_suggested_in": round(gutter_min + 0.125, 4),
        "outside_top_bottom_min_in": 0.375 if bleed else 0.25,
        "bleed": bleed,
    }


def cover_size_in(trim_w: float, trim_h: float, pages: int, paper: str) -> dict:
    """Full-wrap paperback cover size: bleed + back + spine + front + bleed."""
    if trim_w <= 0 or trim_h <= 0:
        raise ValueError("trim width and height must be positive")
    spine = spine_width_in(pages, paper)
    return {
        "trim_in": [trim_w, trim_h],
        "pages": pages,
        "effective_pages": effective_pages(pages),
        "paper": paper,
        "spine_in": round(spine, 4),
        "spine_mm": round(spine * 25.4, 2),
        "bleed_in": BLEED_IN,
        "cover_width_in": round(BLEED_IN + trim_w + spine + trim_w + BLEED_IN, 4),
        "cover_height_in": round(trim_h + 2 * BLEED_IN, 4),
        "spine_text_allowed": effective_pages(pages) >= SPINE_TEXT_MIN_PAGES,
    }


def parse_trim(text: str) -> tuple[float, float]:
    """Parse a trim size like '6x9' or '5.5x8.5' (inches)."""
    parts = text.lower().replace("*", "x").split("x")
    if len(parts) != 2:
        raise ValueError(f"trim must look like 6x9; got {text!r}")
    try:
        w, h = float(parts[0]), float(parts[1])
    except ValueError:
        raise ValueError(f"trim must look like 6x9; got {text!r}") from None
    if w <= 0 or h <= 0:
        raise ValueError("trim width and height must be positive")
    return w, h


def build_checklist(
    pages: int,
    paper: str = "white",
    trim: str = "5x8",
    bleed: bool = False,
    title: str = "My book",
) -> str:
    """A markdown preflight checklist with this book's numbers filled in."""
    trim_w, trim_h = parse_trim(trim)
    cover = cover_size_in(trim_w, trim_h, pages, paper)
    g = gutter_guidance(pages, bleed=bleed)
    spine_note = (
        "Spine text is allowed at this page count; keep it clear of both "
        "folds (at least 0.0625 in each side) and expect slight drift."
        if cover["spine_text_allowed"]
        else "No spine text at this page count (KDP needs 79+ pages); "
        "leave the spine blank or use a small centered mark only if KDP "
        "Print Previewer accepts it."
    )
    bleed_line = (
        "Interior uses bleed: pages are trim + 0.125 in on top, bottom, "
        "and outside edge; images meant to bleed extend to the bleed edge."
        if bleed
        else "Interior has no bleed: nothing important sits within the "
        "outside/top/bottom minimum margin of the trim edge."
    )
    lines = [
        f"# KDP paperback preflight: {title}",
        "",
        f"- Trim: {trim_w:g} x {trim_h:g} in",
        f"- Paper: {paper}",
        f"- Final interior pages: {pages} "
        f"(KDP counts {cover['effective_pages']} after rounding up to even)",
        f"- Spine width: {cover['spine_in']:.4f} in ({cover['spine_mm']:.2f} mm)",
        f"- Full cover size: {cover['cover_width_in']:.4f} x "
        f"{cover['cover_height_in']:.4f} in (includes 0.125 in bleed)",
        f"- Inside (gutter) margin minimum: {g['gutter_min_in']:g} in "
        f"(band {g['page_count_band'][0]}-{g['page_count_band'][1]} pages); "
        f"this tool suggests {g['gutter_suggested_in']:g} in for comfort",
        f"- Outside/top/bottom margin minimum: "
        f"{g['outside_top_bottom_min_in']:g} in",
        "",
        "## Interior",
        "",
        "- [ ] Page count above is from the final exported interior PDF, "
        "not an earlier draft. If it changes, recompute spine and gutter.",
        "- [ ] Trim size in the interior PDF matches the trim chosen in "
        "KDP metadata exactly.",
        f"- [ ] Gutter margin is at least {g['gutter_min_in']:g} in on "
        "every page, mirrored correctly for left and right pages.",
        f"- [ ] {bleed_line}",
        "- [ ] All fonts embedded (check in a PDF inspector, do not assume).",
        "- [ ] Images are 300 DPI at their printed size; no stretched or "
        "pixelated art.",
        "- [ ] Chapter openings, running heads, and page numbers are "
        "consistent; no heading stranded at the bottom of a page.",
        "- [ ] Front matter, copyright page, and table of contents page "
        "numbers match the final pagination.",
        "",
        "## Cover",
        "",
        f"- [ ] Cover PDF is one page, {cover['cover_width_in']:.4f} x "
        f"{cover['cover_height_in']:.4f} in, back + spine + front.",
        f"- [ ] Spine is {cover['spine_in']:.4f} in for {paper} paper at "
        f"{cover['effective_pages']} pages, recomputed after the last "
        "interior change.",
        f"- [ ] {spine_note}",
        "- [ ] Barcode area on the back cover is left clear (KDP places "
        "the barcode; keep text and art out of that box).",
        "- [ ] Cover fonts embedded or outlined; cover image 300 DPI.",
        "- [ ] Nothing important within 0.125 in of any trim edge.",
        "",
        "## Upload and proof",
        "",
        "- [ ] KDP Print Previewer shows no margin, bleed, or spine errors.",
        "- [ ] Metadata (title, author, trim, paper, bleed setting) "
        "matches the files uploaded.",
        "- [ ] A physical proof is ordered and read before launch. "
        "Screens forgive what paper does not.",
        "- [ ] Spine, gutter, and trim numbers recorded with the final "
        "files, so the next edition starts from evidence.",
        "",
    ]
    return "\n".join(lines)


def _add_book_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--pages", type=int, required=True, help="final page count")
    p.add_argument(
        "--paper", choices=sorted(PAPER_THICKNESS_IN), default="white"
    )
    p.add_argument("--trim", default="5x8",
                   help="trim size in inches (default 5x8, as in pdf.css; "
                        "use 6x9 with pdf-6x9.css)")
    p.add_argument("--json", action="store_true", help="print JSON")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="kdp-preflight",
        description="KDP paperback spine, gutter, cover size, and checklist.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_spine = sub.add_parser("spine", help="spine width by pages and paper")
    _add_book_args(p_spine)

    p_gutter = sub.add_parser("gutter", help="gutter/margin guidance")
    p_gutter.add_argument("--pages", type=int, required=True)
    p_gutter.add_argument("--bleed", action="store_true")
    p_gutter.add_argument("--json", action="store_true")

    p_cover = sub.add_parser("cover", help="full-wrap cover dimensions")
    _add_book_args(p_cover)

    p_check = sub.add_parser("checklist", help="print a preflight checklist")
    _add_book_args(p_check)
    p_check.add_argument("--bleed", action="store_true")
    p_check.add_argument("--title", default="My book")
    p_check.add_argument("--out", help="write checklist to this file instead")

    args = parser.parse_args(argv)
    try:
        if args.command == "spine":
            result = {
                "pages": args.pages,
                "effective_pages": effective_pages(args.pages),
                "paper": args.paper,
                "per_page_in": PAPER_THICKNESS_IN[args.paper],
                "spine_in": round(spine_width_in(args.pages, args.paper), 4),
                "spine_mm": round(spine_width_in(args.pages, args.paper) * 25.4, 2),
            }
        elif args.command == "gutter":
            result = gutter_guidance(args.pages, bleed=args.bleed)
        elif args.command == "cover":
            w, h = parse_trim(args.trim)
            result = cover_size_in(w, h, args.pages, args.paper)
        elif args.command == "checklist":
            text = build_checklist(
                args.pages,
                paper=args.paper,
                trim=args.trim,
                bleed=args.bleed,
                title=args.title,
            )
            if args.out:
                with open(args.out, "w", encoding="utf-8") as fh:
                    fh.write(text)
                print(f"wrote {args.out}")
            else:
                print(text, end="")
            return 0
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for key, value in result.items():
            print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
