#!/usr/bin/env python3
"""
Sanitize Markdown exported from the web:
- Convert HTML <table> blocks into GFM tables
- (Optional) Convert remaining HTML tags into Markdown (--aggressive)

Requires: beautifulsoup4, markdownify
"""

from __future__ import annotations
import argparse
import pathlib
import re
from typing import List, Tuple, Optional

from bs4 import BeautifulSoup
from markdownify import markdownify as mdify


TABLE_RE = re.compile(r"(?is)<table\b.*?</table>")

# Block/inline tags that often leak into MD exports. We’ll convert these under --aggressive.
HTML_TAGS = [
    "article", "section", "header", "footer", "figure",
    "div", "span", "p", "br", "blockquote", "pre", "code",
    "em", "strong", "i", "b", "u",
    "ul", "ol", "li", "dl", "dt", "dd",
    "h1", "h2", "h3", "h4", "h5", "h6",
]
TAG_RE = re.compile(
    r"(?is)<(?:%s)\b[^>]*>.*?</(?:%s)>" % ("|".join(HTML_TAGS),
                                           "|".join(HTML_TAGS))
)


def _text(el) -> str:
    """Extract plain text from a BeautifulSoup element, collapsing whitespace."""
    if el is None:
        return ""
    t = " ".join(el.stripped_strings)
    return t.replace("\u00a0", " ").strip()


def _calc_col_count(tr) -> int:
    cols = 0
    for cell in tr.find_all(["th", "td"], recursive=False):
        colspan = int(cell.get("colspan", "1") or "1")
        cols += max(colspan, 1)
    return cols


def _table_to_grid(table) -> Tuple[List[List[str]], List[bool]]:
    """
    Convert a <table> to a 2D grid of strings. Returns (rows, is_header_row_flags).
    Basic support for colspan/rowspan: content fills the top-left of its span; GFM
    has no real merges, so we duplicate visually by placing the text in the first cell
    and leaving the rest empty.
    """
    rows = []
    is_header = []

    # Collect <tr> in order (thead, tbody, tfoot are all allowed)
    trs = table.find_all("tr")
    if not trs:
        return [], []

    # Determine width as the max logical column count across rows
    width = max(_calc_col_count(tr) for tr in trs) or 1

    # Build an empty grid with rowspan bookkeeping
    # span_map[r][c] keeps remaining rows to skip for occupied cells
    span_map: List[List[int]] = []

    for tr in trs:
        # prepare new row
        row = [""] * width
        # ensure span_map has same width
        if not span_map:
            span_map = [[0] * width]
        # find next free row index with span_map rows consumed
        # (we always operate on the bottom-most row of span_map)
        if len(span_map) < 1:
            span_map.append([0] * width)

        # Find first free column index while placing cells
        c = 0
        for cell in tr.find_all(["th", "td"], recursive=False):
            while c < width and span_map[-1][c] > 0:
                c += 1
            if c >= width:
                break  # row overflow; ignore extras

            txt = _text(cell)
            colspan = max(int(cell.get("colspan", "1") or "1"), 1)
            rowspan = max(int(cell.get("rowspan", "1") or "1"), 1)

            # place text in top-left cell
            row[c] = txt

            # mark spans: for the current row, columns c..c+colspan-1 will be occupied
            for cc in range(c, min(c + colspan, width)):
                # current row is filled; future (rowspan-1) rows must be blocked
                if rowspan > 1:
                    # extend span_map to include future rows if needed
                    while len(span_map) < rowspan:
                        span_map.append([0] * width)
                    # mark future rows to skip at this column
                    for rr in range(1, rowspan):
                        span_map[rr][cc] += 1
                # advance column pointer across colspan
            c += colspan

        # after placing cells, shift span_map “window” down by one row
        span_map.pop(0)
        if not span_map:
            span_map = [[0] * width]

        rows.append(row)
        # a header row if it contains any <th>
        is_header.append(
            any(h.name == "th" for h in tr.find_all(["th"], recursive=False)))

    # If no explicit header row, treat first row as header to satisfy GFM
    if not any(is_header) and rows:
        is_header[0] = True

    return rows, is_header


def _gfm_table(rows: List[List[str]], is_header: List[bool]) -> str:
    if not rows:
        return ""

    # Check if all rows are headers (common in web exports with duplicate header tables)
    if all(is_header):
        # If all rows are headers and we have more than one identical row, keep only the first
        if len(rows) > 1:
            # Check if all header rows are identical
            first_row = rows[0]
            if all(row == first_row for row in rows[1:]):
                rows = [first_row]
                is_header = [True]

    # Choose header: first row with is_header True; otherwise first row
    try:
        hdr_idx = is_header.index(True)
    except ValueError:
        hdr_idx = 0

    header = rows[hdr_idx]
    # compute max columns (some rows may be shorter due to spans/overflow)
    width = max(len(r) for r in rows)
    # normalize row lengths
    norm = [r + [""] * (width - len(r)) for r in rows]
    header = norm[hdr_idx]

    # Build table lines
    def line(cells: List[str]) -> str:
        return "| " + " | ".join(c.strip().replace("|", "\\|") for c in cells) + " |"

    lines = []
    lines.append(line(header))
    lines.append("| " + " | ".join("---" for _ in header) + " |")
    for i, r in enumerate(norm):
        if i == hdr_idx:
            continue
        lines.append(line(r))

    return "\n".join(lines) + "\n"


def _merge_duplicate_header_tables(text: str) -> str:
    """
    Merge consecutive GFM tables that have identical headers, where the first table 
    contains only a header row and the second contains header + data rows.
    """
    # Pattern to match GFM tables
    table_pattern = r'(\|[^\n]+\|\n\|(?:\s*---\s*\|)+\n(?:\|[^\n]+\|\n)*)'

    tables = []
    last_pos = 0

    # Find all tables and their positions
    for match in re.finditer(table_pattern, text):
        # Add text before this table
        if match.start() > last_pos:
            tables.append(text[last_pos:match.start()])

        table_text = match.group(1).strip()
        table_lines = table_text.split('\n')

        if len(table_lines) >= 2:  # Must have at least header and separator
            header_line = table_lines[0]
            separator_line = table_lines[1]
            data_lines = table_lines[2:] if len(table_lines) > 2 else []

            # Check if this is a header-only table followed by a table with the same header
            if not data_lines and len(tables) > 0:
                # Look ahead to see if there's another table with same header coming up
                remaining_text = text[match.end():]
                # Skip whitespace and look for next table
                next_table_match = re.search(table_pattern, remaining_text)
                if next_table_match:
                    next_table_text = next_table_match.group(1).strip()
                    next_table_lines = next_table_text.split('\n')
                    if len(next_table_lines) > 2 and next_table_lines[0] == header_line:
                        # Skip this header-only table, the next one will include the header
                        tables.append('')
                        last_pos = match.end()
                        continue

            tables.append(table_text)
        else:
            tables.append(table_text)

        last_pos = match.end()

    # Add any remaining text
    if last_pos < len(text):
        tables.append(text[last_pos:])

    return ''.join(tables)


def convert_tables(html: str) -> str:
    """
    Replace every <table>…</table> with a GFM table.
    """
    def repl(m: re.Match) -> str:
        soup = BeautifulSoup(m.group(0), "html.parser")
        table = soup.find("table")
        rows, is_header = _table_to_grid(table)
        md = _gfm_table(rows, is_header)
        # Fallback to markdownify if something went wrong
        if not md.strip():
            return mdify(m.group(0), heading_style="ATX", strip=["style", "script"])
        return md

    result = TABLE_RE.sub(repl, html)

    # Post-process to merge duplicate header tables
    result = _merge_duplicate_header_tables(result)

    return result


def fix_header_levels_after_dividers(md_text: str) -> str:
    """
    Promote the first header following a page divider (--- or ___) to be a level 1 header.
    This fixes issues where important section headers are incorrectly nested.
    """
    lines = md_text.split('\n')
    result_lines = []
    found_divider = False

    for line in lines:
        stripped = line.strip()

        # Check if this line is a page divider (___)
        if stripped == '___':
            found_divider = True
            result_lines.append(line)
            continue

        # If we found a divider and this is the first header after it
        if found_divider and stripped.startswith('#'):
            # Count current header level
            header_level = 0
            for char in stripped:
                if char == '#':
                    header_level += 1
                else:
                    break

            # Only promote if it's not already level 1
            if header_level > 1:
                # Extract the header text (everything after the # symbols and space)
                header_text = stripped[header_level:].lstrip()
                # Make it a level 1 header
                result_lines.append(f"# {header_text}")
            else:
                result_lines.append(line)

            found_divider = False  # Reset flag after processing first header
            continue

        # Reset divider flag if we encounter non-empty, non-header content
        if found_divider and stripped and not stripped.startswith('#'):
            found_divider = False

        result_lines.append(line)

    return '\n'.join(result_lines)


def convert_remaining_html_blocks(md_text: str, max_passes: int = 3) -> str:
    """
    Under --aggressive, iteratively convert remaining HTML blocks into Markdown
    without touching plain Markdown. Runs a few non-greedy passes to handle nesting.
    """
    text = md_text
    for _ in range(max_passes):
        changed = False

        def repl(m: re.Match) -> str:
            nonlocal changed
            changed = True
            frag = m.group(0)
            return mdify(frag, heading_style="ATX", strip=["style", "script"])
        text_new = TAG_RE.sub(repl, text)
        text = text_new
        if not changed:
            break
    return text


def sanitize_markdown(s: str, aggressive: bool = False) -> str:
    s2 = convert_tables(s)
    if aggressive:
        s2 = convert_remaining_html_blocks(s2)
    # Fix header levels after page dividers
    s2 = fix_header_levels_after_dividers(s2)
    return s2


def process_path(path: pathlib.Path, inplace: bool, aggressive: bool) -> pathlib.Path:
    data = path.read_text(encoding="utf-8", errors="ignore")
    out = sanitize_markdown(data, aggressive=aggressive)
    if inplace:
        path.write_text(out, encoding="utf-8")
        return path
    else:
        out_path = path.with_suffix(
            path.suffix.replace(".md", "") + ".sanitized.md")
        if out_path == path:
            out_path = path.with_suffix(".sanitized.md")
        out_path.write_text(out, encoding="utf-8")
        return out_path


def main():
    ap = argparse.ArgumentParser(
        description="Convert leftover HTML (esp. tables) in Markdown to native GFM."
    )
    ap.add_argument("files", nargs="+", type=pathlib.Path,
                    help="Markdown files to process")
    ap.add_argument("--inplace", "-i", action="store_true",
                    help="Write changes back into the same files")
    ap.add_argument("--aggressive", "-a", action="store_true",
                    help="Also convert remaining non-table HTML (div/p/strong/etc.)")
    args = ap.parse_args()

    for p in args.files:
        if not p.exists() or not p.is_file():
            print(f"Skipping {p}: not a file")
            continue
        outp = process_path(p, inplace=args.inplace,
                            aggressive=args.aggressive)
        if args.inplace:
            print(f"Sanitized in-place: {outp}")
        else:
            print(f"Wrote: {outp}")


if __name__ == "__main__":
    main()
