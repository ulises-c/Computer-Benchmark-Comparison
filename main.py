#!/usr/bin/env python3
"""
Benchmark Comparison GUI

A simple GUI application that integrates the markdown processing and benchmark
comparison scripts to provide an easy-to-use interface for generating reports.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import pathlib
import json
import threading
import subprocess
import sys
from typing import Dict, List, Any, Optional
import os
import datetime
import uuid

# Import our existing modules
try:
    import md_tables_to_json
    import compare_benchmarks
    import md_sanitize
    import md_to_docx
except ImportError as e:
    print(f"Error importing modules: {e}")
    sys.exit(1)

# Check for DOCX generation capability
try:
    import pypandoc
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False


class BenchmarkGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Benchmark Comparison Tool")
        self.root.geometry("800x600")

        # Variables
        self.selected_md_file = tk.StringVar()
        self.selected_baseline = tk.StringVar()
        self.generate_docx = tk.BooleanVar(value=True)
        self.available_systems = []
        self.json_data = None
        self.current_output_dir = None

        self.setup_ui()

    def setup_ui(self):
        """Setup the GUI components"""
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)

        # Title
        title_label = ttk.Label(main_frame, text="Benchmark Comparison Tool",
                                font=('Arial', 16, 'bold'))
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 20))

        # File selection
        ttk.Label(main_frame, text="Select Markdown File:").grid(
            row=1, column=0, sticky=tk.W, pady=(0, 5))

        file_frame = ttk.Frame(main_frame)
        file_frame.grid(row=2, column=0, columnspan=3,
                        sticky=(tk.W, tk.E), pady=(0, 15))
        file_frame.columnconfigure(0, weight=1)

        self.file_entry = ttk.Entry(
            file_frame, textvariable=self.selected_md_file, width=60)
        self.file_entry.grid(
            row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 10))

        ttk.Button(file_frame, text="Browse",
                   command=self.browse_file).grid(row=0, column=1)

        # Process file button
        self.process_button = ttk.Button(main_frame, text="Process Markdown File",
                                         command=self.process_markdown, state="disabled")
        self.process_button.grid(row=3, column=0, columnspan=3, pady=(0, 15))

        # Baseline selection
        ttk.Label(main_frame, text="Select Baseline System:").grid(
            row=4, column=0, sticky=tk.W, pady=(0, 5))

        self.baseline_combo = ttk.Combobox(main_frame, textvariable=self.selected_baseline,
                                           width=50, state="disabled")
        self.baseline_combo.grid(
            row=5, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 15))

        # DOCX generation checkbox
        self.docx_checkbox = ttk.Checkbutton(main_frame, text="Generate DOCX report (for Confluence)",
                                             variable=self.generate_docx,
                                             state="normal" if DOCX_AVAILABLE else "disabled")
        self.docx_checkbox.grid(
            row=6, column=0, columnspan=3, sticky=tk.W, pady=(0, 10))

        if not DOCX_AVAILABLE:
            ttk.Label(main_frame, text="(Install pypandoc to enable DOCX generation)",
                      font=('Arial', 8), foreground='gray').grid(row=6, column=1, sticky=tk.W, padx=(20, 0))

        # Generate report button
        self.report_button = ttk.Button(main_frame, text="Generate Comparison Report",
                                        command=self.generate_report, state="disabled")
        self.report_button.grid(row=7, column=0, columnspan=3, pady=(0, 15))

        # Progress bar
        self.progress = ttk.Progressbar(main_frame, mode='indeterminate')
        self.progress.grid(row=8, column=0, columnspan=3,
                           sticky=(tk.W, tk.E), pady=(0, 10))

        # Status text
        self.status_text = scrolledtext.ScrolledText(
            main_frame, height=15, width=80)
        self.status_text.grid(row=9, column=0, columnspan=3, sticky=(
            tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        main_frame.rowconfigure(8, weight=1)

        # Output buttons frame
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=10, column=0, columnspan=3, sticky=(tk.W, tk.E))

        self.open_report_button = ttk.Button(button_frame, text="Open Report",
                                             command=self.open_report, state="disabled")
        self.open_report_button.grid(row=0, column=0, padx=(0, 10))

        self.open_json_button = ttk.Button(button_frame, text="Open JSON",
                                           command=self.open_json, state="disabled")
        self.open_json_button.grid(row=0, column=1, padx=(0, 10))

        self.open_docx_button = ttk.Button(button_frame, text="Open DOCX",
                                           command=self.open_docx, state="disabled")
        self.open_docx_button.grid(row=0, column=2, padx=(0, 10))

        # Monitor file selection
        self.selected_md_file.trace('w', self.on_file_change)

    def generate_unique_output_dir(self):
        """Generate a unique output directory with ISO date and UUID"""
        timestamp = datetime.datetime.now().isoformat().replace(":", "-").replace(".", "-")
        unique_id = str(uuid.uuid4())[:8]  # Use first 8 characters of UUID
        dir_name = f"{timestamp}_{unique_id}"

        output_base = pathlib.Path(__file__).parent / "output"
        output_dir = output_base / dir_name
        output_dir.mkdir(parents=True, exist_ok=True)

        return output_dir

    def log_message(self, message: str):
        """Add a message to the status text"""
        self.status_text.insert(tk.END, message + "\n")
        self.status_text.see(tk.END)
        self.root.update_idletasks()

    def browse_file(self):
        """Open file dialog to select markdown file"""
        filetypes = [
            ("Markdown files", "*.md *.markdown"),
            ("All files", "*.*")
        ]

        filename = filedialog.askopenfilename(
            title="Select Markdown File",
            filetypes=filetypes,
            initialdir=os.getcwd()
        )

        if filename:
            self.selected_md_file.set(filename)

    def on_file_change(self, *args):
        """Called when file selection changes"""
        file_path = self.selected_md_file.get()
        if file_path and pathlib.Path(file_path).exists():
            self.process_button.config(state="normal")
        else:
            self.process_button.config(state="disabled")
            self.baseline_combo.config(state="disabled")
            self.report_button.config(state="disabled")

    def process_markdown(self):
        """Process the selected markdown file"""
        def process_thread():
            try:
                self.progress.start()
                self.process_button.config(state="disabled")

                file_path = pathlib.Path(self.selected_md_file.get())
                self.log_message(f"Processing {file_path.name}...")

                # Generate unique output directory first
                output_dir = self.generate_unique_output_dir()
                self.current_output_dir = output_dir

                # Step 1: Sanitize the markdown file first
                self.log_message("Step 1: Sanitizing markdown file...")

                # Create sanitized filename in the output directory
                sanitized_filename = file_path.stem + ".sanitized" + file_path.suffix
                custom_sanitized_path = output_dir / sanitized_filename

                # Process and save to custom location
                original_content = file_path.read_text(encoding='utf-8')
                sanitized_content = md_sanitize.sanitize_markdown(
                    original_content, aggressive=False)
                custom_sanitized_path.write_text(
                    sanitized_content, encoding='utf-8')

                sanitized_path = custom_sanitized_path
                self.log_message(
                    f"Sanitized file created: {sanitized_path}")

                # Step 2: Process the sanitized markdown file using md_tables_to_json
                self.log_message(
                    "Step 2: Extracting tables from sanitized file...")
                result = md_tables_to_json.process_markdown_file(
                    sanitized_path)

                if "error" in result:
                    self.log_message(
                        f"Error processing file: {result['error']}")
                    messagebox.showerror(
                        "Error", f"Failed to process file: {result['error']}")
                    return

                # Save to JSON in the already generated output directory
                json_output = self.current_output_dir / "tables.json"
                combined_result = {
                    "extraction_summary": {
                        "total_files": 1,
                        "successful_files": 1,
                        "total_tables": result["total_tables"]
                    },
                    "files": [result]
                }

                with open(json_output, 'w', encoding='utf-8') as f:
                    json.dump(combined_result, f, indent=2, ensure_ascii=False)

                self.json_data = combined_result
                self.log_message(f"Found {result['total_tables']} tables")

                # Extract available systems
                benchmark_data = result.get("benchmark_data", {})
                self.available_systems = []

                for system_key, system_data in benchmark_data.items():
                    system_name = system_data.get("system_name", system_key)
                    self.available_systems.append((system_key, system_name))

                if self.available_systems:
                    self.log_message(
                        f"Found {len(self.available_systems)} systems:")
                    for key, name in self.available_systems:
                        self.log_message(f"  - {name}")

                    # Populate dropdown
                    system_names = [name for key,
                                    name in self.available_systems]
                    self.baseline_combo['values'] = system_names

                    # Auto-select baseline (prefer system with '03' or first one)
                    default_baseline = None
                    for key, name in self.available_systems:
                        if "03" in key.lower() or "hw-0064" in key.lower():
                            default_baseline = name
                            break

                    if not default_baseline and self.available_systems:
                        default_baseline = self.available_systems[0][1]

                    if default_baseline:
                        self.selected_baseline.set(default_baseline)

                    self.baseline_combo.config(state="readonly")
                    self.report_button.config(state="normal")

                    self.log_message("✓ Processing completed successfully!")
                    self.log_message(
                        "Select baseline system and click 'Generate Comparison Report'")
                else:
                    self.log_message("No systems found in the markdown file")
                    messagebox.showwarning(
                        "Warning", "No systems found in the markdown file")

            except Exception as e:
                self.log_message(f"Error: {str(e)}")
                messagebox.showerror("Error", f"An error occurred: {str(e)}")
            finally:
                self.progress.stop()
                self.process_button.config(state="normal")

        # Run in separate thread to avoid freezing UI
        threading.Thread(target=process_thread, daemon=True).start()

    def generate_report(self):
        """Generate the comparison report"""
        def report_thread():
            try:
                self.progress.start()
                self.report_button.config(state="disabled")

                # Get selected baseline
                selected_name = self.selected_baseline.get()
                baseline_key = None

                for key, name in self.available_systems:
                    if name == selected_name:
                        baseline_key = key
                        break

                if not baseline_key:
                    messagebox.showerror(
                        "Error", "Please select a baseline system")
                    return

                self.log_message(
                    f"Generating comparison report with baseline: {selected_name}")

                # Generate comparison using compare_benchmarks
                comparison_results = compare_benchmarks.compare_systems(
                    self.json_data, baseline_key)

                # Save results to the same unique directory
                if not self.current_output_dir:
                    self.current_output_dir = self.generate_unique_output_dir()
                json_output = self.current_output_dir / "comparison_results.json"
                report_output = self.current_output_dir / "comparison_report.md"

                # Write JSON results
                with open(json_output, 'w', encoding='utf-8') as f:
                    json.dump(comparison_results, f,
                              indent=2, ensure_ascii=False)

                # Write human-readable report
                report = compare_benchmarks.generate_summary_report(
                    comparison_results)
                with open(report_output, 'w', encoding='utf-8') as f:
                    f.write(report)

                # Generate DOCX version if requested
                docx_path = None
                if self.generate_docx.get():
                    if DOCX_AVAILABLE:
                        try:
                            docx_path = report_output.with_suffix('.docx')
                            self.log_message("Generating DOCX report...")
                            docx_path = md_to_docx.convert_markdown_to_docx(
                                report_output, docx_path)
                            self.log_message(
                                "✓ DOCX report generated successfully!")
                        except Exception as e:
                            self.log_message(
                                f"Warning: Failed to generate DOCX report: {e}")
                    else:
                        self.log_message(
                            "Warning: DOCX generation requires pypandoc package.")
                        self.log_message(
                            "Install it with: pip install pypandoc")

                summary = comparison_results["summary"]
                self.log_message("✓ Comparison report generated successfully!")
                self.log_message(
                    f"  - Systems compared: {summary['total_systems_compared']}")
                self.log_message(
                    f"  - Table comparisons: {summary['total_table_comparisons']}")
                self.log_message(
                    f"  - Numeric comparisons: {summary['total_numeric_comparisons']}")
                self.log_message(f"  - Report saved to: {report_output}")
                self.log_message(f"  - JSON data saved to: {json_output}")
                if docx_path and docx_path.exists():
                    self.log_message(f"  - DOCX report saved to: {docx_path}")

                # Enable output buttons
                self.open_report_button.config(state="normal")
                self.open_json_button.config(state="normal")
                if docx_path and docx_path.exists():
                    self.open_docx_button.config(state="normal")

            except Exception as e:
                self.log_message(f"Error generating report: {str(e)}")
                messagebox.showerror(
                    "Error", f"Failed to generate report: {str(e)}")
            finally:
                self.progress.stop()
                self.report_button.config(state="normal")

        threading.Thread(target=report_thread, daemon=True).start()

    def open_report(self):
        """Open the generated report file"""
        try:
            if not self.current_output_dir:
                messagebox.showerror(
                    "Error", "No report directory found. Generate a report first.")
                return
            report_file = self.current_output_dir / "comparison_report.md"

            if report_file.exists():
                # Try to open with default application
                if sys.platform.startswith('win'):
                    os.startfile(str(report_file))
                elif sys.platform.startswith('darwin'):
                    subprocess.run(['open', str(report_file)])
                else:
                    subprocess.run(['xdg-open', str(report_file)])
            else:
                messagebox.showerror(
                    "Error", "Report file not found. Generate a report first.")
        except Exception as e:
            messagebox.showerror("Error", f"Could not open report: {str(e)}")

    def open_json(self):
        """Open the generated JSON file"""
        try:
            if not self.current_output_dir:
                messagebox.showerror(
                    "Error", "No JSON directory found. Generate a report first.")
                return
            json_file = self.current_output_dir / "comparison_results.json"

            if json_file.exists():
                # Try to open with default application
                if sys.platform.startswith('win'):
                    os.startfile(str(json_file))
                elif sys.platform.startswith('darwin'):
                    subprocess.run(['open', str(json_file)])
                else:
                    subprocess.run(['xdg-open', str(json_file)])
            else:
                messagebox.showerror(
                    "Error", "JSON file not found. Generate a report first.")
        except Exception as e:
            messagebox.showerror("Error", f"Could not open JSON: {str(e)}")

    def open_docx(self):
        """Open the generated DOCX file"""
        try:
            if not self.current_output_dir:
                messagebox.showerror(
                    "Error", "No DOCX directory found. Generate a report first.")
                return
            docx_file = self.current_output_dir / "comparison_report.docx"

            if docx_file.exists():
                # Try to open with default application
                if sys.platform.startswith('win'):
                    os.startfile(str(docx_file))
                elif sys.platform.startswith('darwin'):
                    subprocess.run(['open', str(docx_file)])
                else:
                    subprocess.run(['xdg-open', str(docx_file)])
            else:
                messagebox.showerror(
                    "Error", "DOCX file not found. Generate a report with DOCX enabled first.")
        except Exception as e:
            messagebox.showerror("Error", f"Could not open DOCX: {str(e)}")


def main():
    """Main entry point for the GUI application"""
    root = tk.Tk()

    # Set window icon if available
    try:
        # You can add an icon file here if you have one
        # root.iconbitmap('icon.ico')
        pass
    except:
        pass

    app = BenchmarkGUI(root)

    # Center the window
    root.update_idletasks()
    width = root.winfo_width()
    height = root.winfo_height()
    x = (root.winfo_screenwidth() // 2) - (width // 2)
    y = (root.winfo_screenheight() // 2) - (height // 2)
    root.geometry(f'{width}x{height}+{x}+{y}')

    root.mainloop()


if __name__ == "__main__":
    main()
