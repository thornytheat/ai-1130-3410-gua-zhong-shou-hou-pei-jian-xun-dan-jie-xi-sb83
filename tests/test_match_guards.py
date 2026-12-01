from copy import deepcopy

from compass_codes.mechanism_match.service import execute
from conftest import value_at


CATALOG = [
    {
        "reference": "Q16-H",
        "code": "016",
        "family": "Junghans",
        "axis_um": 3595,
        "mount": "hanger",
    },
]
BASE = {
    "axis_um": 3545,
    "model_tags": ["016"],
    "mounts": ["hanger"],
    "brand_state": "unique",
    "families": ["Junghans"],
    "catalog": deepcopy(CATALOG),
    "tolerance_um": 50,
}


def test_rounding_only_fit_cannot_sign_a_pickup_ticket():
    # 量化误差 50（看似合格），精确误差 50.5（越界）→ 拒绝
    guarded = execute({**BASE, "exact_axis_um": 3544.5})
    assert value_at(guarded, "candidates") == []
    assert value_at(guarded, "mismatch.0.reason") == "shaft-tolerance"


def test_integer_axis_still_uses_quantized_tolerance_without_exact_value():
    legacy = execute(deepcopy(BASE))
    assert value_at(legacy, "candidates.0.reference") == "Q16-H"
    assert value_at(legacy, "candidates.0.error_um") == 50


def test_exact_value_at_tolerance_boundary_is_allowed():
    allowed = execute({**BASE, "exact_axis_um": 3545.0})
    assert value_at(allowed, "candidates.0.reference") == "Q16-H"


def test_denied_mount_never_enters_the_candidate_scope():
    catalog = [
        {
            "reference": "Q16-S",
            "code": "016",
            "family": "Junghans",
            "axis_um": 3500,
            "mount": "screw",
        },
        {
            "reference": "Q16-H",
            "code": "016",
            "family": "Junghans",
            "axis_um": 3500,
            "mount": "hanger",
        },
    ]
    payload = {
        "axis_um": 3500,
        "model_tags": ["016"],
        "mounts": ["hanger"],
        "brand_state": "unique",
        "families": ["Junghans"],
        "catalog": catalog,
        "tolerance_um": 50,
        "negated_mounts": {"screw": [16]},
    }
    data = execute(payload)
    assert [row["reference"] for row in data["candidates"]] == ["Q16-H"]
    denied = next(row for row in data["mismatch"] if row["reference"] == "Q16-S")
    assert denied["reason"] == "denied-mount"


def test_denied_mount_accepts_a_list_form_too():
    payload = {**BASE, "catalog": deepcopy(CATALOG), "negated_mounts": ["hanger"]}
    data = execute(payload)
    assert value_at(data, "mismatch.0.reason") == "denied-mount"
    assert value_at(data, "candidates") == []
