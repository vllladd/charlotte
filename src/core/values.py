"""Value representation: a char is an unbounded natural, a string is a tuple of chars."""

from __future__ import annotations

Char = int
String = tuple[Char, ...]

A, B, C, D, E, F, G, H = range(ord("a"), ord("h") + 1)
PIPE = ord("|")
DIGIT_ZERO = ord("0")
DIGIT_NINE = ord("9")

EMPTY: String = ()


def from_str(text: str) -> String:
    return tuple(ord(ch) for ch in text)


def to_str(value: String) -> str:
    """Decode to a Python str; raises ValueError for chars beyond the Unicode range."""
    return "".join(chr(ch) for ch in value)


def decimal(n: int) -> String:
    """Canonical decimal representation of a natural: no leading zeros, 0 -> "0"."""
    return from_str(str(n))
