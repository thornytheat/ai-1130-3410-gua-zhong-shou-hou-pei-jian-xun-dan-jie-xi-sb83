from copy import deepcopy

import pytest

from compass_codes.spindle_measure.contracts import StageInputError
from compass_codes.spindle_measure.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {"note": "JUN #016 axis 3.5mm hanger"}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_spindle_measure_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "axis_um") == 3500
    assert value_at(data, "axis_state") == "measured"
    assert value_at(data, "diameters") == [3500]
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_alternate_units_can_agree_exactly(inputs):
    change = {"note": "axis 3.5mm axis 0.35cm"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "axis_um") == 3500
    assert value_at(data, "diameters") == [3500]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_distinct_axles_go_to_review(inputs):
    change = {"note": "axis 3mm axis 4mm"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "axis_state") == "ambiguous"
    assert value_at(data, "axis_um") == None
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_zero_axis_is_not_a_measurement(inputs):
    change = {"note": "axis 0mm"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "axis_state") == "missing"
    assert value_at(data, "nonpositive_measurements") == [5]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_packaging_length_is_not_a_pin_dimension(inputs):
    change = {"note": "case 5cm #065"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "axis_state") == "missing"
    assert value_at(data, "diameters") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_note_is_a_contract_failure(inputs):
    inputs.pop("note")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "spindle_measure"
    assert invalid.value.fields == [{"field": "note", "kind": "missing"}]
    assert "note" in schema()["required"]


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
