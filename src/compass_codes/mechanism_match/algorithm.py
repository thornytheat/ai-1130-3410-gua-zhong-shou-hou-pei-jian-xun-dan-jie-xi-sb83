from .contracts import MechanismMatch


def within_tolerance(item_axis_um, axis_um, tolerance_um, exact_axis_um=None):
    """按精确轴径判定容差；没有精确值时回退到量化整数轴径。

    量化采用 ROUND_CEILING，整数误差可能因舍入缩小。只要精确长度越界，
    就不能凭舍入后的整数误差签发取件单。
    """
    if exact_axis_um is not None:
        return abs(item_axis_um - exact_axis_um) <= tolerance_um
    return abs(item_axis_um - axis_um) <= tolerance_um


def calculate(request: MechanismMatch) -> dict:
    axis_um = request.axis_um
    exact_axis_um = request.exact_axis_um
    model_tags = request.model_tags
    mounts = request.mounts
    denied = set(
        request.negated_mounts
        if isinstance(request.negated_mounts, list)
        else request.negated_mounts.keys()
    )
    brand_state = request.brand_state
    families = request.families
    catalog = request.catalog
    tolerance_um = request.tolerance_um
    ready = (
        axis_um is not None
        and len(model_tags) == len(mounts) == 1
        and brand_state == "unique"
        and len(families) == 1
    )
    candidates, mismatch = [], []
    for item in catalog:
        # 留言里明确否认的安装方式，在任何情形下都不得进入备件范围。
        if item["mount"] in denied:
            reason = "denied-mount"
        elif not ready:
            reason = "need-customer-details"
        elif (item["code"], item["family"], item["mount"]) != (
            model_tags[0],
            families[0],
            mounts[0],
        ):
            reason = "incompatible-movement"
        elif not within_tolerance(
            item["axis_um"], axis_um, tolerance_um, exact_axis_um
        ):
            reason = "shaft-tolerance"
        else:
            candidates.append(
                {
                    "reference": item["reference"],
                    "error_um": abs(item["axis_um"] - axis_um),
                }
            )
            continue
        mismatch.append({"reference": item["reference"], "reason": reason})
    return {
        "movement_ready": ready,
        "candidates": sorted(candidates, key=lambda r: (r["error_um"], r["reference"])),
        "mismatch": mismatch,
    }


def make_mechanism_match_receipt(request: MechanismMatch, output: dict) -> dict:
    if not (
        (len(output["candidates"]) + len(output["mismatch"])) == len(request.catalog)
    ):
        raise ValueError("mechanism_match 结果无法与业务输入对账")
    return {
        "compatible": len(output["candidates"]),
        "max_spindle_tolerance": request.tolerance_um,
        "validated_mounts": request.mounts,
        "unqualified_model_parts": [
            r["reference"]
            for r in output["mismatch"]
            if r["reason"] == "incompatible-movement"
        ],
        "shafts_outside_tolerance": [
            r["reference"]
            for r in output["mismatch"]
            if r["reason"] == "shaft-tolerance"
        ],
        "denied_mount_parts": [
            r["reference"]
            for r in output["mismatch"]
            if r["reason"] == "denied-mount"
        ],
        "closest_shaft_error": min(
            (r["error_um"] for r in output["candidates"]), default=None
        ),
        "tie_at_best_distance": sum(
            row["error_um"] == output["candidates"][0]["error_um"]
            for row in output["candidates"]
        )
        if output["candidates"]
        else 0,
    }
