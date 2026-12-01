from compass_codes.spindle_measure.service import execute
from conftest import value_at


def test_fractional_micron_keeps_exact_length_and_rounding_gain():
    data = execute({"note": "axis 3.5445mm"})
    # CEILING 量化为整数微米，精确长度与舍入余量同时留档
    assert value_at(data, "axis_um") == 3545
    assert value_at(data, "exact_axis_um") == 3544.5
    assert value_at(data, "rounding_gain_um") == 0.5
    assert value_at(data, "axis_state") == "measured"


def test_exact_integer_length_has_zero_rounding_gain():
    data = execute({"note": "axis 3.5mm"})
    assert value_at(data, "axis_um") == 3500
    assert value_at(data, "exact_axis_um") == 3500.0
    assert value_at(data, "rounding_gain_um") == 0.0


def test_missing_measurement_leaves_exact_fields_empty():
    data = execute({"note": "case 5cm"})
    assert value_at(data, "exact_axis_um") is None
    assert value_at(data, "rounding_gain_um") is None


def test_agreeing_units_share_one_exact_value():
    data = execute({"note": "axis 3.5mm axis 0.35cm"})
    assert value_at(data, "axis_um") == 3500
    assert value_at(data, "exact_axis_um") == 3500.0
