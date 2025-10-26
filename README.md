# LOC Treemap

[![PyPI version](https://badge.fury.io/py/loc-treemap.svg)](https://pypi.org/project/loc-treemap/)
[![Python versions](https://img.shields.io/pypi/pyversions/loc-treemap.svg)](https://pypi.org/project/loc-treemap/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Generate a treemap visualization of your codebase reprebased on the number of lines of code

## Installation

```bash
pip install loc-treemap
```

## Usage

```python
import loc_treemap
```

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

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Contributing

Please read [CONTRIBUTING.md](CONTRIBUTING.md) for details on our code of conduct and the process for submitting pull requests.

## Author

- **hesreallyhim** - <hesreallyhim@proton.me>