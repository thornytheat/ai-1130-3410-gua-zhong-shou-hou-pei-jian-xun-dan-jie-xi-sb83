from .contracts import SpindleMeasure
from decimal import Decimal, ROUND_CEILING
import re


def calculate(request: SpindleMeasure) -> dict:
    note = request.note
    size_values = set()
    rejected_at = []
    for match in re.finditer(r"\baxis\s+([0-9]+(?:\.[0-9]+)?)\s*(mm|cm)\b", note, re.I):
        decimal, unit = match.groups()
        micro = int(
            (
                Decimal(decimal) * (1000 if unit.lower() == "mm" else 10000)
            ).to_integral_value(rounding=ROUND_CEILING)
        )
        if micro > 0:
            size_values.add(micro)
        else:
            rejected_at.append(match.start(1))
    sizes = sorted(size_values)
    state = "missing" if not sizes else "measured" if len(sizes) == 1 else "ambiguous"
    return {
        "axis_um": sizes[0] if len(sizes) == 1 else None,
        "axis_state": state,
        "diameters": sizes,
        "nonpositive_measurements": rejected_at,
    }


def make_spindle_measure_receipt(request: SpindleMeasure, output: dict) -> dict:
    if not ((output["axis_um"] is not None) == (output["axis_state"] == "measured")):
        raise ValueError("spindle_measure 结果无法与业务输入对账")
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
    }
