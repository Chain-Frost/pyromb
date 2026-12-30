"""Pure-Python legacy writer parity probe, executed on baseline/source/wheel."""

import argparse
import hashlib
import json

from pyromb import RORB, URBS, Catchment, Traveller
from pyromb.core.attributes.basin import Basin
from pyromb.core.attributes.confluence import Confluence
from pyromb.core.attributes.reach import Reach


def main() -> None:
    """Compare unmodified source/wheel bytes to the reviewed baseline expectations."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", action="store_true", help="Apply only the #67 corrections to ecd5caa")
    args = parser.parse_args()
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
        if args.baseline and model_name == "URBS":
            original = "578234131de7daca58a30aff54449f048086eab357e368d6719992ae315e2565"
            assert hashlib.sha256(data).hexdigest() == original
            # Junction J has no nominated basin. A and B are RAIN #1 and #2.
            data = data.replace(b"ROUTE THRU #0 L=", b"ROUTE L=")
            data = data.replace(b"\r\n2,A,", b"\r\n1,A,").replace(b"\r\n3,B,", b"\r\n2,B,")
        results[model_name] = {
            "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
            "downstream": downstream.tolist(), "upstream": upstream.tolist(),
        }
    print(json.dumps(results, sort_keys=True))


if __name__ == "__main__":
    main()
