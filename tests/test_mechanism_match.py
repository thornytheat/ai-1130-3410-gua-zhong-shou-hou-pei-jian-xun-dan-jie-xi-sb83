from copy import deepcopy

import pytest

from compass_codes.mechanism_match.contracts import StageInputError
from compass_codes.mechanism_match.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "axis_um": 3500,
    "model_tags": ["016"],
    "mounts": ["hanger"],
    "brand_state": "unique",
    "families": ["Junghans"],
    "catalog": [
        {
            "reference": "Q16-H",
            "code": "016",
            "family": "Junghans",
            "axis_um": 3500,
            "mount": "hanger",
        },
        {
            "reference": "Q16-S",
            "code": "016",
            "family": "Junghans",
            "axis_um": 3500,
            "mount": "screw",
        },
        {
            "reference": "H16-H",
            "code": "16",
            "family": "Hermle",
            "axis_um": 3500,
            "mount": "hanger",
        },
    ],
    "tolerance_um": 50,
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_mechanism_match_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "movement_ready") == True
    assert value_at(data, "candidates.0.reference") == "Q16-H"
    assert value_at(data, "mismatch.0.reference") == "Q16-S"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_unfamiliar_mount_cannot_be_imputed_from_catalog(inputs):
    change = {"mounts": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "movement_ready") == False
    assert value_at(data, "candidates") == []
    assert value_at(data, "mismatch.0.reason") == "need-customer-details"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_distance_at_tolerance_is_allowed(inputs):
    change = {"axis_um": 3550}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "candidates.0.error_um") == 50
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_distance_above_tolerance_blocks_reference(inputs):
    change = {"axis_um": 3551}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "candidates") == []
    assert value_at(data, "mismatch.0.reason") == "shaft-tolerance"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_axis_um_is_a_contract_failure(inputs):
    inputs.pop("axis_um")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "mechanism_match"
    assert invalid.value.fields == [{"field": "axis_um", "kind": "missing"}]
    assert "axis_um" in schema()["required"]


def test_reinspection_preserves_the_original_document(inputs):
    original = deepcopy(inputs)
    first = inspect(inputs)
    reordered = dict(reversed(tuple(inputs.items())))
    second = inspect({**reordered, "unrelated_document_reference": "R-extern"})
    assert first == second
    assert inputs == original
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64


def test_result_edits_do_not_contaminate_a_second_review(inputs):
    prior = inspect(inputs)
    expected = deepcopy(prior)
    prior["data"].clear()
    prior["observations"].clear()
    assert inspect(inputs) == expected
    assert set(expected["inputs"]) <= set(inputs) | {
        "exact_axis_um",
        "negated_mounts",
    }
