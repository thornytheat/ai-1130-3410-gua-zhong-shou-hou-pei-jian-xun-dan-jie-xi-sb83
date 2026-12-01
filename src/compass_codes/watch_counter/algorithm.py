from .contracts import WatchCounter


def calculate(request: WatchCounter) -> dict:
    candidates = request.candidates
    movement_ready = request.movement_ready
    counter = request.counter
    ordered = sorted(candidates, key=lambda c: (c["error_um"], c["reference"]))
    first = ordered[0] if ordered else None
    unique = first is not None and (
        len(ordered) == 1 or first["error_um"] < ordered[1]["error_um"]
    )
    valid = movement_ready and unique
    reason = (
        "ready"
        if valid
        else "missing-references"
        if not first
        else "ambiguous-pickup"
        if movement_ready
        else "request-incomplete"
    )
    return {
        "decision": "issue-ticket" if valid else "counter-review",
        "reason": reason,
        "handoff": {
            "counter": counter,
            "reference": first["reference"] if valid else None,
            "shortlist": [r["reference"] for r in ordered],
        },
    }


def make_watch_counter_receipt(request: WatchCounter, output: dict) -> dict:
    if not (
        (output["decision"] == "issue-ticket")
        == (output["handoff"]["reference"] is not None)
    ):
        raise ValueError("watch_counter 结果无法与业务输入对账")
    return {
        "nearby": len(request.candidates),
        "pickup_counter": output["handoff"]["counter"],
        "is_issueable": request.movement_ready,
        "transfer_to_senior": output["decision"] == "counter-review",
        "nearest_reference_list": output["handoff"]["shortlist"],
        "fit_error_spread": max(r["error_um"] for r in request.candidates)
        - min(r["error_um"] for r in request.candidates)
        if request.candidates
        else None,
        "approved_counter_reference": output["handoff"]["reference"],
    }
