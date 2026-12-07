"""Unit tests for compatibility.py (no Home Assistant, no device needed).

Run: python3 -m pytest test/test_compatibility.py

The module is loaded by file path because importing the package would
import Home Assistant via custom_components/marstek_local_api/__init__.py.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_PATH = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "marstek_local_api"
    / "compatibility.py"
)
_spec = importlib.util.spec_from_file_location("marstek_compatibility", _PATH)
compat = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(compat)

CompatibilityMatrix = compat.CompatibilityMatrix


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        ("VenusE", "2.0"),
        ("VenusD", "2.0"),
        ("VenusE 3.0", "3.0"),
        ("VenusE 2.0", "2.0"),
        ("", "2.0"),
        (None, "2.0"),
    ],
)
def test_parse_hardware_version(model, expected):
    assert compat.parse_hardware_version(model) == expected


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        ("VenusE 3.0", "VenusE"),
        ("VenusE", "VenusE"),
        ("VenusD", "VenusD"),
        ("", ""),
        (None, ""),
    ],
)
def test_get_base_model(model, expected):
    assert compat.get_base_model(model) == expected


def test_none_value_returns_none():
    assert CompatibilityMatrix("VenusE", 154).scale_value(None, "bat_temp") is None


def test_unknown_field_returns_raw():
    assert CompatibilityMatrix("VenusE", 154).scale_value(123, "no_such_field") == 123


# (model, firmware, field, raw, expected). Expected values are computed by
# hand from the documented units, not read back from the matrix.
SCALING_CASES = [
    # HW2: FW below 154 uses the older divisors
    ("VenusE", 153, "bat_capacity", 56.0, 560.0),  # /0.1 (deca-Wh; verified on device)
    ("VenusE", 153, "bat_power", 1000, 100.0),  # /10
    ("VenusE", 153, "total_grid_input_energy", 1000, 10000.0),  # /0.1
    ("VenusE", 153, "bat_temp", 25, 25.0),  # /1
    # HW2: FW 154 boundary and above
    ("VenusE", 154, "bat_capacity", 5120, 5120.0),  # /1
    ("VenusE", 154, "bat_power", 1000, 1000.0),  # /1
    ("VenusE", 154, "total_grid_input_energy", 1000, 100000.0),  # /0.01
    ("VenusE", 200, "total_load_energy", 1000, 100000.0),  # /0.01
    # Same divisor on both HW versions, all firmware
    ("VenusE", 154, "bat_voltage", 5120, 51.2),  # /100
    ("VenusE 3.0", 139, "bat_current", 250, 2.5),  # /100
    # HW3: bat_temp / bat_capacity change at FW 139
    ("VenusE 3.0", 138, "bat_temp", 25, 25.0),  # /1
    ("VenusE 3.0", 139, "bat_temp", 250, 25.0),  # /10
    ("VenusE 3.0", 147, "bat_temp", 250, 25.0),  # /10
    ("VenusE 3.0", 138, "bat_capacity", 5120, 5120.0),  # /1
    ("VenusE 3.0", 139, "bat_capacity", 512, 5120.0),  # /0.1
    ("VenusE 3.0", 147, "bat_capacity", 512, 5120.0),  # /0.1
    # HW3 FW 148+: real units. Raw values read from a VenusE 3.0 FW 148.
    ("VenusE 3.0", 148, "bat_temp", 19.0, 19.0),  # /1
    ("VenusE 3.0", 148, "bat_capacity", 430.0, 430.0),  # /1
    ("VenusE 3.0", 200, "bat_temp", 19.0, 19.0),  # /1
    # HW3: other fields stay raw
    ("VenusE 3.0", 139, "bat_power", 1000, 1000.0),
    ("VenusE 3.0", 139, "total_grid_input_energy", 1000, 1000.0),
]


@pytest.mark.parametrize(
    ("model", "firmware", "field", "raw", "expected"),
    SCALING_CASES,
    ids=[f"{c[0]}-fw{c[1]}-{c[2]}" for c in SCALING_CASES],
)
def test_scale_value(model, firmware, field, raw, expected):
    result = CompatibilityMatrix(model, firmware).scale_value(raw, field)
    assert result == pytest.approx(expected)


def test_firmware_older_than_any_entry_returns_raw():
    # All matrix entries start at FW 0, so only a negative FW can fall below.
    assert CompatibilityMatrix("VenusE", -1).scale_value(42, "bat_temp") == 42


def test_unknown_hardware_version_returns_raw():
    assert CompatibilityMatrix("VenusE 9.9", 500).scale_value(42, "bat_temp") == 42


def test_get_info():
    info = CompatibilityMatrix("VenusE 3.0", 139).get_info()
    assert info == {
        "device_model": "VenusE 3.0",
        "base_model": "VenusE",
        "hardware_version": "3.0",
        "firmware_version": 139,
    }
