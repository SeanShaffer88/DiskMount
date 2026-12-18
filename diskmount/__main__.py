"""Allow `python -m diskmount`."""

from diskmount.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
