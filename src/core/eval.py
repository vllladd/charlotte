"""Naive recursive evaluator: the permanent oracle. Fuel-bounded; strict."""

from __future__ import annotations

from .values import (
    A,
    B,
    C,
    D,
    DIGIT_NINE,
    DIGIT_ZERO,
    E,
    F,
    G,
    H,
    PIPE,
    String,
    decimal,
)


class FuelExhausted(Exception):
    """The fuel bound was reached; the program is treated as diverging."""


def parse_e(f: String) -> tuple[String, String] | None:
    """Canonical e-parse: "e" ++ n ++ "|" ++ x ++ y with len(x) == n.

    n is the run of decimal digits immediately after 'e', terminated by the
    first '|'; no leading zeros unless n is "0"; n must not exceed the number
    of chars remaining after the pipe. Returns (x, y), or None if malformed.
    """
    if not f or f[0] != E:
        return None
    i = 1
    while i < len(f) and DIGIT_ZERO <= f[i] <= DIGIT_NINE:
        i += 1
    if i == 1 or i == len(f) or f[i] != PIPE:
        return None
    digits = f[1:i]
    if len(digits) > 1 and digits[0] == DIGIT_ZERO:
        return None
    rest = f[i + 1 :]
    # A longer digit run than len(rest) can spell is always n > len(rest);
    # bail out before building an arbitrarily large int.
    if len(digits) > len(str(len(rest))):
        return None
    n = 0
    for d in digits:
        n = n * 10 + (d - DIGIT_ZERO)
    if n > len(rest):
        return None
    return rest[:n], rest[n:]


class Evaluator:
    def __init__(self, fuel: int) -> None:
        self.fuel = fuel
        self.steps = 0

    def call(self, f: String, z: String) -> String:
        if self.fuel <= 0:
            raise FuelExhausted("fuel exhausted")
        self.fuel -= 1
        self.steps += 1

        if not f:
            return z  # rule 9: "" ++ z = z ("" is I, empty program is cat)

        head = f[0]
        if head == A:
            if len(f) == 1:
                return (B,) + z  # rule 1
            return f + z
        if head == B:
            return f[1:]  # rule 2
        if head == C:
            if len(f) == 1:
                return (D,) + z  # rule 3
            return f + z
        if head == D:
            x = f[1:]  # rule 4
            return (E,) + decimal(len(x)) + (PIPE,) + x + z
        if head == E:
            parsed = parse_e(f)
            if parsed is not None:
                x, y = parsed  # rule 5: S x y z = (x z) (y z), strict in both
                a = self.call(x, z)
                b = self.call(y, z)
                return self.call(a, b)
            return f + z  # malformed e falls through to rule 9
        if head == F:
            if len(f) == 1:
                return (G,) + z  # rule 6
            return f + z
        if head == G:
            return (A,) if f[1:] == z else ()  # rule 7
        if head == H:
            if len(f) == 1:
                return tuple(ch + 1 for ch in z)  # rule 8
            return f + z
        return f + z  # rule 9


def run(program: String, input: String, fuel: int) -> String:
    return Evaluator(fuel).call(program, input)
