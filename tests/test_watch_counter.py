from copy import deepcopy

import pytest

from compass_codes.watch_counter.contracts import StageInputError
from compass_codes.watch_counter.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "candidates": [{"reference": "Q16-H", "error_um": 0}],
    "movement_ready": True,
    "counter": "north-repairs",
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_watch_counter_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "decision") == "issue-ticket"
    assert value_at(data, "handoff.reference") == "Q16-H"
    assert value_at(data, "handoff.counter") == "north-repairs"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_equidistant_movement_models_require_counter_review(inputs):
    change = {
        "candidates": [
            {"reference": "A", "error_um": 10},
            {"reference": "B", "error_um": 10},
        ]
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "decision") == "counter-review"
    assert value_at(data, "reason") == "ambiguous-pickup"
    assert value_at(data, "handoff.shortlist") == ["A", "B"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_zero_result_routes_to_counter(inputs):
    change = {"candidates": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "decision") == "counter-review"
    assert value_at(data, "handoff.reference") == None
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_unresolved_intention_never_issues_ticket(inputs):
    change = {"movement_ready": False}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "decision") == "counter-review"
    assert value_at(data, "reason") == "request-incomplete"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_candidates_is_a_contract_failure(inputs):
    inputs.pop("candidates")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "watch_counter"
    assert invalid.value.fields == [{"field": "candidates", "kind": "missing"}]
    assert "candidates" in schema()["required"]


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
    assert set(expected["inputs"]) == inputs.keys()
