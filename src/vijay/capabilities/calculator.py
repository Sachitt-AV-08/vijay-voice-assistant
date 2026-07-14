"""Calculator capability — math evaluation, unit conversion."""

import re

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry

_UNITS = {
    "length": {
        "m": 1, "meter": 1, "meters": 1, "km": 1000, "cm": 0.01,
        "inch": 0.0254, "inches": 0.0254, "in": 0.0254,
        "ft": 0.3048, "foot": 0.3048, "feet": 0.3048,
        "yard": 0.9144, "yards": 0.9144, "mile": 1609.34, "miles": 1609.34,
    },
    "mass": {
        "kg": 1, "g": 0.001, "mg": 1e-6, "lb": 0.453592, "lbs": 0.453592,
        "oz": 0.0283495, "pound": 0.453592, "pounds": 0.453592,
    },
    "volume": {
        "l": 1, "liter": 1, "liters": 1, "ml": 0.001, "gal": 3.78541,
    },
}

_TEMP_PATTERN = re.compile(r"(-?\d+\.?\d*)\s*(°?\s*(c|f|celsius|fahrenheit))\s+(?:to|in|as)\s+(°?\s*(c|f|celsius|fahrenheit))", re.I)
_MATH_PATTERN = re.compile(r"(calculate|what is|what's|compute|solve|math|evaluate)\s+(.+)$", re.I)
_CONVERT_PATTERN = re.compile(r"(convert|change)\s+(-?\d+\.?\d*)\s*(\w+)\s+(?:to|in|as)\s+(\w+)", re.I)
_PERCENT_PATTERN = re.compile(r"(\d+\.?\d*)\s*percent\s+of\s+(\d+\.?\d*)", re.I)

_NUM_WORDS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
    "eleven": "11", "twelve": "12", "thirteen": "13", "fourteen": "14", "fifteen": "15",
    "sixteen": "16", "seventeen": "17", "eighteen": "18", "nineteen": "19", "twenty": "20",
    "thirty": "30", "forty": "40", "fifty": "50", "sixty": "60", "seventy": "70",
    "eighty": "80", "ninety": "90", "hundred": "100", "thousand": "1000",
}


@ToolRegistry.register("calculator")
class CalculatorTool(BaseTool):
    tool_id = "calculator"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="calculator",
            description="Perform math calculations, unit conversion",
            priority=65,
            timeout_seconds=5,
            metadata={"keywords": ["calculate", "calculator", "what is ", "convert",
                                    "math", "solve", "compute", "plus", "minus", "times", "divided"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "")
        t = text.strip()
        result = _try_temp_convert(t)
        if result:
            return ToolResult(success=True, output=result)
        result = _try_unit_convert(t)
        if result:
            return ToolResult(success=True, output=result)
        result = _try_math(t)
        if result:
            return ToolResult(success=True, output=result)
        return ToolResult(success=False, output="Could not parse calculation.")


def _try_temp_convert(t: str) -> str:
    m = _TEMP_PATTERN.search(t)
    if not m:
        return ""
    val = float(m.group(1))
    src = m.group(3).lower()[0]
    dst = m.group(5).lower()[0]
    if src == dst:
        return f"{val}°{src.upper()}"
    if src == "c":
        converted = val * 9/5 + 32
        return f"{val}°C = {converted:.1f}°F"
    converted = (val - 32) * 5/9
    return f"{val}°F = {converted:.1f}°C"


def _try_unit_convert(t: str) -> str:
    m = _CONVERT_PATTERN.search(t)
    if not m:
        return ""
    val = float(m.group(2))
    src_unit = m.group(3).lower()
    dst_unit = m.group(4).lower()
    src_factor = dst_factor = None
    for cat, units in _UNITS.items():
        if src_unit in units:
            src_factor = units[src_unit]
        if dst_unit in units:
            dst_factor = units[dst_unit]
    if src_factor and dst_factor:
        result = val * src_factor / dst_factor
        return f"{val} {src_unit} = {result:.4f} {dst_unit}"
    return ""


def _try_math(t: str) -> str:
    m = _PERCENT_PATTERN.search(t)
    if m:
        val = float(m.group(1)) / 100 * float(m.group(2))
        return f"{m.group(1)}% of {m.group(2)} = {val:.2f}".rstrip("0").rstrip(".")
    expr = t
    m = _MATH_PATTERN.search(t)
    if m:
        expr = m.group(2)
    expr = _word_to_numbers(expr)
    expr = _word_to_symbols(expr)
    expr = expr.strip().strip("=?").strip()
    if not expr:
        return ""
    safe = re.sub(r"[^0-9+\-*/().%^ \t]", "", expr)
    if not safe:
        return ""
    try:
        result = eval(safe, {"__builtins__": {}}, {})
        if isinstance(result, (int, float)):
            if result == int(result):
                return f"{expr} = {int(result)}"
            return f"{expr} = {result:.6f}".rstrip("0").rstrip(".")
    except Exception:
        pass
    return ""


def _word_to_numbers(t: str) -> str:
    for word, num in sorted(_NUM_WORDS.items(), key=lambda x: -len(x[0])):
        t = re.sub(rf"\b{word}\b", num, t, flags=re.I)
    return t


def _word_to_symbols(t: str) -> str:
    t = re.sub(r"\bplus\b", "+", t, flags=re.I)
    t = re.sub(r"\bminus\b", "-", t, flags=re.I)
    t = re.sub(r"\btimes\b", "*", t, flags=re.I)
    t = re.sub(r"\bdivided by\b", "/", t, flags=re.I)
    t = re.sub(r"\bdivided\b", "/", t, flags=re.I)
    t = re.sub(r"\bover\b", "/", t, flags=re.I)
    t = re.sub(r"\bpercent of\b", "*", t, flags=re.I)
    t = re.sub(r"\bpercent\b", "/100", t, flags=re.I)
    t = re.sub(r"\bto the power of\b", "**", t, flags=re.I)
    t = re.sub(r"\bpower\b", "**", t, flags=re.I)
    t = re.sub(r"\bmod\b", "%", t, flags=re.I)
    return t
