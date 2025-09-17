#!/usr/bin/env python3
"""
Compare benchmark results from JSON file with one system as baseline.

This script takes the structured JSON output from md_tables_to_json.py and
compares all test results between systems, showing both percentage and
absolute value differences.
"""

from __future__ import annotations
import argparse
import json
import pathlib
from typing import Dict, List, Any, Optional, Union
import sys
import datetime
import uuid

# Optional DOCX generation
try:
    import md_to_docx
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False


def normalize_key(text: str) -> str:
    """
    Normalize text to create consistent keys for comparison.
    This should match the normalization used in md_tables_to_json.py
    """
    import re
    # Remove markdown formatting and special characters
    cleaned = re.sub(r'[\\#\[\](){}*_`~]', '', str(text))
    # Replace spaces and hyphens with underscores, convert to lowercase
    normalized = re.sub(r'[-\s]+', '_', cleaned.lower())
    # Remove leading/trailing underscores
    normalized = normalized.strip('_')
    return normalized


def calculate_difference(baseline_value: Union[float, int], compare_value: Union[float, int], tolerance_percent: float = 2.0) -> Dict[str, Union[float, int, str]]:
    """
    Calculate percentage and absolute difference between two numeric values with granular performance indicators.

    Args:
        baseline_value: The baseline value to compare against
        compare_value: The value being compared
        tolerance_percent: Percentage tolerance for considering values equal (default: 2.0%)

    Returns:
        Dict with absolute_diff, percent_diff, and performance_indicator
    """
    try:
        baseline_num = float(baseline_value)
        compare_num = float(compare_value)

        if baseline_num == 0:
            if compare_num == 0:
                return {
                    "absolute_diff": 0,
                    "percent_diff": 0.0,
                    "performance_indicator": "equal"
                }
            else:
                return {
                    "absolute_diff": compare_num,
                    "percent_diff": float('inf'),
                    "performance_indicator": "significantly_higher" if compare_num > 0 else "significantly_lower"
                }

        absolute_diff = compare_num - baseline_num
        percent_diff = (absolute_diff / baseline_num) * 100
        abs_percent_diff = abs(percent_diff)

        # Determine performance indicator with tolerance and granularity
        if abs_percent_diff <= tolerance_percent:
            performance_indicator = "equal"
        elif percent_diff > 0:
            # Higher values
            if abs_percent_diff <= 10:
                performance_indicator = "slightly_higher"
            elif abs_percent_diff <= 50:
                performance_indicator = "higher"
            else:
                performance_indicator = "significantly_higher"
        else:
            # Lower values
            if abs_percent_diff <= 10:
                performance_indicator = "slightly_lower"
            elif abs_percent_diff <= 50:
                performance_indicator = "lower"
            else:
                performance_indicator = "significantly_lower"

        return {
            "absolute_diff": round(absolute_diff, 2),
            "percent_diff": round(percent_diff, 2),
            "performance_indicator": performance_indicator
        }

    except (ValueError, TypeError):
        return {
            "absolute_diff": "N/A",
            "percent_diff": "N/A",
            "performance_indicator": "incomparable"
        }


def compare_table_data(baseline_table: Dict[str, Any], compare_table: Dict[str, Any], tolerance_percent: float = 2.0) -> Dict[str, Any]:
    """
    Compare two tables with the same structure.

    Args:
        baseline_table: The baseline table data
        compare_table: The comparison table data
        tolerance_percent: Percentage tolerance for considering values equal

    Returns:
        Comparison results with row-by-row differences
    """
    comparison = {
        "baseline_headers": baseline_table.get("original_headers", []),
        "compare_headers": compare_table.get("original_headers", []),
        "headers_match": baseline_table.get("normalized_headers") == compare_table.get("normalized_headers"),
        "row_comparisons": []
    }

    baseline_data = baseline_table.get("data", [])
    compare_data = compare_table.get("data", [])

    # Compare row by row
    max_rows = max(len(baseline_data), len(compare_data))

    for i in range(max_rows):
        baseline_row = baseline_data[i] if i < len(baseline_data) else {}
        compare_row = compare_data[i] if i < len(compare_data) else {}

        row_comparison = {
            "row_index": i,
            "field_comparisons": {}
        }

        # Get all unique keys from both rows
        all_keys = set(baseline_row.keys()) | set(compare_row.keys())

        for key in all_keys:
            baseline_val = baseline_row.get(key, "N/A")
            compare_val = compare_row.get(key, "N/A")

            if isinstance(baseline_val, (int, float)) and isinstance(compare_val, (int, float)):
                diff_data = calculate_difference(
                    baseline_val, compare_val, tolerance_percent)
                row_comparison["field_comparisons"][key] = {
                    "baseline_value": baseline_val,
                    "compare_value": compare_val,
                    **diff_data
                }
            else:
                # Check if this is a missing data case (one or both values are "N/A")
                if baseline_val == "N/A" or compare_val == "N/A":
                    row_comparison["field_comparisons"][key] = {
                        "baseline_value": baseline_val,
                        "compare_value": compare_val,
                        "absolute_diff": "N/A",
                        "percent_diff": "N/A",
                        "performance_indicator": "missing_data"
                    }
                else:
                    # This is a true text comparison
                    row_comparison["field_comparisons"][key] = {
                        "baseline_value": baseline_val,
                        "compare_value": compare_val,
                        "absolute_diff": "N/A",
                        "percent_diff": "N/A",
                        "performance_indicator": "text_comparison"
                    }

        comparison["row_comparisons"].append(row_comparison)

    return comparison


def find_matching_tables(baseline_system: Dict[str, Any], compare_system: Dict[str, Any], tolerance_percent: float = 2.0) -> List[Dict[str, Any]]:
    """
    Find and pair matching tables between two systems for comparison.

    Args:
        baseline_system: The baseline system data
        compare_system: The comparison system data  
        tolerance_percent: Percentage tolerance for considering values equal
    """
    matches = []

    def process_test_level(baseline_tests: Dict[str, Any], compare_tests: Dict[str, Any], path: List[str]):
        """Recursively process test types and sub-tests"""
        for test_key in baseline_tests:
            if test_key in compare_tests:
                baseline_test = baseline_tests[test_key]
                compare_test = compare_tests[test_key]
                current_path = path + \
                    [baseline_test.get("test_name", test_key)]

                # Compare direct tables
                baseline_tables = baseline_test.get("tables", [])
                compare_tables = compare_test.get("tables", [])

                for i, baseline_table in enumerate(baseline_tables):
                    if i < len(compare_tables):
                        matches.append({
                            "test_path": current_path,
                            "table_index": i,
                            "baseline_table": baseline_table,
                            "compare_table": compare_tables[i],
                            "comparison": compare_table_data(baseline_table, compare_tables[i], tolerance_percent)
                        })

                # Process sub-tests recursively
                baseline_subtests = baseline_test.get("sub_tests", {})
                compare_subtests = compare_test.get("sub_tests", {})
                if baseline_subtests and compare_subtests:
                    process_test_level(baseline_subtests,
                                       compare_subtests, current_path)

    # Process test types
    baseline_test_types = baseline_system.get("test_types", {})
    compare_test_types = compare_system.get("test_types", {})
    process_test_level(baseline_test_types, compare_test_types, [])

    # Process system-level tables
    baseline_tables = baseline_system.get("tables", [])
    compare_tables = compare_system.get("tables", [])
    for i, baseline_table in enumerate(baseline_tables):
        if i < len(compare_tables):
            matches.append({
                "test_path": ["System Level"],
                "table_index": i,
                "baseline_table": baseline_table,
                "compare_table": compare_tables[i],
                "comparison": compare_table_data(baseline_table, compare_tables[i], tolerance_percent)
            })

    return matches


def compare_systems(data: Dict[str, Any], baseline_key: str, tolerance_percent: float = 2.0) -> Dict[str, Any]:
    """
    Compare all systems against the specified baseline system.

    Args:
        data: The loaded JSON data from md_tables_to_json.py
        baseline_key: The key of the baseline system
        tolerance_percent: Percentage tolerance for considering values equal

    Returns:
        Comprehensive comparison results
    """
    if "files" not in data or not data["files"]:
        raise ValueError("No files found in the JSON data")

    file_data = data["files"][0]  # Assuming single file
    benchmark_data = file_data.get("benchmark_data", {})

    if baseline_key not in benchmark_data:
        available_keys = list(benchmark_data.keys())
        raise ValueError(
            f"Baseline system '{baseline_key}' not found. Available systems: {available_keys}")

    baseline_system = benchmark_data[baseline_key]
    comparison_results = {
        "baseline_system": {
            "key": baseline_key,
            "name": baseline_system.get("system_name", baseline_key)
        },
        "comparisons": [],
        "summary": {
            "total_systems_compared": 0,
            "total_table_comparisons": 0,
            "total_numeric_comparisons": 0
        }
    }

    for system_key, system_data in benchmark_data.items():
        if system_key == baseline_key:
            continue  # Skip baseline system

        system_comparison = {
            "system": {
                "key": system_key,
                "name": system_data.get("system_name", system_key)
            },
            "table_matches": find_matching_tables(baseline_system, system_data, tolerance_percent)
        }

        comparison_results["comparisons"].append(system_comparison)
        comparison_results["summary"]["total_systems_compared"] += 1
        comparison_results["summary"]["total_table_comparisons"] += len(
            system_comparison["table_matches"])

        # Count numeric, missing data, and text comparisons
        for match in system_comparison["table_matches"]:
            for row_comp in match["comparison"]["row_comparisons"]:
                for field_comp in row_comp["field_comparisons"].values():
                    perf_indicator = field_comp["performance_indicator"]
                    if perf_indicator == "missing_data":
                        # This is a missing data case, count it separately
                        if "total_missing_data_comparisons" not in comparison_results["summary"]:
                            comparison_results["summary"]["total_missing_data_comparisons"] = 0
                        comparison_results["summary"]["total_missing_data_comparisons"] += 1
                    elif perf_indicator == "text_comparison":
                        # This is a true text comparison, count it separately
                        if "total_text_comparisons" not in comparison_results["summary"]:
                            comparison_results["summary"]["total_text_comparisons"] = 0
                        comparison_results["summary"]["total_text_comparisons"] += 1
                    elif perf_indicator in ["incomparable"]:
                        # Skip incomparable values from all counts
                        continue
                    else:
                        # This is a numeric comparison (all other performance indicators)
                        comparison_results["summary"]["total_numeric_comparisons"] += 1

    return comparison_results


def generate_summary_report(comparison_results: Dict[str, Any]) -> str:
    """
    Generate a human-readable summary report of the comparisons.
    """
    report_lines = []

    baseline = comparison_results["baseline_system"]
    report_lines.append(f"# Benchmark Comparison Report")
    report_lines.append(f"")
    report_lines.append(f"**Baseline System:** {baseline['name']}")
    report_lines.append(f"")

    summary = comparison_results["summary"]
    report_lines.append(f"## Summary")
    report_lines.append(
        f"- Systems compared: {summary['total_systems_compared']}")
    report_lines.append(
        f"- Table comparisons: {summary['total_table_comparisons']}")
    report_lines.append(
        f"- Numeric comparisons: {summary['total_numeric_comparisons']}")

    # Add optional summary fields for missing data and text comparisons
    if "total_missing_data_comparisons" in summary:
        report_lines.append(
            f"- Missing data comparisons: {summary['total_missing_data_comparisons']}")
    if "total_text_comparisons" in summary:
        report_lines.append(
            f"- Text comparisons: {summary['total_text_comparisons']}")

    report_lines.append(f"")

    for comp in comparison_results["comparisons"]:
        system_name = comp["system"]["name"]
        report_lines.append(f"## {system_name} vs {baseline['name']}")
        report_lines.append(f"")

        for match in comp["table_matches"]:
            test_path = " > ".join(match["test_path"])
            table_idx = match["table_index"]

            report_lines.append(f"### {test_path} (Table {table_idx + 1})")

            comparison = match["comparison"]
            if not comparison["headers_match"]:
                report_lines.append(
                    "⚠️ **Warning:** Table headers don't match exactly")
                report_lines.append("")

            # Create comparison table
            report_lines.append(
                "| Test Type | Metric | Baseline | Compared | Absolute Diff | Percent Diff | Performance |")
            report_lines.append(
                "|-----------|--------|----------|----------|---------------|--------------|-------------|")

            for row_comp in comparison["row_comparisons"]:
                # Extract test_type from the row for context
                test_type_value = "N/A"
                for field_name, field_comp in row_comp["field_comparisons"].items():
                    if field_name == "test_type" or field_name == "viewset" or field_name == "level":
                        test_type_value = field_comp["baseline_value"]
                        break

                for field_name, field_comp in row_comp["field_comparisons"].items():
                    perf_indicator = field_comp["performance_indicator"]
                    if perf_indicator == "text_comparison":
                        continue  # Skip text fields like 'test_type'
                    baseline_val = field_comp["baseline_value"]
                    compare_val = field_comp["compare_value"]
                    abs_diff = field_comp["absolute_diff"]
                    pct_diff = field_comp["percent_diff"]

                    # Format percentage
                    pct_str = f"{pct_diff}%" if pct_diff != "N/A" else "N/A"

                    # Performance indicator emoji
                    # :heavy_plus_sign: :heavy_minus_sign: :heavy_equals_sign:
                    # 🟰, ➕, ➖
                    perf_emoji = {
                        "significantly_higher": "📈",
                        "higher": "➕",
                        "slightly_higher": "↗️",
                        "equal": "🟰",
                        "slightly_lower": "↘️",
                        "lower": "➖",
                        "significantly_lower": "📉",
                        "text_comparison": "📝",
                        "missing_data": "❗",
                        "incomparable": "❓"
                    }.get(perf_indicator, "❓")

                    report_lines.append(
                        f"| {test_type_value} | {field_name} | {baseline_val} | {compare_val} | {abs_diff} | {pct_str} | {perf_emoji} {perf_indicator} |")

            report_lines.append("")

    return "\n".join(report_lines)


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
        description="Compare benchmark results from JSON file with baseline system"
    )
    parser.add_argument(
        "json_file",
        type=pathlib.Path,
        help="JSON file created by md_tables_to_json.py"
    )
    parser.add_argument(
        "--baseline", "-b",
        type=str,
        help="Key of the baseline system (will auto-detect if not provided)"
    )
    parser.add_argument(
        "--output", "-o",
        type=pathlib.Path,
        help="Output file for comparison results (default: comparison_results.json)"
    )
    parser.add_argument(
        "--report", "-r",
        type=pathlib.Path,
        help="Output file for human-readable report (default: comparison_report.md)"
    )
    parser.add_argument(
        "--pretty", "-p",
        action="store_true",
        help="Pretty-print JSON output"
    )
    parser.add_argument(
        "--tolerance", "-t",
        type=float,
        default=2.0,
        help="Percentage tolerance for considering values equal (default: 2.0%%)"
    )
    parser.add_argument(
        "--docx", "-d",
        action="store_true",
        help="Generate DOCX version of the report for Confluence"
    )

    args = parser.parse_args()

    # Load JSON data
    try:
        with open(args.json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error loading JSON file: {e}")
        sys.exit(1)

    # Determine baseline system
    if not args.baseline:
        # Auto-detect baseline (look for "system_computer_03" or use first system)
        file_data = data.get("files", [{}])[0]
        benchmark_data = file_data.get("benchmark_data", {})

        baseline_key = None
        for key in benchmark_data.keys():
            if "system_computer_03" in key.lower():
                baseline_key = key
                break

        if not baseline_key:
            baseline_key = list(benchmark_data.keys())[
                0] if benchmark_data else None

        if not baseline_key:
            print("No systems found in the JSON data")
            sys.exit(1)

        print(f"Auto-detected baseline system: {baseline_key}")
    else:
        baseline_key = args.baseline

    # Perform comparison
    try:
        comparison_results = compare_systems(
            data, baseline_key, args.tolerance)
    except Exception as e:
        print(f"Error during comparison: {e}")
        sys.exit(1)

    # Use unique output directory if no output specified or relative paths
    if not args.output and not args.report:
        # Both default - use unique directory
        unique_output_dir = generate_unique_output_dir()
        args.output = unique_output_dir / "comparison_results.json"
        args.report = unique_output_dir / "comparison_report.md"
    else:
        # Handle custom paths
        output_dir = pathlib.Path(__file__).parent / "output"
        output_dir.mkdir(exist_ok=True)

        if not args.output:
            args.output = output_dir / "comparison_results.json"
        else:
            args.output = pathlib.Path(args.output)
            if not args.output.is_absolute():
                args.output = output_dir / args.output

        if not args.report:
            args.report = output_dir / "comparison_report.md"
        else:
            args.report = pathlib.Path(args.report)
            if not args.report.is_absolute():
                args.report = output_dir / args.report

    # Write JSON results
    with open(args.output, 'w', encoding='utf-8') as f:
        if args.pretty:
            json.dump(comparison_results, f, indent=2, ensure_ascii=False)
        else:
            json.dump(comparison_results, f, ensure_ascii=False)

    # Write human-readable report
    report = generate_summary_report(comparison_results)
    with open(args.report, 'w', encoding='utf-8') as f:
        f.write(report)

    # Generate DOCX version if requested
    docx_path = None
    if args.docx:
        if DOCX_AVAILABLE:
            try:
                docx_path = md_to_docx.convert_markdown_to_docx(args.report)
            except Exception as e:
                print(f"Warning: Failed to generate DOCX report: {e}")
                print("The markdown report was still created successfully.")
        else:
            print("Warning: DOCX generation requires pypandoc package.")
            print("Install it with: pip install pypandoc")
            print("The markdown report was still created successfully.")

    print(f"\nComparison completed successfully!")
    print(f"- JSON results: {args.output}")
    print(f"- Human-readable report: {args.report}")
    if docx_path and docx_path.exists():
        print(f"- DOCX report: {docx_path}")
    print(
        f"- Baseline system: {comparison_results['baseline_system']['name']}")
    print(
        f"- Systems compared: {comparison_results['summary']['total_systems_compared']}")
    print(
        f"- Total numeric comparisons: {comparison_results['summary']['total_numeric_comparisons']}")


if __name__ == "__main__":
    main()
