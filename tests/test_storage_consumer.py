"""Optional canonical-reader semantic checks for authored fixed-storage files."""
from decimal import Decimal

import pytest

from test_storage_authoring import parametric, tabulated, with_storage

pytest.importorskip("pyrorb.rorb_codec")
from pyrorb.rorb_codec import parse_catg  # noqa: E402
from pyromb.models.storage import ParametricDischarge, TabulatedDischarge


@pytest.mark.parametrize("code", [6, 16])
@pytest.mark.parametrize("factory", [parametric, tabulated])
def test_fixed_storage_semantic_readback(code, factory):
    authored = factory()
    model = with_storage(authored, code=code)
    parsed = parse_catg(model.render().encode("ascii")).model
    assert [int(c.code) for c in parsed.controls] == [c.code for c in model.preview().controls]
    (actual,) = parsed.storages
    assert actual.label == authored.name
    assert parsed.controls[-2].storage_id == actual.identifier
    assert actual.identifier == "storage_1"
    if isinstance(authored.discharge, TabulatedDischarge):
        assert actual.storage_discharge == authored.discharge.pairs
    elif isinstance(authored.discharge, ParametricDischarge):
        assert (actual.ks, actual.ms) == (authored.discharge.ks, authored.discharge.ms)
    assert parsed.subareas[0].area_km2 == Decimal("1.25")
