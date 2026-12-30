"""Pure-Python legacy writer parity probe, executed on baseline/source/wheel."""

import hashlib
import json

from pyromb import RORB, URBS, Catchment, Traveller
from pyromb.core.attributes.basin import Basin
from pyromb.core.attributes.confluence import Confluence
from pyromb.core.attributes.reach import Reach


def main() -> None:
    """Emit the unchanged legacy output byte hashes and incidence matrices."""
    results = {}
    for model in (RORB(), URBS()):
        model_name = type(model).__name__
        catchment = Catchment(
            [Confluence("J", 5000, 0), Confluence("O", 7500, 0, True)],
            [Basin("A", 0, 0, 1.25, 0.2), Basin("B", 5000, 4000, 2.5, 0.3)],
            [Reach("R1", [(0, 0), (5000, 0)]),
             Reach("R2", [(5000, 4000), (5000, 0)]),
             Reach("R3", [(5000, 0), (7500, 0)])],
        )
        downstream, upstream = catchment.connect()
        text = Traveller(catchment).getVector(model)
        assert text
        data = text.encode("utf-8")
        results[model_name] = {
            "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
            "downstream": downstream.tolist(), "upstream": upstream.tolist(),
        }
    print(json.dumps(results, sort_keys=True))


if __name__ == "__main__":
    main()
