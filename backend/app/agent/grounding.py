"""Checks that every number in a model's answer appears in the tool results."""

import re
from collections.abc import Iterator

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_SCALES = (1, 100, 1e-3, 1e-6)  # as written, as a percentage, in thousands, in millions


def _numbers(value) -> Iterator[float]:
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, int | float):
        yield abs(float(value))
    elif isinstance(value, str):
        for text in _NUMBER.findall(value.translate(_DIGITS)):
            yield float(text.replace(",", ""))
    elif isinstance(value, dict):
        for item in value.values():
            yield from _numbers(item)
    elif isinstance(value, list):
        for item in value:
            yield from _numbers(item)


def unsupported_numbers(answer: str, results: list[dict]) -> list[str]:
    known = {n * scale for n in _numbers(results) for scale in _SCALES}
    missing = []
    for text in _NUMBER.findall(answer.translate(_DIGITS)):
        value = float(text.replace(",", ""))
        decimals = len(text.partition(".")[2])
        if decimals == 0 and value <= 12:  # list positions, month numbers
            continue
        tolerance = 0.51 * 10**-decimals
        if decimals == 0 and value >= 1000 and value % 1000 == 0:
            tolerance = 510  # "about 24,000"
        if not any(abs(value - n) <= tolerance for n in known):
            missing.append(text)
    return missing
