"""Package the companion plugin without caches, local settings or test data."""

from argparse import ArgumentParser
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def package(target: Path) -> None:
    """Write a new archive suitable for QGIS Install from ZIP."""
    plugin = Path(__file__).resolve().parents[1] / "qgis" / "pyromb_gpkg"
    with ZipFile(target, "x", compression=ZIP_DEFLATED) as archive:
        for path in [plugin / "metadata.txt", *sorted(plugin.glob("*.py"))]:
            archive.write(path, path.relative_to(plugin.parent))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=Path("pyromb_gpkg.zip"))
    package(parser.parse_args().output)
