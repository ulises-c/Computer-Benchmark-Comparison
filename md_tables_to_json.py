#!/usr/bin/env python3
"""
Extract tables from sanitized Markdown files and convert them to JSON.

This script parses GitHub Flavored Markdown (GFM) tables and extracts them
into a structured JSON format with table metadata and data.
"""

from __future__ import annotations
import argparse
import json
import pathlib
import re
import datetime
import uuid
from typing import Dict, List, Any, Optional


def normalize_key(text: str) -> str:
    """
    Normalize text to create consistent JSON keys.
    Remove special characters, convert to lowercase, replace spaces with underscores.
    """
    # Remove markdown formatting and special characters
    cleaned = re.sub(r'[\\#\[\](){}*_`~]', '', text)
    # Replace spaces and hyphens with underscores, convert to lowercase
    normalized = re.sub(r'[-\s]+', '_', cleaned.lower())
    # Remove leading/trailing underscores
    normalized = normalized.strip('_')
    return normalized


def extract_benchmark_data(markdown_text: str) -> Dict[str, Any]:
    """
    Extract benchmark data organized by systems (# headers), test types (## headers) and sub-tests (### headers).

    Returns a dictionary structured by systems and test types with normalized key names for comparison.
    """
    lines = markdown_text.split('\n')

    # Pattern to match GFM tables
    table_pattern = r'(\|[^\n]+\|\n\|(?:\s*:?---:?\s*\|)+\n(?:\|[^\n]+\|\n)*)'

    # Track current section hierarchy
    current_system = None
    current_test_type = None
    current_sub_test = None
    benchmark_data = {}

    # Parse line by line to track heading hierarchy
    i = 0
    while i < len(lines):
        line = lines[i].strip()

        # Check for headings
        if line.startswith('# ') and not line.startswith('##'):
            # Level 1 heading - system identifier
            current_system = normalize_key(line[2:].strip())
            current_test_type = None
            current_sub_test = None
            if current_system not in benchmark_data:
                benchmark_data[current_system] = {
                    "system_name": line[2:].strip(),
                    "test_types": {},
                    "tables": []
                }

        elif line.startswith('## ') and not line.startswith('###'):
            # Level 2 heading - main test type
            if current_system:
                current_test_type = normalize_key(line[3:].strip())
                current_sub_test = None
                if current_test_type not in benchmark_data[current_system]["test_types"]:
                    benchmark_data[current_system]["test_types"][current_test_type] = {
                        "test_name": line[3:].strip(),
                        "sub_tests": {},
                        "tables": []
                    }

        elif line.startswith('### '):
            # Level 3 heading - sub test
            if current_system and current_test_type:
                current_sub_test = normalize_key(line[4:].strip())
                if current_sub_test not in benchmark_data[current_system]["test_types"][current_test_type]["sub_tests"]:
                    benchmark_data[current_system]["test_types"][current_test_type]["sub_tests"][current_sub_test] = {
                        "test_name": line[4:].strip(),
                        "tables": []
                    }

        # Look for tables starting from current line
        remaining_text = '\n'.join(lines[i:])
        table_match = re.match(table_pattern, remaining_text)

        if table_match:
            table_text = table_match.group(1).strip()
            table_lines = table_text.split('\n')

            if len(table_lines) >= 2:  # Must have at least header and separator
                # Extract headers and normalize them
                header_line = table_lines[0]
                raw_headers = [cell.strip()
                               for cell in header_line.split('|')[1:-1]]
                normalized_headers = [normalize_key(
                    h) if h else f"column_{idx}" for idx, h in enumerate(raw_headers)]

                # Extract data rows
                data_rows = []
                for line in table_lines[2:]:  # Skip header and separator
                    if line.strip():
                        row_cells = [cell.strip()
                                     for cell in line.split('|')[1:-1]]
                        # Ensure row has same number of columns as headers
                        while len(row_cells) < len(raw_headers):
                            row_cells.append("")
                        data_rows.append(row_cells[:len(raw_headers)])

                # Convert rows to key-value pairs using normalized headers
                structured_data = []
                for row in data_rows:
                    row_dict = {}
                    for idx, value in enumerate(row):
                        if idx < len(normalized_headers):
                            # Try to convert numeric values
                            if value.replace('.', '').replace(',', '').isdigit():
                                try:
                                    row_dict[normalized_headers[idx]] = float(
                                        value.replace(',', ''))
                                except ValueError:
                                    row_dict[normalized_headers[idx]] = value
                            else:
                                row_dict[normalized_headers[idx]] = value
                    structured_data.append(row_dict)

                # Create table object
                table_data = {
                    "original_headers": raw_headers,
                    "normalized_headers": normalized_headers,
                    "data": structured_data,
                    "row_count": len(structured_data)
                }

                # Add to appropriate section
                if current_system:
                    if current_test_type:
                        if current_sub_test:
                            benchmark_data[current_system]["test_types"][current_test_type]["sub_tests"][current_sub_test]["tables"].append(
                                table_data)
                        else:
                            benchmark_data[current_system]["test_types"][current_test_type]["tables"].append(
                                table_data)
                    else:
                        # Table found before any test type, add to system level
                        benchmark_data[current_system]["tables"].append(
                            table_data)

                # Skip the lines that were part of this table
                table_line_count = len(table_lines)
                i += table_line_count - 1

        i += 1

    return benchmark_data


def extract_document_metadata(markdown_text: str) -> Dict[str, Any]:
    """
    Extract metadata from the markdown document such as title and main sections.
    """
    lines = markdown_text.split('\n')

    # Find document title (usually first heading)
    title = ""
    main_sections = []

    for line in lines:
        line = line.strip()
        if line.startswith('# '):
            if not title:
                title = line[2:].strip()
        elif line.startswith('## '):
            section = line[3:].strip()
            if section not in main_sections:
                main_sections.append(section)

    return {
        "title": title,
        "main_sections": main_sections,
        "total_lines": len(lines)
    }


def process_markdown_file(file_path: pathlib.Path) -> Dict[str, Any]:
    """
    Process a single markdown file and extract benchmark data organized by test types.
    """
    try:
        content = file_path.read_text(encoding='utf-8', errors='ignore')

        benchmark_data = extract_benchmark_data(content)
        metadata = extract_document_metadata(content)

        # Count total tables across all systems and test types
        total_tables = 0
        for system in benchmark_data.values():
            total_tables += len(system.get("tables", []))
            for test_type in system.get("test_types", {}).values():
                total_tables += len(test_type.get("tables", []))
                for sub_test in test_type.get("sub_tests", {}).values():
                    total_tables += len(sub_test.get("tables", []))

        return {
            "source_file": str(file_path),
            "metadata": metadata,
            "benchmark_data": benchmark_data,
            "total_tables": total_tables
        }

    except Exception as e:
        return {
            "source_file": str(file_path),
            "error": str(e),
            "benchmark_data": {},
            "total_tables": 0
        }


def generate_unique_output_dir():
    """Generate a unique output directory with ISO date and UUID"""
    timestamp = datetime.datetime.now().isoformat().replace(":", "-").replace(".", "-")
    unique_id = str(uuid.uuid4())[:8]  # Use first 8 characters of UUID
    dir_name = f"{timestamp}_{unique_id}"

    output_base = pathlib.Path(__file__).parent / "output"
    output_dir = output_base / dir_name
    output_dir.mkdir(parents=True, exist_ok=True)

    return output_dir


def main():
    parser = argparse.ArgumentParser(
        description="Extract tables from sanitized Markdown files and convert to JSON"
    )
    parser.add_argument(
        "files",
        nargs="+",
        type=pathlib.Path,
        help="Markdown files to process"
    )
    parser.add_argument(
        "--output", "-o",
        type=pathlib.Path,
        help="Output JSON file (default: tables.json)"
    )
    parser.add_argument(
        "--pretty", "-p",
        action="store_true",
        help="Pretty-print JSON output with indentation"
    )
    parser.add_argument(
        "--individual", "-i",
        action="store_true",
        help="Create individual JSON files for each markdown file"
    )

    args = parser.parse_args()

    # Set default output file
    if not args.output:
        args.output = pathlib.Path("tables.json")

    all_results = []

    # Process each file
    for file_path in args.files:
        if not file_path.exists() or not file_path.is_file():
            print(f"Skipping {file_path}: not a file")
            continue

        if not file_path.suffix.lower() in ['.md', '.markdown']:
            print(f"Skipping {file_path}: not a markdown file")
            continue

        print(f"Processing {file_path}...")
        result = process_markdown_file(file_path)

        if "error" in result:
            print(f"  Error: {result['error']}")
        else:
            print(f"  Found {result['total_tables']} tables")

        all_results.append(result)

        # Create individual JSON file if requested
        if args.individual:
            individual_output = file_path.with_suffix('.tables.json')
            with open(individual_output, 'w', encoding='utf-8') as f:
                if args.pretty:
                    json.dump(result, f, indent=2, ensure_ascii=False)
                else:
                    json.dump(result, f, ensure_ascii=False)
            print(f"  Wrote individual file: {individual_output}")

    # Create combined output file
    combined_result = {
        "extraction_summary": {
            "total_files": len(all_results),
            "successful_files": len([r for r in all_results if "error" not in r]),
            "total_tables": sum(r.get("total_tables", 0) for r in all_results)
        },
        "files": all_results
    }

    # Use unique output directory if no output specified or relative path
    output_path = pathlib.Path(args.output)
    if not output_path.is_absolute():
        if str(args.output) == "tables.json":  # Default case
            unique_output_dir = generate_unique_output_dir()
            output_path = unique_output_dir / args.output
        else:
            output_dir = pathlib.Path(__file__).parent / "output"
            output_dir.mkdir(exist_ok=True)
            output_path = output_dir / output_path

    with open(output_path, 'w', encoding='utf-8') as f:
        if args.pretty:
            json.dump(combined_result, f, indent=2, ensure_ascii=False)
        else:
            json.dump(combined_result, f, ensure_ascii=False)

    print(f"\nSummary:")
    print(
        f"  Processed {combined_result['extraction_summary']['total_files']} files")
    print(
        f"  Successfully extracted {combined_result['extraction_summary']['total_tables']} tables")
    print(f"  Combined output written to: {output_path}")


if __name__ == "__main__":
    main()
