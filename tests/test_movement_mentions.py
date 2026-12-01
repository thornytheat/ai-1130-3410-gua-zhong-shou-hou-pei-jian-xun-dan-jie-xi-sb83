from copy import deepcopy

import pytest

from compass_codes.movement_mentions.contracts import StageInputError
from compass_codes.movement_mentions.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {"note": "JUN #016 axis 3.5mm hanger"}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_movement_mentions_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "model_tags") == ["016"]
    assert value_at(data, "markings.0.start") == 4
    assert value_at(data, "mounts") == ["hanger"]
    assert value_at(data, "mount_offsets.hanger") == [20]
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_leading_zero_stays_in_code(inputs):
    change = {"note": "JUN #016 vs #16"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "model_tags") == ["016", "16"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_accidental_hashtag_is_not_a_model(inputs):
    change = {"note": "serial is W#016"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "model_tags") == []
    assert value_at(data, "markings") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_denial_of_mount_does_not_add_alternate_fit(inputs):
    change = {"note": "#016 hanger not screw"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "mounts") == ["hanger"]
    assert value_at(data, "negated_mounts.screw") == [16]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_duplicate_reference_does_not_disambiguate_two_mounts(inputs):
    change = {"note": "#016 hanger or screw #016"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "model_tags") == ["016"]
    assert value_at(data, "mounts") == ["hanger", "screw"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_note_is_a_contract_failure(inputs):
    inputs.pop("note")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "movement_mentions"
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
