"""Tests for deterministic engineering unit validation."""

import math
import unittest

from harness import EvidenceLedger
from structura.unit_guard import UnitGuard


class UnitGuardTests(unittest.TestCase):

    def test_length_conversion(self):
        self.assertAlmostEqual(UnitGuard.convert(1, "m", "mm"), 1000)

    def test_force_conversion(self):
        self.assertAlmostEqual(UnitGuard.convert(1, "kN", "N"), 1000)

    def test_pressure_conversion(self):
        self.assertAlmostEqual(UnitGuard.convert(1, "MPa", "kPa"), 1000)

    def test_area_conversion(self):
        self.assertAlmostEqual(UnitGuard.convert(1, "m2", "mm2"), 1_000_000)

    def test_volume_conversion(self):
        self.assertAlmostEqual(UnitGuard.convert(1, "m3", "L"), 1000)

    def test_mass_conversion(self):
        self.assertAlmostEqual(UnitGuard.convert(1, "tonne", "kg"), 1000)

    def test_temperature_celsius_to_fahrenheit(self):
        self.assertAlmostEqual(UnitGuard.convert(0, "degC", "degF"), 32)

    def test_temperature_fahrenheit_to_celsius(self):
        self.assertAlmostEqual(UnitGuard.convert(212, "degF", "degC"), 100)

    def test_temperature_kelvin_to_celsius(self):
        self.assertAlmostEqual(UnitGuard.convert(273.15, "K", "degC"), 0)

    def test_angle_conversion(self):
        self.assertAlmostEqual(UnitGuard.convert(180, "deg", "rad"), math.pi)

    def test_unit_alias_normalization(self):
        self.assertEqual(UnitGuard.normalize_unit("meters"), "m")
        self.assertEqual(UnitGuard.normalize_unit("°C"), "degC")

    def test_compatible_dimensions(self):
        self.assertTrue(UnitGuard.compatible("m", "mm"))
        self.assertTrue(UnitGuard.compatible("MPa", "psi"))
        self.assertFalse(UnitGuard.compatible("m", "kN"))

    def test_incompatible_conversion_rejected(self):
        with self.assertRaises(ValueError):
            UnitGuard.convert(1, "m", "kN")

    def test_unknown_unit_rejected(self):
        with self.assertRaises(ValueError):
            UnitGuard.convert(1, "unknown-unit", "m")

    def test_boolean_value_rejected(self):
        with self.assertRaises(TypeError):
            UnitGuard.convert(True, "m", "mm")

    def test_non_finite_value_rejected(self):
        with self.assertRaises(ValueError):
            UnitGuard.convert(float("nan"), "m", "mm")

    def test_expected_dimension_validation(self):
        UnitGuard.validate_quantity(12, "kN", expected_dimension="force")
        with self.assertRaises(ValueError):
            UnitGuard.validate_quantity(12, "m", expected_dimension="force")

    def test_invalid_quantity_rejected(self):
        with self.assertRaises(ValueError):
            UnitGuard.validate_quantity(float("inf"), "m")


if __name__ == "__main__":
    unittest.main()
