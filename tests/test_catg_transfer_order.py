"""Transfer scopes follow the routed controls regardless of physical input order."""

import pytest

from pyromb import CatgOperation, CatgTransfer, CatgValidationError
from test_catg_transfers import FORMULA, transfer_model


@pytest.mark.parametrize("tail_count", [-1, 1, 4])
def test_disjoint_transfers_skip_intervening_print(tail_count: int) -> None:
    base = transfer_model(CatgTransfer("first", 1, "Baseflow", FORMULA, 1, ("r2",)))
    second = CatgTransfer("second", 0, "Loss", FORMULA, tail_count, ("r3",))
    model = base.derive(
        reaches=tuple(reversed(base.reaches)),
        operations=(
            *base.operations[:3],
            CatgOperation(7, "c", physical_print="Intermediate"),
            CatgOperation(19, "c", transfer=second),
            *base.operations[3:],
        ),
    )
    preview = model.preview()
    assert [binding.control_ordinal for binding in preview.transfers] == [2, 5]
    assert [binding.diagnostic_sites for binding in preview.transfers] == [
        (("r2", "downstream"), ("r2", "transfer")),
        (("r3", "downstream"), ("r3", "transfer")),
    ]


def test_invalid_distribution_precedes_later_stack_error() -> None:
    model = transfer_model(CatgTransfer("bad", 0, "Loss", FORMULA, 1, ("r3",)))
    broken = model.derive(operations=(*model.operations[:2], CatgOperation(4, "b"), *model.operations[2:]))
    with pytest.raises(CatgValidationError, match="ordered reach population") as error:
        broken.preview()
    assert error.value.diagnostic.location == "operation 2"
