from .contracts import SpindleMeasure
from decimal import Decimal, ROUND_CEILING
import re


def calculate(request: SpindleMeasure) -> dict:
    note = request.note
    size_values = set()
    exact_values = {}
    rejected_at = []
    for match in re.finditer(r"\baxis\s+([0-9]+(?:\.[0-9]+)?)\s*(mm|cm)\b", note, re.I):
        decimal_text, unit = match.groups()
        scale = Decimal(1000 if unit.lower() == "mm" else 10000)
        exact = Decimal(decimal_text) * scale
        micro = int(exact.to_integral_value(rounding=ROUND_CEILING))
        if micro > 0:
            size_values.add(micro)
            # 精确物理长度与量化结果同时留档，舍入只能向上（CEILING）。
            exact_values.setdefault(micro, float(exact))
        else:
            rejected_at.append(match.start(1))
    sizes = sorted(size_values)
    state = "missing" if not sizes else "measured" if len(sizes) == 1 else "ambiguous"
    axis_um = sizes[0] if len(sizes) == 1 else None
    exact_axis_um = exact_values[axis_um] if axis_um is not None else None
    rounding_gain_um = (
        axis_um - exact_axis_um if axis_um is not None else None
    )
    return {
        "axis_um": axis_um,
        "axis_state": state,
        "diameters": sizes,
        "exact_axis_um": exact_axis_um,
        "rounding_gain_um": rounding_gain_um,
        "nonpositive_measurements": rejected_at,
    }


def make_spindle_measure_receipt(request: SpindleMeasure, output: dict) -> dict:
    if not ((output["axis_um"] is not None) == (output["axis_state"] == "measured")):
        raise ValueError("spindle_measure 结果无法与业务输入对账")
    if not (
        output["exact_axis_um"] is None
        or 0 <= output["axis_um"] - output["exact_axis_um"] < 1
    ):
        raise ValueError("spindle_measure 舍入余量无法与量化结果对账")
    return {
        "candidate_sizes": output["diameters"],
        "spindle_fit_options": output["diameters"],
        "no_measured_pin": output["axis_state"] == "missing",
        "opposed_measurements": output["axis_state"] == "ambiguous",
        "narrowest_spindle_microns": min(output["diameters"], default=None),
        "widest_spindle_microns": max(output["diameters"], default=None),
        "measured_diameter_spread": max(output["diameters"]) - min(output["diameters"])
        if output["diameters"]
        else None,
        "exact_diameter_um": output["exact_axis_um"],
        "ceiling_rounding_gain_um": output["rounding_gain_um"],
    }
