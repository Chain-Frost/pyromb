"""Build catchment entities from the public VectorLayer interface."""

import math
from collections.abc import Mapping, Sequence
from dataclasses import replace
from decimal import Decimal, InvalidOperation
from typing import Protocol, SupportsFloat, cast

from ...math import geometry
from ...models.catg import CatgAreaProvenance, CatgModel, CatgNode, CatgReach, _validate_area_provenance
from ..attributes.basin import Basin
from ..attributes.confluence import Confluence
from ..attributes.reach import Reach, ReachType
from ._authoring_preflight import (
    XY,
    EndpointIndex,
    directed_line,
    endpoint_tolerance,
    index_records,
    physical_id,
    point_xy,
    require_join,
    validate_projected_crs,
    validate_split,
)
from ._spatial import EnvelopeIndex
from .vector_layer import VectorLayer


def _decimal(value: object, location: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError(f"{location}: expected a finite decimal number")
    try:
        # OGR uses float for real fields, including exact whole numbers.
        text = str(value).removesuffix(".0") if isinstance(value, float) else str(value)
        number = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"{location}: expected a finite decimal number") from exc
    if not number.is_finite():
        raise ValueError(f"{location}: expected a finite decimal number")
    return number


class _Record(Protocol):
    """The field access shared by dictionaries and QGIS feature records."""

    def __getitem__(self, key: str, /) -> object: ...


class Builder:
    """Build and validate the entities consumed by Catchment.

    A calling application (including the QGIS plugin) only needs to implement
    VectorLayer.geometry(), record(), and __len__().
    """

    @staticmethod
    def _is_missing(value: object) -> bool:
        """Recognise Python None, blank strings, and QGIS 3 null QVariants."""
        if value is None or (isinstance(value, str) and not value.strip()):
            return True
        is_null = getattr(value, "isNull", None)
        return bool(is_null()) if callable(is_null) else False

    @staticmethod
    def _record(layer: VectorLayer, index: int, fields: tuple[str, ...], kind: str) -> _Record:
        record: _Record = layer.record(index)
        for field in fields:
            try:
                value = record[field]
            except (KeyError, IndexError, TypeError) as exc:
                raise ValueError(
                    f"{kind} feature {index} is missing required field {field!r}"
                ) from exc
            if Builder._is_missing(value):
                raise ValueError(
                    f"{kind} feature {index} has an empty required field {field!r}"
                )
        return record

    @staticmethod
    def _real(value: object, kind: str, index: int, field: str) -> float:
        """Check numeric model attributes."""
        if isinstance(value, bool):
            raise ValueError(f"{kind} feature {index}: {field!r} must be numeric")
        try:
            # Conversion is deliberately delegated to float at this data boundary.
            result = float(cast(str | SupportsFloat, value))
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{kind} feature {index}: {field!r} must be numeric") from exc
        if not math.isfinite(result):
            raise ValueError(f"{kind} feature {index}: {field!r} must be finite")
        return result

    @staticmethod
    def _binary(value: object, kind: str, index: int, field: str) -> bool:
        """Accept boolean/integer 0 or 1, never an arbitrary truthy value."""
        if isinstance(value, bool):
            return value
        if isinstance(value, str) or value not in (0, 1):
            raise ValueError(f"{kind} feature {index}: {field!r} must be 0 or 1")
        return bool(value)

    @staticmethod
    def _reach_type(value: object, index: int) -> ReachType:
        number = Builder._real(value, "Reach", index, "t")
        if not number.is_integer():
            raise ValueError(f"Reach feature {index}: 't' must be an integer")
        try:
            return ReachType(int(number))
        except ValueError as exc:
            raise ValueError(
                f"Reach feature {index}: unsupported reach type {number:g}"
            ) from exc

    @staticmethod
    def _point(layer: VectorLayer, index: int, kind: str) -> tuple[float, float]:
        coordinates = layer.geometry(index)
        if not coordinates:
            raise ValueError(
                f"{kind} feature {index} has no geometry; "
                "repair or delete the empty feature in QGIS"
            )
        if len(coordinates) != 1:
            raise ValueError(f"{kind} feature {index} must have exactly one point")
        try:
            x, y = float(coordinates[0][0]), float(coordinates[0][1])
        except (TypeError, ValueError, IndexError, OverflowError) as exc:
            raise ValueError(f"{kind} feature {index} has invalid coordinates") from exc
        if not math.isfinite(x) or not math.isfinite(y):
            raise ValueError(f"{kind} feature {index} has non-finite coordinates")
        return x, y

    def reach(self, reach: VectorLayer) -> list[Reach]:
        """Build reaches, rejecting missing attributes and degenerate lines."""
        reaches = []
        for i in range(len(reach)):
            record = self._record(reach, i, ("id", "t", "s"), "Reach")
            points = reach.geometry(i)
            if not points:
                raise ValueError(
                    f"Reach feature {i} has no geometry; "
                    "repair or delete the empty feature in QGIS"
                )
            try:
                geometry.validate_line(points)
            except ValueError as exc:
                raise ValueError(f"Reach feature {i}: {exc}") from exc
            kind = self._reach_type(record["t"], i)
            slope = self._real(record["s"], "Reach", i, "s")
            if slope < 0:
                raise ValueError(f"Reach feature {i}: 's' must not be negative")
            reaches.append(Reach(cast(str, record["id"]), points, kind, slope))
        return reaches

    def basin(self, centroid: VectorLayer, basin: VectorLayer) -> list[Basin]:
        """Assign each centroid to its containing basin polygon, not the nearest centre.

        Every centroid must lie in exactly one polygon and each polygon must
        belong to exactly one centroid. Ambiguous or incomplete GIS inputs
        raise instead of silently writing wrong catchment areas.

        Polygon coordinates must use a projected CRS in metres. The current
        VectorLayer interface supplies flattened XY coordinates. Polygons
        with interior rings (holes) or multiple parts are not supported and
        must be corrected in QGIS before building. Source geometry type and
        CRS are not exposed; callers must verify these properties.
        """
        return self._basins(centroid, basin)

    def _basins(
        self,
        centroid: VectorLayer,
        basin: VectorLayer,
        *,
        named_polygons: Mapping[str, int] | None = None,
    ) -> list[Basin]:
        if not len(centroid) or not len(basin):
            raise ValueError("Centroid and basin layers must both contain features")

        # The OGR geometries are created just once; the geometry backend remains
        # in pyromb.math.geometry rather than leaking into the calling app.
        polygons = []
        for i in range(len(basin)):
            vertices = basin.geometry(i)
            if not vertices:
                raise ValueError(
                    f"Basin polygon feature {i} has no geometry; "
                    "repair or delete the empty feature in QGIS"
                )
            try:
                polygon = geometry.ogr_polygon(vertices)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Basin polygon feature {i}: {exc}") from exc
            polygons.append(polygon)

        envelopes = EnvelopeIndex(polygon.GetEnvelope() for polygon in polygons)
        basins: list[Basin] = []
        assigned: set[int] = set()
        identifiers: set[object] = set()
        for i in range(len(centroid)):
            record = self._record(centroid, i, ("id", "fi"), "Centroid")
            if record["id"] in identifiers:
                raise ValueError(
                    f"Centroid feature {i} has duplicate catchment id {record['id']!r}"
                )
            identifiers.add(record["id"])
            impervious = self._real(record["fi"], "Centroid", i, "fi")
            if not 0 <= impervious <= 1:
                raise ValueError(
                    f"Centroid feature {i}: 'fi' must be between 0 and 1"
                )
            point = self._point(centroid, i, "Centroid")
            matches = [
                j for j in envelopes.candidates(*point) if geometry.contains(polygons[j], point)
            ]
            if len(matches) != 1:
                raise ValueError(
                    f"Centroid {record['id']!r} at {point} must be inside exactly "
                    f"one basin polygon; matched {matches}"
                )

            polygon_index = matches[0]
            if named_polygons is not None and polygon_index != named_polygons[cast(str, record["id"])]:
                raise ValueError(f"Centroid {record['id']!r} is outside its named basin polygon")
            if polygon_index in assigned:
                raise ValueError(
                    f"Basin polygon {polygon_index} contains multiple centroids "
                    f"(including {record['id']!r})"
                )
            assigned.add(polygon_index)

            # Existing Pyromb units: projected coordinates in metres, area in km2.
            area = geometry.ogr_area(polygons[polygon_index]) / 1e6
            basins.append(Basin(cast(str, record["id"]), point[0], point[1], area, impervious))

        unassigned = sorted(set(range(len(polygons))) - assigned)
        if unassigned:
            raise ValueError(f"Basin polygons without centroids: {unassigned}")
        # Unique centroid assignments alone cannot exclude double-counted area.
        geometry.validate_basin_interiors(polygons)
        return basins

    def catg_from_layers(
        self,
        draft: CatgModel,
        *,
        centroids: VectorLayer,
        basins: VectorLayer,
        confluences: VectorLayer,
        reaches: VectorLayer,
        crs: Mapping[str, str],
        endpoint_tolerance_m: float,
    ) -> CatgModel:
        """Bind four projected vector layers to an explicitly ordered CATG draft.

        The draft supplies identities, directed topology, operations, and
        schematic positions. Layer fields supply reach engineering values,
        source FI, and polygon-derived areas. Explicit caller-supplied area
        overrides on the draft retain their value and provenance.

        Verify each provider's CRS and single-part XY geometry before exposing
        flattened coordinates. This method checks the declarations and the
        available coordinates, and uses the existing CATG validator.
        """
        validate_projected_crs(crs, layers=("centroids", "basins", "confluences", "reaches"))
        tolerance = endpoint_tolerance(endpoint_tolerance_m)
        point_layers = (
            (centroids, "centroid", ("id", "subarea_id", "fi")),
            (confluences, "confluence", ("id", "out")),
        )
        coordinates: dict[str, XY] = {}
        outlets: dict[str, bool] = {}
        source_nodes: dict[str, str] = {}
        fractions: dict[str, Decimal] = {}
        for layer, kind, fields in point_layers:
            for index in range(len(layer)):
                record = self._record(layer, index, fields, kind)
                location = f"{kind} feature {index}"
                identifier = physical_id(record["id"], location)
                if identifier in coordinates:
                    raise ValueError(f"{location}: duplicate node ID {identifier!r}")
                points = layer.geometry(index)
                if len(points) != 1:
                    raise ValueError(f"{location}: expected exactly one point")
                coordinates[identifier] = point_xy(points[0], location)
                outlets[identifier] = (
                    self._binary(record["out"], kind, index, "out") if kind == "confluence" else False
                )
                if kind == "centroid":
                    source_id = physical_id(record["subarea_id"], location)
                    if source_id in source_nodes:
                        raise ValueError(f"{location}: duplicate subarea ID {source_id!r}")
                    source_nodes[source_id] = identifier
                    fractions[source_id] = _decimal(record["fi"], f"{location} FI")

        require_join(coordinates, (node.identifier for node in draft.nodes), kind="Node")
        require_join(source_nodes, (area.identifier for area in draft.subareas), kind="Subarea")
        for node in draft.nodes:
            if outlets[node.identifier] != node.outlet:
                raise ValueError(f"Node {node.identifier!r}: outlet flag differs from the CATG draft")
        for area in draft.subareas:
            _validate_area_provenance(area)
            if source_nodes[area.identifier] != area.node_id:
                raise ValueError(f"Subarea {area.identifier!r}: centroid node differs from the CATG draft")
        polygon_records = index_records((basins.record(i) for i in range(len(basins))), field="id", kind="Basin")
        require_join(polygon_records, source_nodes, kind="Basin")
        polygon_indices = {identifier: index for index, identifier in enumerate(polygon_records)}
        named_polygons = {node: polygon_indices[source] for source, node in source_nodes.items()}
        matched = self._basins(centroids, basins, named_polygons=named_polygons) if source_nodes else ()
        geometry_areas = {
            basin.name: _decimal(basin.area, f"Basin {basin.name!r} area (km²)") for basin in matched
        }
        source_areas = tuple(
            replace(area, impervious_fraction=fractions[area.identifier])
            if area.area_provenance is not None and area.area_provenance.origin == "caller-supplied"
            else replace(
                area,
                area_km2=geometry_areas[area.node_id],
                impervious_fraction=fractions[area.identifier],
                area_provenance=CatgAreaProvenance("geometry-derived", area.identifier),
            )
            for area in draft.subareas
        )
        reach_fields = ("id", "upstream_id", "downstream_id", "length_km", "t", "s")
        edge_records = index_records(
            (self._record(reaches, i, reach_fields, "Reach") for i in range(len(reaches))),
            field="id",
            kind="Reach",
        )
        require_join(edge_records, (reach.identifier for reach in draft.reaches), kind="Reach")
        by_id = {reach.identifier: reach for reach in draft.reaches}
        endpoints = EndpointIndex(coordinates)
        bound_reaches: dict[str, CatgReach] = {}
        for index, (identifier, record) in enumerate(edge_records.items()):
            original = by_id[identifier]
            label = f"Reach {identifier!r}"
            start = physical_id(record["upstream_id"], label)
            end = physical_id(record["downstream_id"], label)
            if (start, end) != (original.upstream, original.downstream):
                raise ValueError(f"{label}: directed endpoints differ from the CATG draft")
            directed_line(
                reaches.geometry(index), endpoints, upstream_id=start, downstream_id=end,
                tolerance_m=tolerance, location=label,
            )
            kind = _decimal(record["t"], f"{label} type")
            try:
                reach_type = ReachType(kind)
            except ValueError as exc:
                raise ValueError(f"{label}: unsupported reach type {kind}") from exc
            bound_reaches[identifier] = replace(
                original,
                length_km=_decimal(record["length_km"], f"{label} physical length (km)"),
                slope_m_per_m=_decimal(record["s"], f"{label} slope (m/m)"),
                reach_type=reach_type,
            )
        result = draft.derive(
            reaches=tuple(bound_reaches[reach.identifier] for reach in draft.reaches),
            subareas=source_areas,
        )
        result.preview()
        return result

    def insert_on_catg_reach(
        self,
        model: CatgModel,
        reach_id: str,
        node: CatgNode,
        upstream: CatgReach,
        downstream: CatgReach,
        *,
        node_coordinates: Mapping[str, XY],
        original_line: Sequence[XY],
        upstream_line: Sequence[XY],
        downstream_line: Sequence[XY],
    ) -> CatgModel:
        """Apply a typed reach split after validating the explicit XY partition.

        Supply the existing and new node positions in one verified projected
        metre CRS. The split uses exact represented coordinates and preserves
        the independent physical lengths and schematic positions.
        """
        original = next((reach for reach in model.reaches if reach.identifier == reach_id), None)
        if original is None:
            raise ValueError(f"Unknown reach {reach_id!r}")
        require_join(
            node_coordinates, (*(item.identifier for item in model.nodes), node.identifier), kind="Split node",
        )
        existing_coordinates = {key: xy for key, xy in node_coordinates.items() if key != node.identifier}
        oriented = []
        for reach, line, coordinates in (
            (original, original_line, existing_coordinates),
            (upstream, upstream_line, node_coordinates),
            (downstream, downstream_line, node_coordinates),
        ):
            oriented.append(directed_line(
                line, coordinates, upstream_id=reach.upstream, downstream_id=reach.downstream,
                tolerance_m=0, location=f"Split reach {reach.identifier!r}",
            ))
        validate_split(*oriented, split_point=node_coordinates[node.identifier], location=f"Split reach {reach_id!r}")
        return model.insert_on_reach(reach_id, node, upstream, downstream)

    def confluence(self, confluence: VectorLayer) -> list[Confluence]:
        """Build confluences, checking their required attributes and point geometry."""
        confluences = []
        for i in range(len(confluence)):
            record = self._record(confluence, i, ("id", "out"), "Confluence")
            x, y = self._point(confluence, i, "Confluence")
            outlet = self._binary(record["out"], "Confluence", i, "out")
            confluences.append(Confluence(cast(str, record["id"]), x, y, outlet))
        outlet_count = sum(item.isOut for item in confluences)
        if outlet_count != 1:
            raise ValueError(
                f"Confluences must have exactly one outlet ('out'=1); found {outlet_count}"
            )
        return confluences
