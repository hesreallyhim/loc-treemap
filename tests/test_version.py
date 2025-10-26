"""Test version consistency across the project."""

import re
from pathlib import Path


def test_version_format() -> None:
    """Test that version follows semantic versioning format."""
    from loc_treemap import __version__

    # Check version format (X.Y.Z)
    pattern = r"^\d+\.\d+\.\d+$"
    assert re.match(pattern, __version__), f"Version {__version__} doesn't follow X.Y.Z format"


def test_version_consistency() -> None:
    """Test that version is consistent across all files."""
    from loc_treemap import __version__

    # Check version in pyproject.toml
    pyproject_path = Path(__file__).parent.parent / "pyproject.toml"
    if pyproject_path.exists():
        content = pyproject_path.read_text()
        # Extract version from pyproject.toml
        match = re.search(r'version = "([^"]+)"', content)
        if match:
            pyproject_version = match.group(1)
            assert __version__ == pyproject_version, (
                f"Version mismatch: __version__.py has {__version__}, "
                f"pyproject.toml has {pyproject_version}"
            )


def test_version_info() -> None:
    """Test that version_info tuple is correctly generated."""
    from loc_treemap import __version__, __version_info__

    # Parse version string
    expected = tuple(int(i) for i in __version__.split("."))
    assert (
        __version_info__ == expected
    ), f"Version info mismatch: expected {expected}, got {__version_info__}"


def test_package_imports() -> None:
    """Test that the package can be imported."""
    import loc_treemap

    # Check that version is accessible
    assert hasattr(loc_treemap, "__version__")
    assert hasattr(loc_treemap, "__version_info__")
