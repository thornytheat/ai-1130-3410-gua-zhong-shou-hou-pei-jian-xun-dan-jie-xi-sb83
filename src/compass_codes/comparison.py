from .workflow import run


def compare(original: dict, amendment: dict) -> dict:
    baseline, revised = run(original), run(amendment)
    entries = []
    for prior, update in zip(baseline["stages"], revised["stages"], strict=True):
        if prior["output_sha256"] != update["output_sha256"]:
            entries.append(
                {
                    "stage": prior["stage"],
                    "before": prior["data"],
                    "after": update["data"],
                }
            )
    before, after = baseline["result"], revised["result"]
    return dict(
        before=before,
        after=after,
        changes=entries,
        first_changed_stage=entries[0]["stage"] if entries else None,
        decisions_differ=before["decision"] != after["decision"],
        action=business_action(before, after),
    )


def business_action(before, after):
    old, new = before["handoff"], after["handoff"]
    retire = old["reference"] and (old["reference"], old["counter"]) != (
        new["reference"],
        new["counter"],
    )
    shortlist = new["shortlist"] if new["reference"] is None else []
    return {
        "routing": "repair-counter-review"
        if new["reference"] is None
        else "pickup-counter",
        "retire_ticket": {"part": old["reference"], "counter": old["counter"]}
        if retire
        else None,
        "allocate_part": new["reference"],
        "pickup_counter": new["counter"],
        "verify_parts": shortlist,
    }
