# Computer-Benchmark-Comparison

Compare computer benchmarks

# Methodology

1. Document benchmark results somewhere
   1. In my use case on Confluence
2. Use a tool to download the data
   1. I'm using MarkDownload
      1. https://github.com/deathau/markdownload
3. Run the main script to evalute performance across two systems


# Benchmark Comparison Toolkit

A complete toolkit for processing markdown benchmark reports and generating comparison analyses.

## 🚀 Quick Start with GUI

### Easy Way - Use the GUI Application

1. **Launch the GUI:**

   ```bash
   python benchmark_gui.py
   ```

2. **Process your markdown file:**

   - Click "Browse" and select your markdown file
   - Click "Process Markdown File"
   - The tool will automatically detect all benchmark systems

3. **Generate comparison report:**
   - Select your baseline system from the dropdown
   - Click "Generate Comparison Report"
   - View results by clicking "Open Report" or "Open JSON"

### The GUI provides:

- ✅ **File selection** with browse dialog
- ✅ **Automatic system detection** from markdown
- ✅ **Baseline system selection** dropdown
- ✅ **Progress indicators** with real-time status
- ✅ **One-click report generation**
- ✅ **Direct file opening** of results

---

## 🛠️ Command Line Usage

### 1. Extract Tables from Markdown

```bash
python md_tables_to_json.py "input.md" --pretty
```

**Options:**

- `--output/-o` - Specify output JSON file
- `--pretty/-p` - Pretty-print JSON with indentation
- `--individual/-i` - Create individual JSON files per markdown

### 2. Compare Benchmark Results

```bash
python compare_benchmarks.py tables.json --pretty
```

**Options:**

- `--baseline/-b` - Specify baseline system key
- `--output/-o` - Output JSON file (default: comparison_results.json)
- `--report/-r` - Output report file (default: comparison_report.md)
- `--pretty/-p` - Pretty-print JSON output

### 3. Sanitize Markdown (if needed)

```bash
python md_sanitize.py input.md --output sanitized.md
```

---

## 📊 What the Tool Does

### Input Processing

- **Parses markdown files** with benchmark tables
- **Extracts hierarchical structure** (Systems → Test Types → Sub-tests)
- **Normalizes table data** into structured JSON
- **Handles multiple systems** in single document

### Comparison Analysis

- **Calculates percentage differences** between systems
- **Shows absolute value differences**
- **Provides performance indicators** (📈 higher, 📉 lower, ➖ equal)
- **Groups results by test categories** for easy analysis

### Output Formats

- **JSON data** - Machine-readable structured results
- **Markdown report** - Human-readable comparison tables
- **Real-time logging** - Processing status and results

---

## 📁 File Structure

```
MD Exporter/
├── main.py                                    # GUI application (recommended)
├── md_tables_to_json.py                       # Markdown table extraction
├── compare_benchmarks.py                      # Benchmark comparison engine
├── md_sanitize.py                             # HTML to markdown conversion
├── output/                                    # Output directory with timestamped folders
│   └── 2025-09-10T14-44-46-749038_f6378b85/   # Unique folder per run
│       ├── input.sanitized.md                 # Sanitized markdown file
│       ├── tables.json                        # Extracted table data
│       ├── comparison_results.json            # Detailed comparison data
│       └── comparison_report.md               # Human-readable report
└── README.md                                  # This file
```

---

## 🎯 Example Workflow

1. **Input:** Markdown file with benchmark results from multiple systems
2. **Extract:** Parse tables into structured JSON data
3. **Select:** Choose baseline system for comparison
4. **Analyze:** Generate percentage and absolute differences
5. **Report:** View results in clean comparison tables

### Example Comparison Output:

| Test Type     | Metric | Baseline | Compared | Absolute Diff | Percent Diff | Performance |
| ------------- | ------ | -------- | -------- | ------------- | ------------ | ----------- |
| Steel Nomad   | score  | 2600.0   | 8185.0   | 5585.0        | 214.81%      | 📈 higher   |
| Geekbench GPU | opencl | 134388.0 | 266846.0 | 132458.0      | 98.56%       | 📈 higher   |

---

## 🔧 Requirements

- Python 3.7+
- Standard library only (tkinter included with Python)
- Works on Windows, macOS, and Linux

---

## 💡 Tips

- **Use the GUI** for the easiest experience
- **System Computer 03** is auto-detected as baseline when available
- **Text fields** (like test names) are automatically excluded from comparisons
- **Large performance differences** are highlighted with clear indicators
- **JSON output** provides detailed data for further analysis

---

## 🐛 Troubleshooting

**GUI won't start?**

- Make sure Python 3.7+ is installed
- Try running: `python --version`

**No systems detected?**

- Check that your markdown has level 1 headers (`#`) for systems
- Ensure tables follow GitHub Flavored Markdown format

**Missing comparisons?**

- Verify both systems have matching test sections
- Check that table structures are consistent between systems
