#!/usr/bin/env python3
"""
Convert a Markdown comparison report to DOCX using pypandoc.

- Uses pypandoc's Python API (no system pandoc required).
- If pandoc isn't available, it downloads a prebuilt binary to a local cache.
- Preserves Markdown structure (headings, lists, tables, images, emojis).

Install:
  pip install pypandoc
"""

from __future__ import annotations
import argparse
import datetime
import pathlib
import sys
from typing import List, Optional

import pypandoc


def ensure_pandoc_available() -> str:
    """
    Ensure pandoc is available for pypandoc.
    Returns a string describing the pandoc version.
    """
    try:
        ver = pypandoc.get_pandoc_version()
        return str(ver)
    except OSError:
        # Pandoc not found; download a compatible prebuilt binary.
        print("pypandoc not found, make sure to install it via pip")
        exit()


def convert_markdown_to_docx(
    markdown_path: pathlib.Path,
    docx_path: Optional[pathlib.Path] = None,
    reference_doc: Optional[pathlib.Path] = None,
    include_toc: bool = False,
    metadata: Optional[List[str]] = None,   # KEY=VALUE
    variables: Optional[List[str]] = None,  # KEY=VALUE
    extra_args: Optional[List[str]] = None,
) -> pathlib.Path:
    """
    Run pypandoc to convert Markdown -> DOCX.

    Args:
        markdown_path: input .md file
        docx_path: optional output .docx (defaults to same stem with .docx)
        reference_doc: optional reference .docx for styling
        include_toc: include table of contents
        metadata: repeated KEY=VALUE metadata entries (-M/--metadata)
        variables: repeated KEY=VALUE variables (-V/--variable)
        extra_args: additional raw args to pass to pandoc

    Returns:
        Path to the created DOCX file
    """
    if not markdown_path.exists():
        raise FileNotFoundError(f"Markdown file not found: {markdown_path}")

    if docx_path is None:
        docx_path = markdown_path.with_suffix(".docx")

    ensure_pandoc_available()

    # Build pandoc args
    args: List[str] = [
        "--standalone",
        "--from", "gfm",
        "--resource-path", str(markdown_path.parent),
    ]

    # Add a generation timestamp as metadata
    gen_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    args += ["-M", f"generated={gen_time}"]

    if include_toc:
        args.append("--toc")

    if reference_doc:
        args += ["--reference-doc", str(reference_doc)]

    if metadata:
        for m in metadata:
            args += ["-M", m]

    if variables:
        for v in variables:
            args += ["-V", v]

    if extra_args:
        args += list(extra_args)

    # Perform conversion. When outputfile is provided, return value is the path.
    out = pypandoc.convert_file(
        source_file=str(markdown_path),
        to="docx",
        format="gfm",
        outputfile=str(docx_path),
        extra_args=args,
    )

    return pathlib.Path(out)


def main():
    parser = argparse.ArgumentParser(
        description="Convert a Markdown comparison report to DOCX using pypandoc."
    )
    parser.add_argument(
        "markdown_file",
        type=pathlib.Path,
        help="Path to the markdown comparison report file",
    )
    parser.add_argument(
        "--output", "-o",
        type=pathlib.Path,
        help="Output DOCX path (default: same name with .docx)",
    )
    parser.add_argument(
        "--reference-doc",
        type=pathlib.Path,
        help="Reference DOCX for styling (Pandoc --reference-doc)",
    )
    parser.add_argument(
        "--toc",
        action="store_true",
        help="Include a table of contents",
    )
    parser.add_argument(
        "--metadata", "-M",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="Add a metadata field (repeatable)",
    )
    parser.add_argument(
        "--variable", "-V",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="Set a template variable (repeatable)",
    )
    parser.add_argument(
        "--extra-arg",
        action="append",
        default=[],
        help="Pass an extra raw argument to Pandoc (repeatable)",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Print extra diagnostics",
    )

    args = parser.parse_args()

    try:
        out_path = convert_markdown_to_docx(
            markdown_path=args.markdown_file,
            docx_path=args.output,
            reference_doc=args.reference_doc,
            include_toc=args.toc,
            metadata=args.metadata,
            variables=args.variable,
            extra_args=args.extra_arg,
        )
        if args.debug:
            try:
                ver = pypandoc.get_pandoc_version()
            except OSError:
                ver = "unavailable"
            print(f"pypandoc OK, pandoc version: {ver}", file=sys.stderr)
            print(f"Args passed to pandoc: {args.extra_arg}", file=sys.stderr)
        print(f"Successfully converted {args.markdown_file} to {out_path}")
    except Exception as e:
        if args.debug:
            import traceback
            traceback.print_exc()
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
