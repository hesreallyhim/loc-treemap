"""Main entry point for the LOC treemap visualization."""
import sys
from pathlib import Path

from loc_treemap.loc_treemap import main as generate_treemap


def main() -> None:
    # Get the root directory and output file from command line arguments
    root_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    output_file = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("treemap.html")

    # Generate the LOC treemap
    generate_treemap()

if __name__ == "__main__":
    main()
