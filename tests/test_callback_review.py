from copy import deepcopy

import pytest

from compass_codes.callback_review import service as svc
from compass_codes.callback_review.algorithm import open_sheet
from compass_codes.callback_review.contracts import (
    MOUNT_TERMS,
    StageInputError,
    decode_answer,
    inventory,
)
from compass_codes.documents import read_scenario
from conftest import value_at


@pytest.fixture(autouse=True)
def clean_registry(tmp_path, monkeypatch):
    monkeypatch.setenv("REVIEW_STORE_PATH", str(tmp_path / "sheets.json"))
    from compass_codes.callback_review import service as service_module

    fresh = service_module.ReviewRegistry()
    monkeypatch.setattr(svc, "REGISTRY", fresh)
    yield
    fresh.reset()


@pytest.fixture
def case():
    document = deepcopy(read_scenario("regular"))
    document["note"] = "JUN #016 axis 3.5mm"
    return document


def test_missing_mount_opens_an_awaiting_review_sheet(case):
    sheet = open_sheet(case)
    assert sheet["status"] == "awaiting-answer"
    assert sheet["question"] == "mount"
    assert sheet["missing"] == ["mount"]
    assert sheet["result"] is None
    assert sheet["revision"] == 0
    assert sheet["sheet_id"].startswith("RV-")


def test_acceptance_mount_answer_issues_the_original_pickup_ticket(case):
    sheet = svc.open_review(case)
    routed = svc.reply(sheet["sheet_id"], {"mount": "hanger"})
    assert routed["status"] == "routed"
    result = routed["result"]
    assert result["decision"] == "issue-ticket"
    assert value_at(result, "handoff.reference") == "Q16-H"
    assert value_at(result, "handoff.counter") == "north-repairs"
    assert routed["answer"] == {"mount": "hanger"}


def test_same_mount_spare_parts_still_need_counter_review(case):
    case["catalog"].append(
        {
            "reference": "Q16-H2",
            "code": "016",
            "family": "Junghans",
            "axis_um": 3500,
            "mount": "hanger",
        }
    )
    sheet = svc.open_review(case)
    routed = svc.reply(sheet["sheet_id"], {"mount": "hanger"})
    assert routed["status"] == "counter-review"
    assert routed["result"]["decision"] == "counter-review"
    assert routed["result"]["reason"] == "ambiguous-pickup"
    assert routed["result"]["handoff"]["reference"] is None
    assert set(routed["result"]["handoff"]["shortlist"]) == {"Q16-H", "Q16-H2"}


def test_denied_mount_is_kept_outside_the_part_scope(case):
    case["note"] = "JUN #016 axis 3.5mm not screw"
    sheet = svc.open_review(case)
    assert value_at(sheet, "facts.negated_mounts") == ["screw"]
    assert "screw" in sheet["scope"]["excluded_mounts"]
    # 答复一个客户已否认的安装方式必须被拒收
    with pytest.raises(StageInputError) as problem:
        svc.reply(sheet["sheet_id"], {"mount": "screw"})
    assert problem.value.code == "ANSWER_DENIED"
    # 正常答复后，screw 备件不在任何候选或短名单里
    routed = svc.reply(sheet["sheet_id"], {"mount": "hanger"})
    assert "Q16-S" not in routed["result"]["handoff"]["shortlist"]
    assert routed["result"]["handoff"]["reference"] == "Q16-H"


def test_only_one_answer_field_is_accepted():
    with pytest.raises(StageInputError) as empty:
        decode_answer({})
    assert empty.value.code == "INVALID_ANSWER"
    with pytest.raises(StageInputError) as extra:
        decode_answer({"mount": "hanger", "other": "x"})
    assert extra.value.code == "INVALID_ANSWER"
    with pytest.raises(StageInputError) as bad:
        decode_answer({"mount": "glue"})
    assert bad.value.code == "INVALID_ANSWER"
    assert decode_answer({"mount": MOUNT_TERMS[0]}).mount == MOUNT_TERMS[0]


def test_missing_model_or_brand_routes_directly_to_counter(case):
    case["note"] = "axis 3.5mm"
    sheet = svc.open_review(case)
    assert sheet["status"] == "counter-review"
    assert sheet["question"] is None
    assert set(sheet["missing"]) == {"model", "brand"}
    assert sheet["result"]["reason"] == "request-incomplete"
    assert sheet["result"]["handoff"]["reference"] is None


def test_superseded_sheet_rejects_late_answers(case):
    old = svc.open_review(case)
    new = svc.open_review(case)
    assert new["revision"] == 1
    assert new["supersedes"] == old["sheet_id"]
    assert svc.REGISTRY._sheets[old["sheet_id"]]["status"] == "superseded"
    with pytest.raises(StageInputError) as late:
        svc.reply(old["sheet_id"], {"mount": "hanger"})
    assert late.value.code == "SHEET_SUPERSEDED"
    # 迟到答复没有改变当前单的柜台去向
    active = svc.REGISTRY.active_sheet(new["source_sha256"])
    assert active["sheet_id"] == new["sheet_id"]
    assert active["status"] == "awaiting-answer"
    # 当前单仍可正常答复
    routed = svc.reply(new["sheet_id"], {"mount": "hanger"})
    assert routed["result"]["handoff"]["reference"] == "Q16-H"


def test_routed_sheet_does_not_accept_further_answers(case):
    sheet = svc.open_review(case)
    routed = svc.reply(sheet["sheet_id"], {"mount": "hanger"})
    with pytest.raises(StageInputError) as closed:
        svc.reply(routed["sheet_id"], {"mount": "clip"})
    assert closed.value.code == "SHEET_CLOSED"


def test_unknown_sheet_id_is_rejected(case):
    svc.open_review(case)
    with pytest.raises(StageInputError) as missing:
        svc.reply("RV-000000000000", {"mount": "hanger"})
    assert missing.value.code == "SHEET_UNKNOWN"


def test_complete_note_is_routed_without_a_callback(case):
    case["note"] = "JUN #016 axis 3.5mm hanger"
    sheet = svc.open_review(case)
    assert sheet["status"] == "routed"
    assert sheet["question"] is None
    assert sheet["result"]["decision"] == "issue-ticket"
    assert sheet["result"]["handoff"]["reference"] == "Q16-H"


def test_review_schema_exposes_contract():
    schema = inventory()
    assert schema["stage"] == "callback_review"
    assert schema["required"]
    assert "mount" in schema["answer_fields"]


def test_inspect_is_deterministic_and_sealed(case):
    record = svc.inspect(case)
    assert record["stage"] == "callback_review"
    assert record["outputs"] == sorted(record["data"])
    assert len(record["input_sha256"]) == 64
    assert len(record["output_sha256"]) == 64
    again = svc.inspect(deepcopy(case))
    assert again == record
