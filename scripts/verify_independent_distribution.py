"""Review-only source distribution and wheel integrity checks."""

import base64
import csv
import hashlib
import importlib.metadata
import io
import sys
import tarfile
import zipfile
from pathlib import Path, PurePosixPath


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_archive(wheel: Path, sdist: Path, root: Path) -> dict[str, str]:
    with zipfile.ZipFile(wheel) as archive:
        assert archive.testzip() is None
        entries = archive.namelist()
        assert len(entries) == len(set(entries))
        record, = (n for n in entries if n.endswith(".dist-info/RECORD"))
        rows = list(csv.reader(io.StringIO(archive.read(record).decode("utf-8"))))
        assert len(rows) == len({row[0] for row in rows})
        assert {row[0] for row in rows} == set(entries)
        for name, fingerprint, size in rows:
            if name == record:
                assert not fingerprint and not size
                continue
            data = archive.read(name)
            algorithm, encoded = fingerprint.split("=", 1)
            assert algorithm == "sha256"
            assert base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=") == encoded, name
            assert len(data) == int(size), name
        payload = {n: digest(archive.read(n)) for n in entries if n.startswith("pyromb/")}
        assert payload and "pyromb/resources/formatting.json" in payload
        assert any(n.endswith(".dist-info/METADATA") for n in entries)
        source = {p.relative_to(root / "src").as_posix(): digest(p.read_bytes())
                  for p in (root / "src" / "pyromb").rglob("*")
                  if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"}
        assert source == payload, (source.keys() - payload.keys(), payload.keys() - source.keys())
    with tarfile.open(sdist, "r:gz") as archive:
        members = archive.getmembers()
        names = [PurePosixPath(m.name) for m in members]
        assert len(names) == len(set(names))
        assert all(not n.is_absolute() and ".." not in n.parts for n in names)
        roots = {n.parts[0] for n in names}
        assert len(roots) == 1
        prefix = roots.pop() + "/"
        assert all(m.isfile() or m.isdir() for m in members)
        files = {m.name.removeprefix(prefix): m for m in members if m.isfile()}
        assert {"pyproject.toml", "PKG-INFO", "README.md"} <= files.keys()
        for relative, expected in payload.items():
            member = files["src/" + relative]
            stream = archive.extractfile(member)
            assert stream is not None and digest(stream.read()) == expected, relative
        assert not any(PurePosixPath(n).suffix.lower() in {".exe", ".dll", ".pyd"} for n in files)
        print(f"verified sdist members: {len(files)}; wheel RECORD entries: {len(rows)}; package files: {len(payload)}")
    return payload


def main() -> None:
    root = Path(sys.argv[1]).resolve()
    wheel, = (root / "dist").glob("*.whl")
    sdist, = (root / "dist").glob("*.tar.gz")
    expected = verify_archive(wheel, sdist, root)
    import pyromb

    module = Path(pyromb.__file__).resolve()
    assert not module.is_relative_to(root), module
    installed = module.parent
    actual = {f"pyromb/{p.relative_to(installed).as_posix()}": digest(p.read_bytes())
              for p in installed.rglob("*")
              if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"}
    assert actual == expected, (actual.keys() - expected.keys(), expected.keys() - actual.keys())
    assert importlib.metadata.version("pyromb") == "0.3.1"
    print(f"installed payload verified: {module}; {len(actual)} byte-identical package files")


if __name__ == "__main__":
    main()
