"""Check that the wheel ships the reviewed CATG demo with its optional dependencies deferred."""

import json
from importlib.resources import files
from pathlib import Path

import pytest


def test_installed_catg_recipe() -> None:
    """Check the original script bytes and run the packaged recipe where supported."""
    package = files("pyromb")
    script = package.joinpath("catg_workflow.py")
    (recipe,) = json.loads(package.joinpath("capabilities.json").read_text(encoding="utf-8"))
    assert recipe["id"] == "rorb.author_route_catg"
    assert recipe["module"] == "pyromb.catg_workflow"
    root = Path(__file__).resolve().parents[1]
    source = root / "examples" / "catg_workflow.py"
    if Path(str(package)).resolve() == root / "src" / "pyromb":
        # Hatch stages the maintained source only at wheel build time.
        import tomllib

        config = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
        mapping = config["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]
        assert mapping[source.relative_to(root).as_posix()] == "pyromb/catg_workflow.py"
        compile(recipe["example"], recipe["id"], "exec")
        return
    assert script.read_bytes() == source.read_bytes()
    pytest.importorskip("pyrorb.multi_event")
    exec(recipe["example"], {})
