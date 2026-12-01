from copy import deepcopy

import pytest

from compass_codes.brand_dictionary.contracts import StageInputError
from compass_codes.brand_dictionary.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "words": ["jun", "axis", "mm", "hanger"],
    "aliases": [
        {"word": "jun", "family": "Junghans"},
        {"word": "jg", "family": "Junghans"},
        {"word": "hermle", "family": "Hermle"},
    ],
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_brand_dictionary_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "families") == ["Junghans"]
    assert value_at(data, "brand_state") == "unique"
    assert value_at(data, "alias_evidence.0.word") == "jun"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_homograph_alias_cannot_choose_a_family(inputs):
    change = {
        "aliases": [
            {"word": "jun", "family": "Junghans"},
            {"word": "jun", "family": "Juno"},
        ]
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "brand_state") == "ambiguous"
    assert value_at(data, "families") == ["Junghans", "Juno"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_equivalent_brand_aliases_still_one_brand(inputs):
    change = {"words": ["jun", "jg"]}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "brand_state") == "unique"
    assert value_at(data, "families") == ["Junghans"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_part_of_longer_word_is_not_a_brand(inputs):
    change = {"words": ["junior"]}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "brand_state") == "unknown"
    assert value_at(data, "families") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_words_is_a_contract_failure(inputs):
    inputs.pop("words")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "brand_dictionary"
    assert invalid.value.fields == [{"field": "words", "kind": "missing"}]
    assert "words" in schema()["required"]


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
