"""Module entry point mapping to :func:`loc_treemap.loc_treemap.main`."""

from loc_treemap.loc_treemap import main as generate_treemap


def main() -> int:
    """Invoke the CLI entry point and propagate its exit code."""

    return generate_treemap()


if __name__ == "__main__":
    raise SystemExit(main())
