from copy import deepcopy

import pytest

from compass_codes.callback_review import service as svc
from compass_codes.documents import read_scenario


@pytest.fixture(autouse=True)
def clean_registry(tmp_path, monkeypatch):
    monkeypatch.setenv("REVIEW_STORE_PATH", str(tmp_path / "sheets.json"))
    from compass_codes.callback_review import service as service_module

    fresh = service_module.ReviewRegistry()
    monkeypatch.setattr(svc, "REGISTRY", fresh)
    yield
    fresh.reset()


@pytest.fixture
def incomplete_case():
    document = deepcopy(read_scenario("regular"))
    document["note"] = "JUN #016 axis 3.5mm"
    return document


def test_review_routes_are_published(client):
    spec = client.get("/openapi.json").json()["paths"]
    for path in (
        "/api/callback_review/schema",
        "/api/callback_review/open",
        "/api/callback_review/answer",
    ):
        assert path in spec


def test_open_and_answer_flow_issues_pickup_ticket(client, incomplete_case):
    opened = client.post("/api/callback_review/open", json=incomplete_case)
    assert opened.status_code == 200
    sheet = opened.json()
    assert sheet["status"] == "awaiting-answer"
    answered = client.post(
        "/api/callback_review/answer",
        json={"sheet_id": sheet["sheet_id"], "answer": {"mount": "hanger"}},
    )
    assert answered.status_code == 200
    result = answered.json()["result"]
    assert result["decision"] == "issue-ticket"
    assert result["handoff"]["reference"] == "Q16-H"
    assert result["handoff"]["counter"] == "north-repairs"


def test_late_answer_on_superseded_sheet_is_rejected(client, incomplete_case):
    old = client.post("/api/callback_review/open", json=incomplete_case).json()
    new = client.post("/api/callback_review/open", json=incomplete_case).json()
    rejected = client.post(
        "/api/callback_review/answer",
        json={"sheet_id": old["sheet_id"], "answer": {"mount": "hanger"}},
    )
    assert rejected.status_code == 422
    assert rejected.json()["detail"]["code"] == "SHEET_SUPERSEDED"
    active = svc.REGISTRY.active_sheet(new["source_sha256"])
    assert active["status"] == "awaiting-answer"


def test_unknown_sheet_returns_not_found(client, incomplete_case):
    client.post("/api/callback_review/open", json=incomplete_case)
    response = client.post(
        "/api/callback_review/answer",
        json={"sheet_id": "RV-nope", "answer": {"mount": "hanger"}},
    )
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "SHEET_UNKNOWN"


def test_answer_with_two_fields_is_unprocessable(client, incomplete_case):
    sheet = client.post("/api/callback_review/open", json=incomplete_case).json()
    response = client.post(
        "/api/callback_review/answer",
        json={
            "sheet_id": sheet["sheet_id"],
            "answer": {"mount": "hanger", "extra": 1},
        },
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_ANSWER"


def test_denied_mount_answer_is_rejected(client, incomplete_case):
    incomplete_case["note"] = "JUN #016 axis 3.5mm not screw"
    sheet = client.post("/api/callback_review/open", json=incomplete_case).json()
    response = client.post(
        "/api/callback_review/answer",
        json={"sheet_id": sheet["sheet_id"], "answer": {"mount": "screw"}},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "ANSWER_DENIED"
