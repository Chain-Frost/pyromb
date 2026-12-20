"""Exercise the public CATG GIS boundary using the existing projected witnesses."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from test_catg_mixed_topology import cross_station
from test_catg_reaches import mixed
from test_catg_topology import diversion
from test_gis_authoring_witness import SPLIT_NODE, SPLIT_REACHES, Feature, layers_for, ogr_layers, source
from test_storage_graph import directed

from pyromb import Builder, CatgAreaProvenance, CatgModel, CatgNode, CatgProfile, VectorLayer


class Layer(VectorLayer):
    def __init__(self, rows: tuple[Feature, ...]) -> None:
        self.rows = rows

    def geometry(self, i: int) -> list[tuple[float, float]]:
        return list(self.rows[i].points)

    def record(self, i: int) -> dict[str, object]:
        return dict(self.rows[i].fields)

    def __len__(self) -> int:
        return len(self.rows)


def build(draft: CatgModel, layers: dict[str, VectorLayer]) -> CatgModel:
    return Builder().catg_from_layers(
        draft,
        centroids=layers["centroids"],
        basins=layers["basins"],
        confluences=layers["confluences"],
        reaches=layers["reaches"],
        crs=dict.fromkeys(layers, "EPSG:28350"),
        endpoint_tolerance_m=0,
    )


@pytest.mark.parametrize(
    ("case", "draft"),
    [
        ("mixed", mixed()),
        ("mixed", mixed(CatgProfile.GE_645, translation=False)),
        ("cross_station", cross_station()),
        ("directed_storage", directed()),
        ("diversion", diversion()),
        ("diversion", diversion(-1)),
    ],
)
def test_catg_gis_matches_direct(case: str, draft: CatgModel, tmp_path: Path) -> None:
    vectors = ogr_layers(case, tmp_path)
    result = build(draft, vectors)
    assert result.render() == draft.render()
    direct = draft.preview()
    actual = result.preview()
    assert actual.controls == direct.controls
    assert actual.outputs == direct.outputs
    assert actual.interstation_areas == direct.interstation_areas
    assert actual.node_ordinals == direct.node_ordinals
    assert actual.reach_ordinals == direct.reach_ordinals
    assert actual.source_ordinals == direct.source_ordinals
    assert actual.storages == direct.storages
    assert actual.transfers == direct.transfers
    assert actual.translation_outputs == direct.translation_outputs
    assert all(a.area_provenance == CatgAreaProvenance("geometry-derived", a.identifier) for a in result.subareas)


def test_imports_engineering_values_without_using_plan_length() -> None:
    pytest.importorskip("osgeo.osr")
    direct = mixed()
    original = direct.reaches[0]
    draft = direct.derive(reaches=(replace(original, length_km=Decimal("9.5")), *direct.reaches[1:]))
    vectors = {name: Layer(rows) for name, rows in layers_for("mixed").items()}
    assert build(draft, vectors).render() == direct.render()
    override = replace(
        direct.subareas[0], area_km2=Decimal("2.5"),
        area_provenance=CatgAreaProvenance("caller-supplied", "Engineering schedule"),
    )
    assert build(direct.derive(subareas=(override,)), vectors).subareas == (override,)


@pytest.mark.parametrize(
    ("layer", "field", "value", "message"),
    [
        ("basins", "id", "missing", "missing IDs"),
        ("centroids", "subarea_id", "s1", "duplicate subarea ID"),
        ("reaches", "upstream_id", "b", "directed endpoints differ"),
        ("reaches", "length_km", "NaN", "finite decimal"),
        ("reaches", "t", "1.0000000000000001", "unsupported reach type"),
        ("confluences", "out", 0, "outlet flag differs"),
    ],
)
def test_gis_import_rejects_inconsistent_rows(layer: str, field: str, value: str | int, message: str) -> None:
    pytest.importorskip("osgeo.osr")
    rows = layers_for("cross_station")
    first, *others = rows[layer]
    rows[layer] = (replace(first, fields={**first.fields, field: value}), *others)
    with pytest.raises(ValueError, match=message):
        build(cross_station(), {name: Layer(items) for name, items in rows.items()})


@pytest.mark.parametrize("override", [False, True])
def test_gis_import_rejects_double_counted_square_kilometre(override: bool) -> None:
    pytest.importorskip("osgeo.osr")
    rows = layers_for("cross_station")
    # The original centroids at x=0 and x=2000 are each inside exactly one
    # polygon. The two 2 km² rectangles cover only 3 km² between them.
    _, first = source("a", "s1", 500, 0, 2000, 1000)
    _, second = source("c", "s2", 1500, 0, 2000, 1000)
    rows["basins"] = (second, first)
    draft = cross_station()
    if override:
        provenance = CatgAreaProvenance("caller-supplied", "Engineering schedule")
        draft = draft.derive(subareas=tuple(replace(a, area_provenance=provenance) for a in draft.subareas))
    with pytest.raises(ValueError, match="features 1 and 0 overlap in area"):
        build(draft, {name: Layer(items) for name, items in rows.items()})


def test_gis_import_rejects_swapped_polygon_identities() -> None:
    pytest.importorskip("osgeo.osr")
    rows = layers_for("cross_station")
    first, second = rows["basins"]
    rows["basins"] = (replace(first, fields=second.fields), replace(second, fields=first.fields))
    with pytest.raises(ValueError, match="outside its named basin"):
        build(cross_station(), {name: Layer(items) for name, items in rows.items()})


def test_gis_split_matches_typed_edit_and_refuses_changed_vertices() -> None:
    model = mixed(translation=False)
    rows = layers_for("mixed")
    original = model.reaches[1]
    middle = CatgNode("middle", "Middle")
    upstream = replace(original, downstream="middle", length_km=Decimal("0.800"), slope_m_per_m=Decimal("0.001"))
    downstream = replace(
        original, identifier="r2-tail", upstream="middle", length_km=Decimal("1.300"), slope_m_per_m=Decimal("0.0018"),
    )
    coordinates = {
        str(feature.fields["id"]): feature.points[0]
        for feature in (*rows["centroids"], *rows["confluences"], SPLIT_NODE)
    }
    options = {
        "node_coordinates": coordinates,
        "original_line": rows["reaches"][1].points,
        "upstream_line": SPLIT_REACHES[0].points[::-1],
        "downstream_line": SPLIT_REACHES[1].points,
    }
    actual = Builder().insert_on_catg_reach(model, "r2", middle, upstream, downstream, **options)
    assert actual.render() == model.insert_on_reach("r2", middle, upstream, downstream).render()
    with pytest.raises(ValueError, match="partition"):
        Builder().insert_on_catg_reach(
            model, "r2", middle, upstream, downstream,
            **{**options, "upstream_line": (SPLIT_REACHES[0].points[0], (401200, 6500015), SPLIT_NODE.points[0])},
        )


@pytest.mark.parametrize("provenance", [
    CatgAreaProvenance("caller-supplled", "schedule"),
    CatgAreaProvenance("geometry-derived", " "),
    {"origin": "caller-supplied"},
])
def test_gis_rejects_invalid_provenance_before_replacing_area(provenance: object) -> None:
    pytest.importorskip("osgeo.osr")
    model = mixed(CatgProfile.GE_645, translation=False)
    area = replace(model.subareas[0], area_km2=Decimal("345.2"), area_provenance=provenance)
    draft = model.derive(subareas=(area,))
    layers = {name: Layer(rows) for name, rows in layers_for("mixed").items()}
    with pytest.raises(ValueError, match="Area provenance"):
        build(draft, layers)
