from .contracts import ReviewAnswer, ReviewOpening, StageInputError
from ..mechanism_match.algorithm import within_tolerance
from ..receipt import digest
from ..movement_mentions.service import execute as extract_mentions
from ..spindle_measure.service import execute as measure_spindle
from ..brand_dictionary.service import execute as resolve_brand
from ..mechanism_match.service import execute as match_mechanism


def _gather_facts(values: dict) -> dict:
    """复用前四个阶段的既有契约，从留言与目录提取全部已知线索。"""
    mentions = extract_mentions(values)
    spindle = measure_spindle(values)
    brand = resolve_brand(
        {"words": mentions["words"], "aliases": values["aliases"]}
    )
    return {
        "model_tags": mentions["model_tags"],
        "mounts": mentions["mounts"],
        "negated_mounts": sorted(mentions["negated_mounts"]),
        "axis_um": spindle["axis_um"],
        "exact_axis_um": spindle["exact_axis_um"],
        "axis_state": spindle["axis_state"],
        "brand_state": brand["brand_state"],
        "families": brand["families"],
    }


def _scope_catalog(facts: dict, values: dict, mount: str | None) -> list[dict]:
    """按已确认线索与客户否认项缩小目录，否认安装方式的备件一律剔除。"""
    denied = set(facts["negated_mounts"])
    scoped = []
    for item in values["catalog"]:
        if item["mount"] in denied:
            continue
        if facts["model_tags"] and item["code"] not in facts["model_tags"]:
            continue
        if facts["families"] and item["family"] not in facts["families"]:
            continue
        if mount is not None and item["mount"] != mount:
            continue
        scoped.append(item)
    return scoped


def _eligible(facts: dict, item: dict, tolerance_um: int) -> bool:
    if facts["axis_um"] is None:
        return False
    return within_tolerance(
        item["axis_um"],
        facts["axis_um"],
        tolerance_um,
        facts["exact_axis_um"],
    )


def _route(facts: dict, values: dict, mount: str | None) -> dict:
    """对缩小后的范围执行与 watch_counter 一致的唯一最近裁决。"""
    scoped = _scope_catalog(facts, values, mount)
    tolerance_um = values["tolerance_um"]
    ranked = sorted(
        (
            {
                "reference": item["reference"],
                "error_um": abs(item["axis_um"] - facts["axis_um"]),
            }
            for item in scoped
            if _eligible(facts, item, tolerance_um)
        ),
        key=lambda row: (row["error_um"], row["reference"]),
    )
    first = ranked[0] if ranked else None
    unique = first is not None and (
        len(ranked) == 1 or first["error_um"] < ranked[1]["error_um"]
    )
    if unique:
        decision, reason = "issue-ticket", "ready"
        reference, shortlist = first["reference"], []
    elif first is not None:
        decision, reason = "counter-review", "ambiguous-pickup"
        reference, shortlist = None, [row["reference"] for row in ranked]
    else:
        decision, reason = "counter-review", "missing-references"
        reference, shortlist = None, [
            item["reference"] for item in scoped
        ]
    return {
        "decision": decision,
        "reason": reason,
        "handoff": {
            "counter": values["counter"],
            "reference": reference,
            "shortlist": shortlist,
        },
    }


def open_sheet(values: dict) -> dict:
    ReviewOpening.model_validate(values)
    facts = _gather_facts(values)
    missing = []
    if len(facts["model_tags"]) != 1:
        missing.append("model")
    if facts["axis_um"] is None:
        missing.append("axis")
    if facts["brand_state"] != "unique":
        missing.append("brand")

    sheet_id = "RV-" + digest(values)[:12]
    base = {
        "sheet_id": sheet_id,
        "source_sha256": digest(values),
        "facts": facts,
        "scope": {
            "catalog_size": len(values["catalog"]),
            "excluded_mounts": facts["negated_mounts"],
        },
        "answer": None,
        "revision": 0,
        "supersedes": None,
    }

    # 型号、轴径、品牌缺一不可；安装方式是唯一可由一次回访补齐的线索。
    if missing:
        return base | {
            "status": "counter-review",
            "question": None,
            "missing": missing,
            "result": {
                "decision": "counter-review",
                "reason": "request-incomplete",
                "handoff": {
                    "counter": values["counter"],
                    "reference": None,
                    "shortlist": [],
                },
            },
        }

    if len(facts["mounts"]) != 1:
        return base | {
            "status": "awaiting-answer",
            "question": "mount",
            "missing": ["mount"],
            "result": None,
        }

    # 留言本身已给齐线索：直接走完整裁决，无需回访。
    full = match_mechanism(
        {
            "axis_um": facts["axis_um"],
            "model_tags": facts["model_tags"],
            "mounts": facts["mounts"],
            "brand_state": facts["brand_state"],
            "families": facts["families"],
            "catalog": values["catalog"],
            "tolerance_um": values["tolerance_um"],
            "exact_axis_um": facts["exact_axis_um"],
            "negated_mounts": facts["negated_mounts"],
        }
    )
    return base | {
        "status": "routed",
        "question": None,
        "missing": [],
        "result": _decide_counter(full, values["counter"]),
    }


def _decide_counter(match_result: dict, counter: str) -> dict:
    candidates = match_result["candidates"]
    ready = match_result["movement_ready"]
    first = candidates[0] if candidates else None
    unique = first is not None and (
        len(candidates) == 1 or first["error_um"] < candidates[1]["error_um"]
    )
    valid = ready and unique
    reason = (
        "ready"
        if valid
        else "missing-references"
        if not first
        else "ambiguous-pickup"
        if ready
        else "request-incomplete"
    )
    return {
        "decision": "issue-ticket" if valid else "counter-review",
        "reason": reason,
        "handoff": {
            "counter": counter,
            "reference": first["reference"] if valid else None,
            "shortlist": [r["reference"] for r in candidates],
        },
    }


def apply_answer(sheet: dict, values: dict, answer: ReviewAnswer) -> dict:
    if sheet["status"] != "awaiting-answer":
        raise StageInputError(
            [{"field": "sheet", "kind": "sheet_not_awaiting"}],
            "SHEET_CLOSED",
        )
    mount = answer.mount
    if mount in set(sheet["facts"]["negated_mounts"]):
        # 客户留言中已否认的安装方式，回访答复不得把它重新带回备件范围。
        raise StageInputError(
            [{"field": "mount", "kind": "denied_mount"}],
            "ANSWER_DENIED",
        )
    facts = dict(sheet["facts"])
    facts["mounts"] = [mount]
    result = _route(facts, values, mount)
    routed = dict(sheet)
    routed["facts"] = facts
    routed["answer"] = {"mount": mount}
    routed["status"] = "routed" if result["decision"] == "issue-ticket" else "counter-review"
    routed["result"] = result
    return routed
