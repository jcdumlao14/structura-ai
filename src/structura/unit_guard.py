"""Deterministic engineering unit conversion and dimensional validation."""

from __future__ import annotations

from dataclasses import dataclass
import math
from numbers import Real


@dataclass(frozen=True)
class UnitDefinition:
    """Conversion definition relative to a dimension's canonical unit."""

    dimension: str
    factor: float
    offset: float = 0.0


UNITS: dict[str, UnitDefinition] = {}
ALIASES: dict[str, str] = {}


def _register(
    symbol: str,
    dimension: str,
    factor: float,
    aliases: tuple[str, ...] = (),
    offset: float = 0.0,
) -> None:
    UNITS[symbol] = UnitDefinition(dimension, factor, offset)
    ALIASES[symbol] = symbol
    for alias in aliases:
        ALIASES[alias] = symbol


# Length: canonical unit = metre.
_register("m", "length", 1.0, ("meter", "meters", "metre", "metres"))
_register("mm", "length", 0.001, ("millimeter", "millimeters", "millimetre"))
_register("cm", "length", 0.01, ("centimeter", "centimeters", "centimetre"))
_register("km", "length", 1000.0, ("kilometer", "kilometers", "kilometre"))
_register("ft", "length", 0.3048, ("foot", "feet"))
_register("in", "length", 0.0254, ("inch", "inches"))

# Area: canonical unit = square metre.
_register("m2", "area", 1.0, ("m^2", "m²", "sqm"))
_register("mm2", "area", 1e-6, ("mm^2", "mm²"))
_register("cm2", "area", 1e-4, ("cm^2", "cm²"))
_register("ft2", "area", 0.09290304, ("ft^2", "ft²", "sqft"))

# Volume: canonical unit = cubic metre.
_register("m3", "volume", 1.0, ("m^3", "m³"))
_register("L", "volume", 0.001, ("liter", "liters", "litre", "litres"))
_register("mL", "volume", 1e-6, ("ml", "milliliter", "millilitre"))
_register("ft3", "volume", 0.028316846592, ("ft^3", "ft³"))

# Mass: canonical unit = kilogram.
_register("kg", "mass", 1.0, ("kilogram", "kilograms"))
_register("g", "mass", 0.001, ("gram", "grams"))
_register("tonne", "mass", 1000.0, ("metric ton", "metric tonne", "t"))
_register("lb", "mass", 0.45359237, ("lbs", "pound", "pounds"))

# Force: canonical unit = newton.
_register("N", "force", 1.0, ("newton", "newtons"))
_register("kN", "force", 1000.0, ("kilonewton", "kilonewtons"))
_register("MN", "force", 1e6, ("meganewton", "meganewtons"))
_register("lbf", "force", 4.4482216152605, ("pound-force",))

# Pressure/stress: canonical unit = pascal.
_register("Pa", "pressure", 1.0, ("pascal", "pascals"))
_register("kPa", "pressure", 1000.0)
_register("MPa", "pressure", 1e6)
_register("GPa", "pressure", 1e9)
_register("psi", "pressure", 6894.757293168)
_register("ksi", "pressure", 6894757.293168)

# Time: canonical unit = second.
_register("s", "time", 1.0, ("sec", "second", "seconds"))
_register("min", "time", 60.0, ("minute", "minutes"))
_register("h", "time", 3600.0, ("hr", "hour", "hours"))

# Energy: canonical unit = joule.
_register("J", "energy", 1.0, ("joule", "joules"))
_register("kJ", "energy", 1000.0)
_register("MJ", "energy", 1e6)
_register("kWh", "energy", 3.6e6)

# Power: canonical unit = watt.
_register("W", "power", 1.0, ("watt", "watts"))
_register("kW", "power", 1000.0)
_register("MW", "power", 1e6)

# Temperature: canonical unit = kelvin.
_register("K", "temperature", 1.0, ("kelvin", "kelvins"))
_register("degC", "temperature", 1.0, ("°C", "Celsius"), 273.15)
_register("degF", "temperature", 5.0 / 9.0, ("°F", "Fahrenheit"), 459.67 * 5.0 / 9.0)

# Angle: canonical unit = radian.
_register("rad", "angle", 1.0, ("radian", "radians"))
_register("deg", "angle", math.pi / 180.0, ("degree", "degrees", "°"))


class UnitGuard:
    """Validates engineering dimensions and converts supported units."""

    @staticmethod
    def normalize_unit(unit: str) -> str:
        """Return the canonical symbol for a supported unit."""
        if not isinstance(unit, str) or not unit.strip():
            raise ValueError("Unit must be non-empty text.")

        key = unit.strip()
        try:
            return ALIASES[key]
        except KeyError:
            raise ValueError(f"Unsupported unit: {unit!r}") from None

    @classmethod
    def dimension(cls, unit: str) -> str:
        """Return the physical dimension associated with a unit."""
        symbol = cls.normalize_unit(unit)
        return UNITS[symbol].dimension

    @classmethod
    def compatible(cls, unit_a: str, unit_b: str) -> bool:
        """Return whether two units represent the same dimension."""
        return cls.dimension(unit_a) == cls.dimension(unit_b)

    @classmethod
    def convert(cls, value: Real, source_unit: str, target_unit: str) -> float:
        """Convert a finite numeric value between compatible units."""
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError("Value must be a real number, not a boolean.")

        numeric_value = float(value)
        if not math.isfinite(numeric_value):
            raise ValueError("Value must be finite.")

        source_symbol = cls.normalize_unit(source_unit)
        target_symbol = cls.normalize_unit(target_unit)
        source = UNITS[source_symbol]
        target = UNITS[target_symbol]

        if source.dimension != target.dimension:
            raise ValueError(
                f"Incompatible dimensions: {source_unit!r} "
                f"({source.dimension}) and {target_unit!r} "
                f"({target.dimension})."
            )

        canonical_value = numeric_value * source.factor + source.offset
        result = (canonical_value - target.offset) / target.factor

        if not math.isfinite(result):
            raise ValueError("Conversion produced a non-finite result.")

        return result

    @classmethod
    def validate_quantity(
        cls,
        value: Real,
        unit: str,
        expected_dimension: str | None = None,
    ) -> None:
        """Validate a finite quantity and optionally its expected dimension."""
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError("Quantity value must be a real number.")

        if not math.isfinite(float(value)):
            raise ValueError("Quantity value must be finite.")

        actual_dimension = cls.dimension(unit)

        if expected_dimension is not None:
            if actual_dimension != expected_dimension:
                raise ValueError(
                    f"Expected dimension {expected_dimension!r}, "
                    f"but {unit!r} has dimension {actual_dimension!r}."
                )
