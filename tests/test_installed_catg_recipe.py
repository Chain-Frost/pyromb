"""Check that the wheel ships the reviewed CATG demo with its optional dependencies deferred."""

import json
from importlib.resources import files
from pathlib import Path

import pytest


def test_installed_catg_recipe() -> None:
    """Check the original script bytes and run the packaged recipe where supported."""
    package = files("pyromb")
    script = package.joinpath("catg_workflow.py")
    if not script.is_file():
        if Path(str(package)).resolve() == Path(__file__).resolve().parents[1] / "src" / "pyromb":
            pytest.skip("The example is staged when building the wheel.")
        pytest.fail("Missing installed CATG example")
    source = Path(__file__).resolve().parents[1] / "examples" / "catg_workflow.py"
    assert script.read_bytes() == source.read_bytes()
    (recipe,) = json.loads(package.joinpath("capabilities.json").read_text(encoding="utf-8"))
    assert recipe["id"] == "rorb.author_route_catg"
    assert recipe["module"] == "pyromb.catg_workflow"
    pytest.importorskip("pyrorb.multi_event")
    exec(recipe["example"], {})
