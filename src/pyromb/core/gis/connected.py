"""Adapt a connected legacy catchment to the typed CATG authoring model."""

import math
from decimal import Decimal

from ...models.catg import CatgModel, CatgNode, CatgReach, CatgSubarea
from ...models.ge_format import CatgProfile
from ..attributes.basin import Basin
from ..attributes.confluence import Confluence
from ..attributes.reach import ReachType
from ..catchment import _coordinate
from ..traveller import Traveller
from .auto_routing import auto_operations


def connected_model(traveller: Traveller) -> tuple[CatgModel, dict[str, float]]:
    """Compile the already oriented network without advancing the traveller."""
    catchment = traveller._catchment
    outlet = traveller.getStart()
    nodes: list[CatgNode] = []
    subareas: list[CatgSubarea] = []
    for index, node in enumerate(catchment._vertices):
        name = str(node.name)
        x, y = node.coordinates()
        nodes.append(CatgNode(name, name, _coordinate(x), _coordinate(y), index == outlet))
        if isinstance(node, Basin):
            subareas.append(CatgSubarea(name, name, Decimal(str(node.area)), Decimal(str(node.fi))))

    sequences = {id(reach): sequence for sequence, reach in enumerate(catchment._edges)}
    reach_rows: dict[str, dict[str, object]] = {}
    reaches: list[CatgReach] = []
    drawing_slopes: dict[str, float] = {}
    for index, node in enumerate(nodes):
        downstream = traveller.down(index)
        if index == outlet:
            source_node = traveller.getNode(index)
            if not isinstance(source_node, Confluence) or not source_node.isOut:
                raise ValueError(f"Connected outlet {node.display_name!r} is no longer marked as an outlet")
            if downstream != traveller._endSentinel:
                raise ValueError(f"Outlet {node.display_name!r} unexpectedly has a downstream link")
            continue
        if downstream == traveller._endSentinel:
            raise ValueError(f"Non-outlet node {node.display_name!r} has no downstream reach")

        reach = traveller.getReach(index)
        name = str(reach.name)
        if not isinstance(reach.type, ReachType):
            raise ValueError(f"Reach {name!r} has an unknown ordinary reach type")
        length_km = Decimal(f"{reach.length() / 1000:.3f}")
        if not length_km.is_finite() or length_km <= 0:
            raise ValueError(f"Reach {name!r} requires a positive representable length in km")
        if not math.isfinite(reach.slope) or reach.slope < 0:
            raise ValueError(f"Reach {name!r} requires a finite nonnegative slope in m/m")
        start_x, start_y = map(_coordinate, reach.getStart().coordinates())
        end_x, end_y = map(_coordinate, reach.getEnd().coordinates())
        active_slope = reach.type in (ReachType.UNLINED, ReachType.LINED)
        if not active_slope:
            drawing_slopes[name] = reach.slope
        reaches.append(CatgReach(
            name, name, node.identifier, nodes[downstream].identifier,
            length_km, Decimal(str(reach.slope)) if active_slope else Decimal(0),
            float((end_x - start_x) / 2 + start_x), float((end_y - start_y) / 2 + start_y),
            reach.type,
        ))
        reach_rows[name] = {"seq": sequences[id(reach)]}

    profile = CatgProfile.GE_645
    operations = auto_operations(
        nodes, reaches, subareas, {nodes[outlet].identifier: {"station": "Outlet"}}, reach_rows,
        profile=profile,
    )
    model = CatgModel("REACH", profile, tuple(nodes), tuple(reaches), tuple(subareas), operations, reach_header=0)
    return model, drawing_slopes
