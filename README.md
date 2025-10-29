# LOC Treemap

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

An interactive visualization tool that generates treemap representations of Python codebases based on lines of code metrics. Quickly understand the structure and complexity of your project at a glance, identify large files and modules, and explore your codebase hierarchically.

<div align="center"><img src="assets/loc_treemap.png" width="750px" margin="center" /><br>
*Example treemap visualization showing the hierarchical structure of a Python project, with file sizes proportional to their lines of code*
</div>

## Features

- **Interactive HTML Treemaps**: Generate beautiful, interactive treemap visualizations that can be explored in any web browser
- **Multiple Code Metrics**: Choose between different line counting metrics:
  - **SLOC** (Source Lines of Code): Pure code lines, excluding comments and blank lines
  - **LOC** (Lines of Code): Total lines including blanks and comments
  - **LLOC** (Logical Lines of Code): Number of logical statements
- **Smart Filtering**: Automatically excludes common non-source directories (`.git`, `node_modules`, `__pycache__`, virtual environments, etc.)
- **Customizable Traversal**: Control directory depth, follow symlinks, and exclude specific paths
- **Minimum Threshold Filtering**: Focus on significant files by setting minimum line count thresholds
- **Hierarchical Navigation**: Click through directories to zoom in and explore your codebase structure

## Installation

```bash
pip install loc-treemap
```

## Quick Start

Generate a treemap visualization of your current directory:

```bash
python -m loc_treemap
```

This creates an interactive `treemap_loc.html` file that automatically opens in your browser.

## Usage

### Command Line Interface

```bash
# Visualize current directory
python -m loc_treemap

# Visualize a specific project
python -m loc_treemap --root /path/to/project

# Use different metrics
python -m loc_treemap --metric sloc  # Source lines (default)
python -m loc_treemap --metric loc   # Total lines
python -m loc_treemap --metric lloc  # Logical lines
python -m loc_treemap --backend scc --metric code  # Fast path (requires scc)

# Filter small files
python -m loc_treemap --min-lines 50

# Limit directory depth
python -m loc_treemap --max-depth 3

# Exclude additional directories
python -m loc_treemap --exclude tests docs migrations

# Custom output file
python -m loc_treemap --output my_project_treemap.html
```

### Command Line Options

| Option | Description | Default |
|--------|-------------|---------|
| `--root` | Root directory to analyze | Current directory (`.`) |
| `--backend` | Metrics backend (`radon` ships with the package, `scc` optional) | Auto *(scc if available, otherwise radon)* |
| `--metric` | Metric to visualize (`sloc`, `loc`, `lloc`, plus `code`, `lines`, `comment`, `blank`, `complexity` with `--backend scc`) | `sloc` |
| `--min-lines` | Ignore files below this line count | `0` |
| `--exclude` | Additional directories/files to exclude | `[]` |
| `--follow-symlinks` | Follow symbolic links | `False` |
| `--max-depth` | Maximum directory depth (0 = unlimited) | `0` |
| `--output` | Output HTML file path | `treemap_loc.html` |
| `--show-default-backend` | Print which backend would be chosen automatically and exit | _n/a_ |

Once you've installed `scc`, it will be chosen automatically. To pin a backend explicitly, export `LOC_TREEMAP_BACKEND=scc` (or `radon`). Requests for `--metric lloc` fall back to Radon even when scc is available.

### Python API

```python
from loc_treemap import generate_treemap

# Generate treemap with default settings
generate_treemap()

# With custom configuration
generate_treemap(
    root="/path/to/project",
    metric="sloc",
    min_lines=10,
    output="project_treemap.html"
)
```

## Understanding the Metrics

### SLOC (Source Lines of Code)
Pure source code lines, excluding:
- Blank lines
- Comment lines
- Docstrings

Best for understanding the actual code complexity.

### LOC (Lines of Code)
Total line count including:
- Source code
- Comments
- Blank lines
- Docstrings

Useful for understanding the overall file size.

### LLOC (Logical Lines of Code)
Count of logical statements. In Python, this typically means:
- Assignment statements
- Function/class definitions
- Control flow statements (if, for, while, etc.)
- Return statements

Best for understanding code complexity independent of formatting.

## Example Output

The generated treemap provides an interactive visualization where:
- **Rectangle Size**: Proportional to the number of lines of code
- **Hierarchy**: Nested rectangles represent directory structure
- **Colors**: Automatically assigned to distinguish different directories and files
- **Hover Information**: Shows path and exact line count for each file/directory
- **Click Navigation**: Click on directories to zoom in and explore subdirectories

The visualization helps you:
- Identify the largest files and modules in your codebase
- Understand the project structure at a glance
- Find potential refactoring candidates (overly large files)
- Compare relative sizes of different components
- Navigate through complex nested directory structures

## Use Cases

### Code Review and Refactoring
Quickly identify files that might be too large and need splitting:
```bash
python -m loc_treemap --min-lines 300 --metric sloc
```

### Project Onboarding
Help new team members understand the codebase structure:
```bash
python -m loc_treemap --max-depth 3 --output project_overview.html
```

### Technical Debt Assessment
Find areas with the most code concentration:
```bash
python -m loc_treemap --metric lloc --min-lines 100
```

### Documentation
Generate visualizations for project documentation:
```bash
python -m loc_treemap --exclude tests --output docs/codebase_structure.html
```

## Default Exclusions

The tool automatically excludes common non-source directories:
- `.git` - Version control
- `node_modules` - Node.js dependencies
- `__pycache__`, `.pytest_cache` - Python cache directories
- `.venv`, `venv` - Virtual environments
- `.mypy_cache`, `.ruff_cache` - Tool caches
- `.tox`, `.eggs` - Testing/packaging
- `dist`, `build` - Build artifacts

You can add additional exclusions with the `--exclude` option.

## Requirements

- Python 3.11+
- Dependencies (automatically installed):
  - `plotly` - For generating interactive visualizations
  - `pandas` - For data manipulation
  - `radon` - Bundled metrics backend (SLOC/LOC/LLOC)
- Optional tool (install separately):
  - [`scc`](https://github.com/boyter/scc) - High-performance backend for large repos

## Development

To set up the development environment:

```bash
# Clone the repository
git clone https://github.com/hesreallyhim/loc-treemap.git
cd loc-treemap

# Create virtual environment and install dependencies
make install-dev
```

### Available Commands

```bash
make help         # Show all available commands
make format       # Format code with black and ruff
make lint         # Run linting checks
make type-check   # Run type checking with mypy
make test         # Run tests with pytest
make test-cov     # Run tests with coverage report
make check        # Run all quality checks (lint, type-check, test)
make build        # Build distribution packages
make clean        # Clean up build artifacts
```

For the full list of commands, run `make help`.

## Testing

```bash
# Run tests
make test

# Run tests with coverage
make test-cov

# Run all quality checks
make check
```

## Current Limitations

- **Python Only**: Currently only analyzes Python files (`.py` extension)
- **Local Files**: Works with local filesystems only
- **Large Codebases**: Very large codebases (>100k files) may take time to process

## Troubleshooting

### No files found
If you get "No Python files matched the criteria":
- Ensure you're in a directory containing Python files
- Check if files are being excluded by default filters
- Try lowering `--min-lines` threshold or removing it entirely

### Large HTML files
For very large projects, the HTML output can be several MB:
- Use `--min-lines` to filter out small files
- Use `--max-depth` to limit traversal depth
- Use `--exclude` to skip test or vendor directories

## Roadmap

Future enhancements planned:
- [ ] Support for multiple programming languages
- [ ] Export to different formats (SVG, PNG, JSON)
- [ ] Configurable color schemes
- [ ] Complexity metrics beyond line counts
- [ ] Integration with CI/CD pipelines
- [ ] Comparison between different versions/branches
- [ ] Custom metrics via plugins

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Contributing

Please read [CONTRIBUTING.md](CONTRIBUTING.md) for details on our code of conduct and the process for submitting pull requests.

Contributions are welcome! Some ways to contribute:
- Add support for additional languages
- Improve performance for large codebases
- Add new visualization options
- Report bugs or request features

## Author

- **hesreallyhim** - <hesreallyhim@proton.me>

## Acknowledgments

- Built with [Plotly](https://plotly.com/) for interactive visualizations
- Computes metrics with [Radon](https://radon.readthedocs.io/) by default and can leverage [scc](https://github.com/boyter/scc) for high-performance analysis
- Inspired by various code visualization tools and the need for better codebase understanding
